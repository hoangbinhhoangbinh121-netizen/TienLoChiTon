"""Sao lưu & khôi phục database, tải file từ Google Drive / link / đính kèm để ghi đè dữ liệu (có kiểm tra, có bản sao lưu trước)."""
from __future__ import annotations

import asyncio
import shutil
import time
import zipfile
from pathlib import Path

from ..core import installer
from ..core.config import ROOT
from ..core.errors import GameError
from ..core.migrations import run_migrations
from .base import Service

KIND_PREFIX = {"auto": "thaiso_auto_", "manual": "thaiso_", "pre_restore": "thaiso_pre_restore_"}


class BackupService(Service):
    def __init__(self, game):
        super().__init__(game)
        self.root = ROOT
        self._lock = asyncio.Lock()  # một thao tác cài đặt / khôi phục tại một thời điểm

    @property
    def dir(self) -> Path:
        d = Path(self.game.config.backup_dir)
        d.mkdir(parents=True, exist_ok=True)
        return d

    def staging(self) -> Path:
        p = self.dir / "_staging" / f"{time.strftime('%Y%m%d_%H%M%S')}_{time.monotonic_ns() % 100000}"
        p.mkdir(parents=True, exist_ok=True)
        return p

    def cleanup_staging(self, keep: int = 3) -> None:
        base = self.dir / "_staging"
        for old in sorted(base.glob("*"))[:-keep] if base.exists() else []:
            shutil.rmtree(old, ignore_errors=True)

    # ---------------------------------------------------------------- sao lưu
    async def create(self, kind: str = "manual", admin_id: int | None = None) -> Path:
        name = f"{KIND_PREFIX.get(kind, 'thaiso_')}{time.strftime('%Y%m%d_%H%M%S')}.db"
        dest = self.dir / name
        n = 1
        while dest.exists():
            dest = self.dir / name.replace(".db", f"_{n}.db")
            n += 1
        await self.db.backup(str(dest))
        if admin_id is not None:
            async with self.db.tx() as tx:
                await self.game.audit.log(tx, admin_id, "backup.create", dest.name, {"kind": kind, "size": dest.stat().st_size})
        return dest

    def list(self) -> list[dict]:
        out = []
        for p in self.dir.glob("*.db"):
            kind = "auto" if p.name.startswith("thaiso_auto_") else ("pre_restore" if "pre_restore" in p.name else "manual")
            st = p.stat()
            out.append({"name": p.name, "path": p, "size": st.st_size, "mtime": int(st.st_mtime), "kind": kind})
        return sorted(out, key=lambda r: r["mtime"], reverse=True)

    def get(self, name: str) -> Path:
        p = (self.dir / Path(name).name)
        if p.suffix != ".db" or not p.exists():
            raise GameError("Không tìm thấy bản sao lưu này.")
        return p

    def prune(self, keep: int) -> int:
        n = 0
        for kind in ("auto", "pre_restore"):
            files = [r for r in self.list() if r["kind"] == kind]
            for r in files[keep:]:
                r["path"].unlink(missing_ok=True)
                n += 1
        return n

    def pack(self, path: Path) -> Path:
        """Nén bản sao lưu thành .zip để gửi qua Discord (database nén rất tốt)."""
        out = self.dir / "_send" / (path.stem + ".zip")
        out.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
            zf.write(path, path.name)
        return out

    # ---------------------------------------------------------------- tải & ghi đè
    async def fetch(self, *, url: str | None = None, attachment=None) -> Path:
        """Tải nguồn về thư mục tạm: link (Google Drive, Dropbox, GitHub, link trực tiếp) hoặc tệp đính kèm Discord."""
        work = self.staging()
        if attachment is not None:
            if attachment.size > installer.MAX_DOWNLOAD:
                raise GameError("Tệp đính kèm quá lớn.")
            dest = work / installer._filename_from({}, attachment.filename)
            await attachment.save(dest)
            return dest
        if not url:
            raise GameError("Cần link (Google Drive…) hoặc tệp đính kèm.")
        return await installer.download(url, work)

    async def prepare(self, kind: str, src: Path) -> installer.Plan:
        return await asyncio.to_thread(installer.stage, kind, src, src.parent / "stage", self.root)

    async def apply(self, plan: installer.Plan, admin_id: int) -> dict:
        """Thực hiện kế hoạch. DB: sao lưu hiện tại → thay nội dung → migration → nạp lại bộ nhớ đệm."""
        if self._lock.locked():
            raise GameError("Đang có thao tác cài đặt khác, thử lại sau.")
        async with self._lock:
            result: dict = {"kind": plan.kind}
            if plan.kind == "db":
                installer.inspect_db(plan.db_file)  # kiểm tra lại ngay trước khi thay
                pre = await self.create("pre_restore")
                await self.db.restore_from(str(plan.db_file))
                await self.game.reload_state()
                result["backup"] = pre.name
                result["players"] = await self.db.fetchval("SELECT COUNT(*) FROM players", (), 0)
            else:
                bk = await asyncio.to_thread(installer.apply_files, plan, self.root, self.dir)
                result["backup"] = bk.name if bk else None
                result["written"] = len(plan.files)
                if plan.kind == "assets":
                    self.game.emoji.load_manifest()
                result["needs_restart"] = plan.needs_restart
                result["requirements_changed"] = bool(plan.info.get("requirements_changed"))
            async with self.db.tx() as tx:
                await self.game.audit.log(tx, admin_id, f"install.{plan.kind}", plan.source,
                                          {k: v for k, v in result.items() if k != "kind"})
            self.cleanup_staging()
            return result

    async def restore_backup(self, name: str, admin_id: int) -> dict:
        src = self.get(name)
        plan = installer.Plan("db", src.name, db_file=src, info=installer.inspect_db(src) | {"root": self.root})
        return await self.apply(plan, admin_id)

    async def run_migrations(self) -> None:
        await run_migrations(self.db)
