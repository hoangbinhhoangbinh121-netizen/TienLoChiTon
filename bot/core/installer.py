"""Tải file (Google Drive / link trực tiếp / tệp đính kèm) và ghi đè dữ liệu có kiểm tra.

Các "chỗ" có thể ghi đè (kind):
- db      : database người chơi (.db / .sqlite, hoặc .zip/.gz chứa nó). Kiểm tra toàn vẹn trước khi thay.
- assets  : emoji & banner (.zip, cấu trúc assets/emoji/..., assets/banners/... như bộ art kit). Chỉ ghi đè tên file đã có,
            kiểm tra quy cách ảnh (emoji 128×128, nền trong suốt, GIF ≤256KB; banner 16:9).
- data    : data registry (data/*.json, .zip hoặc .json lẻ). Chỉ ghi đè file đã có; dựng thử Registry + validate trước khi ghi.
- update  : cập nhật code bot (.zip bản phát hành). Không đụng .env, database, backups.

Mọi thao tác ghi đè đều tạo bản sao lưu phần bị thay trước (thư mục backups/), chống zip-slip, giới hạn dung lượng.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import re
import shutil
import sqlite3
import time
import zipfile
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlparse

from .errors import GameError

KINDS = {"db": "Database người chơi", "assets": "Emoji & banner", "data": "Dữ liệu game (data/*.json)", "update": "Cập nhật code bot"}
MAX_DOWNLOAD = 300 * 1024 * 1024
MAX_UNZIPPED = 600 * 1024 * 1024
UPDATE_SKIP = (".venv/", "backups/", "dist/", "art_kit/", "__pycache__/", ".git/")
UPDATE_TOP = ("bot/", "tools/", "migrations/", "data/", "assets/", "tests/", "docs/")
UPDATE_FILES = ("requirements.txt", "requirements-dev.txt", "README.md", "CHANGELOG.md", "IMPLEMENTATION_STATUS.md", ".env.example",
                "pytest.ini", ".gitignore", "run.sh", "main.py", "Dockerfile", ".dockerignore", "Procfile", "runtime.txt", ".python-version", "index.js", "package.json")


# ====================================================================== link
def drive_file_id(url: str) -> str | None:
    """ID file Google Drive từ các dạng link chia sẻ phổ biến."""
    u = urlparse(url.strip())
    if not u.netloc.endswith(("drive.google.com", "docs.google.com", "drive.usercontent.google.com")):
        return None
    if "/folders/" in u.path:
        raise GameError("Đây là link **thư mục** Drive. Hãy mở thư mục, chọn đúng file → Chia sẻ → Sao chép đường liên kết của **file**.")
    m = re.search(r"/d/([A-Za-z0-9_-]{10,})", u.path)
    if m:
        return m.group(1)
    q = parse_qs(u.query)
    if q.get("id"):
        return q["id"][0]
    return None


def direct_url(url: str) -> str:
    """Chuyển link chia sẻ thành link tải trực tiếp (Drive, Dropbox, GitHub blob)."""
    url = url.strip()
    if not url.lower().startswith(("https://", "http://")):
        raise GameError("Link phải bắt đầu bằng https://")
    fid = drive_file_id(url)
    if fid:
        return f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    u = urlparse(url)
    if u.netloc.endswith("dropbox.com"):
        return re.sub(r"([?&])dl=0", r"\1dl=1", url) if "dl=0" in url else url + ("&" if "?" in url else "?") + "dl=1"
    if u.netloc == "github.com" and "/blob/" in u.path:
        return url.replace("github.com", "raw.githubusercontent.com", 1).replace("/blob/", "/", 1)
    return url


def _filename_from(headers, fallback: str) -> str:
    cd = headers.get("Content-Disposition", "") or ""
    m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)"?', cd)
    name = m.group(1) if m else fallback
    from urllib.parse import unquote
    name = Path(unquote(name)).name
    return re.sub(r"[^\w.\-() ]", "_", name)[:120] or "download.bin"


async def download(url: str, dest_dir: Path, max_bytes: int = MAX_DOWNLOAD, session=None) -> Path:
    """Tải file về dest_dir. Trang HTML thay vì file (Drive chưa chia sẻ công khai / cần xác nhận) → báo lỗi rõ ràng."""
    import aiohttp

    dest_dir.mkdir(parents=True, exist_ok=True)
    real = direct_url(url)
    own = session is None
    session = session or aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=900, sock_read=120))
    try:
        for attempt in range(2):
            async with session.get(real, allow_redirects=True) as r:
                if r.status in (401, 403, 404):
                    raise GameError(f"Không tải được file (HTTP {r.status}). Với Google Drive: Chia sẻ → Quyền truy cập chung → "
                                    "**Bất kỳ ai có đường liên kết** (Người xem).")
                if r.status >= 400:
                    raise GameError(f"Máy chủ trả lỗi HTTP {r.status} khi tải file.")
                ctype = r.headers.get("Content-Type", "")
                if "text/html" in ctype:
                    html = (await r.content.read(400_000)).decode("utf-8", "ignore")
                    # trang xác nhận "không quét virus được" của Drive: lấy form tải thật
                    form = re.search(r'<form[^>]+action="([^"]+)"', html)
                    if attempt == 0 and form and "download" in form.group(1):
                        inputs = dict(re.findall(r'<input[^>]+name="([^"]+)"[^>]+value="([^"]*)"', html))
                        from urllib.parse import urlencode
                        from urllib.parse import urljoin
                        action = urljoin(str(r.url), form.group(1).replace("&amp;", "&"))
                        real = action + ("&" if "?" in action else "?") + urlencode(inputs)
                        continue
                    raise GameError("Link trả về trang web chứ không phải file. Với Google Drive: đặt chia sẻ **Bất kỳ ai có đường liên kết**, "
                                    "và gửi link của **file** (không phải thư mục).")
                size = int(r.headers.get("Content-Length") or 0)
                if size and size > max_bytes:
                    raise GameError(f"File quá lớn ({size // 1048576} MB > {max_bytes // 1048576} MB).")
                name = _filename_from(r.headers, PurePosixPath(urlparse(str(r.url)).path).name or "download.bin")
                path = dest_dir / name
                got = 0
                with open(path, "wb") as f:
                    async for chunk in r.content.iter_chunked(1 << 16):
                        got += len(chunk)
                        if got > max_bytes:
                            f.close()
                            path.unlink(missing_ok=True)
                            raise GameError(f"File quá lớn (> {max_bytes // 1048576} MB).")
                        f.write(chunk)
                if got == 0:
                    path.unlink(missing_ok=True)
                    raise GameError("File tải về rỗng.")
                return path
        raise GameError("Không vượt qua được trang xác nhận tải của Google Drive.")
    except GameError:
        raise
    except Exception as e:  # lỗi mạng, DNS, timeout
        raise GameError(f"Lỗi mạng khi tải file: {type(e).__name__}: {e}") from None
    finally:
        if own:
            await session.close()


# ====================================================================== tiện ích file
def sha1(path: Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()


def safe_members(zf: zipfile.ZipFile) -> list[tuple[zipfile.ZipInfo, str]]:
    """Danh sách (entry, đường dẫn chuẩn hóa) an toàn: không tuyệt đối, không '..', không symlink, tổng dung lượng giới hạn."""
    out, total = [], 0
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = info.filename.replace("\\", "/")
        p = PurePosixPath(name)
        if p.is_absolute() or ".." in p.parts or name.startswith("/") or re.match(r"^[A-Za-z]:", name):
            raise GameError(f"File zip chứa đường dẫn không an toàn: `{name}`")
        if (info.external_attr >> 16) & 0o170000 == 0o120000:
            raise GameError(f"File zip chứa liên kết tượng trưng: `{name}`")
        total += info.file_size
        if total > MAX_UNZIPPED:
            raise GameError("Nội dung zip giải nén quá lớn.")
        out.append((info, str(p)))
    return out


def _strip_prefix(rel: str, anchors: tuple[str, ...]) -> str | None:
    """Bỏ thư mục bao ngoài (vd. thaiso/, thaiso_art_kit/) để tìm phần bắt đầu bằng một trong anchors."""
    parts = rel.split("/")
    for i in range(len(parts)):
        sub = "/".join(parts[i:])
        if any(sub == a.rstrip("/") or sub.startswith(a) for a in anchors):
            return sub
    return None


# ====================================================================== kiểm tra database
def inspect_db(path: Path) -> dict:
    """Mở chỉ-đọc, integrity_check, đếm người chơi, phiên bản migration. Không sửa file."""
    if path.stat().st_size < 1024 or path.read_bytes()[:16] != b"SQLite format 3\x00":
        raise GameError("File không phải database SQLite.")
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        ok = [r[0] for r in con.execute("PRAGMA integrity_check").fetchall()]
        if ok != ["ok"]:
            raise GameError("Database hỏng: " + "; ".join(ok[:3]))
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"players", "schema_migrations"} <= tables:
            raise GameError("Database không phải của Thái Sơ Đạo Giới (thiếu bảng players/schema_migrations).")
        players = con.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        mig = [r[0] for r in con.execute("SELECT version FROM schema_migrations ORDER BY version")]
        last = con.execute("SELECT MAX(last_active) FROM players").fetchone()[0]
        return {"players": players, "migrations": mig, "last_active": last or 0, "size": path.stat().st_size, "tables": len(tables)}
    finally:
        con.close()


def extract_db(src: Path, work: Path) -> Path:
    """Lấy file .db từ .db / .sqlite / .gz / .zip."""
    name = src.name.lower()
    if name.endswith(".gz"):
        out = work / src.name[:-3]
        with gzip.open(src, "rb") as fi, open(out, "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 20)
        return out
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as zf:
            cands = [(i, r) for i, r in safe_members(zf) if r.lower().endswith((".db", ".sqlite", ".sqlite3"))]
            if len(cands) != 1:
                raise GameError(f"File zip phải chứa đúng 1 file .db (tìm thấy {len(cands)}).")
            out = work / PurePosixPath(cands[0][1]).name
            with zf.open(cands[0][0]) as fi, open(out, "wb") as fo:
                shutil.copyfileobj(fi, fo, 1 << 20)
            return out
    return src


# ====================================================================== kế hoạch ghi đè
@dataclass
class Plan:
    kind: str
    source: str
    files: list[tuple[Path, Path]] = field(default_factory=list)   # (file tạm, đích)
    db_file: Path | None = None
    info: dict = field(default_factory=dict)
    rejected: list[str] = field(default_factory=list)
    unchanged: int = 0
    needs_restart: bool = False

    def summary(self) -> list[str]:
        lines = [f"Loại: **{KINDS[self.kind]}** · nguồn: `{self.source}`"]
        if self.kind == "db":
            i = self.info
            lines += [f"Người chơi: **{i['players']}** · bảng: {i['tables']} · {i['size'] // 1024} KB",
                      f"Migration: {', '.join(map(str, i['migrations'])) or '—'}",
                      f"Hoạt động gần nhất: <t:{i['last_active']}:f>" if i["last_active"] else "Chưa có hoạt động"]
        else:
            lines.append(f"Sẽ ghi đè **{len(self.files)}** file · giống hệt (bỏ qua): {self.unchanged} · bị từ chối: {len(self.rejected)}")
            lines += [f"• `{dst.relative_to(self.info['root']).as_posix()}`" for _, dst in self.files[:12]]
            if len(self.files) > 12:
                lines.append(f"… và {len(self.files) - 12} file khác")
        if self.rejected:
            lines.append("Từ chối: " + "; ".join(self.rejected[:6]) + (" …" if len(self.rejected) > 6 else ""))
        if self.needs_restart:
            lines.append("⚠️ Cần **khởi động lại bot** để áp dụng.")
        return lines


def _check_emoji(path: Path, animated: bool) -> str | None:
    from PIL import Image
    try:
        im = Image.open(path)
        if im.size != (128, 128):
            return f"kích thước {im.size[0]}×{im.size[1]} (cần 128×128)"
        if animated:
            if im.format != "GIF" or getattr(im, "n_frames", 1) < 2:
                return "cần GIF động (≥2 khung)"
        else:
            if im.format != "PNG":
                return "cần PNG"
            a = im.convert("RGBA").getchannel("A").getextrema()
            if a[0] != 0:
                return "nền chưa trong suốt"
        if path.stat().st_size > 256 * 1024:
            return "lớn hơn 256KB (giới hạn Discord)"
    except Exception as e:
        return f"không đọc được ảnh ({type(e).__name__})"
    return None


def _check_banner(path: Path) -> str | None:
    from PIL import Image
    try:
        im = Image.open(path)
        w, h = im.size
        if abs(w * 9 - h * 16) > 16:
            return f"tỉ lệ {w}×{h} không phải 16:9"
        if path.stat().st_size > 8 * 1024 * 1024:
            return "lớn hơn 8MB"
    except Exception as e:
        return f"không đọc được ảnh ({type(e).__name__})"
    return None


def stage(kind: str, src: Path, work: Path, root: Path) -> Plan:
    """Giải nén vào thư mục tạm, kiểm tra từng file, trả về kế hoạch ghi đè (chưa ghi gì vào bot)."""
    if kind not in KINDS:
        raise GameError("Loại: " + ", ".join(KINDS))
    work.mkdir(parents=True, exist_ok=True)
    plan = Plan(kind, src.name, info={"root": root})
    if kind == "db":
        db = extract_db(src, work)
        plan.db_file = db
        plan.info = inspect_db(db) | {"root": root}
        return plan

    # gom các file (đường dẫn tương đối → file tạm)
    entries: dict[str, Path] = {}
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as zf:
            for info, rel in safe_members(zf):
                out = work / "x" / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                with zf.open(info) as fi, open(out, "wb") as fo:
                    shutil.copyfileobj(fi, fo, 1 << 20)
                entries[rel] = out
    elif kind == "data" and src.suffix.lower() == ".json":
        entries[f"data/{src.name}"] = src
    else:
        raise GameError("Loại này cần file .zip" + (" hoặc .json" if kind == "data" else "") + ".")

    if kind == "assets":
        manifest = json.loads((root / "assets" / "emoji_manifest.json").read_text(encoding="utf-8"))
        by_file = {m["file"]: m for m in manifest["icons"].values()}
        for rel, tmp in entries.items():
            sub = _strip_prefix(rel, ("assets/emoji/", "assets/banners/", "emoji/", "banners/"))
            if sub is None:
                if not rel.lower().endswith((".md", ".csv", ".txt", ".json")) and "bang_anh/" not in rel and "khung_" not in rel:
                    plan.rejected.append(f"{rel}: không thuộc emoji/ hoặc banners/")
                continue
            sub = sub[len("assets/"):] if sub.startswith("assets/") else sub
            dst = root / "assets" / sub
            if sub.startswith("emoji/"):
                meta = by_file.get(sub)
                if not meta:
                    plan.rejected.append(f"{sub}: không có trong danh sách emoji (giữ đúng tên file)")
                    continue
                err = _check_emoji(tmp, bool(meta.get("animated")))
            else:
                if not dst.exists():
                    plan.rejected.append(f"{sub}: không có banner trùng tên")
                    continue
                err = _check_banner(tmp)
            if err:
                plan.rejected.append(f"{sub}: {err}")
            elif dst.exists() and sha1(dst) == sha1(tmp):
                plan.unchanged += 1
            else:
                plan.files.append((tmp, dst))
        return plan

    if kind == "data":
        data_dir = root / "data"
        for rel, tmp in entries.items():
            sub = _strip_prefix(rel, ("data/",)) or (f"data/{PurePosixPath(rel).name}" if rel.endswith(".json") and "/" not in rel else None)
            if sub is None or not sub.endswith(".json") or sub.count("/") != 1:
                continue
            dst = data_dir / PurePosixPath(sub).name
            if not dst.exists():
                plan.rejected.append(f"{sub}: không phải file dữ liệu có sẵn")
                continue
            try:
                json.loads(tmp.read_text(encoding="utf-8"))
            except ValueError as e:
                plan.rejected.append(f"{sub}: JSON lỗi ({e})")
                continue
            if sha1(dst) == sha1(tmp):
                plan.unchanged += 1
            else:
                plan.files.append((tmp, dst))
        if plan.files:  # dựng thử registry với dữ liệu mới
            trial = work / "trial_data"
            shutil.copytree(data_dir, trial, dirs_exist_ok=True)
            for tmp, dst in plan.files:
                shutil.copyfile(tmp, trial / dst.name)
            from .registry import Registry
            try:
                errs = Registry(trial).validate()
            except Exception as e:
                raise GameError(f"Dữ liệu mới không nạp được: {type(e).__name__}: {e}") from None
            if errs:
                raise GameError("Dữ liệu mới không hợp lệ: " + "; ".join(errs[:5]))
            plan.needs_restart = True
        return plan

    # update: code bot
    if not any(_strip_prefix(r, ("bot/main.py",)) for r in entries):
        raise GameError("File zip không phải bản bot Thái Sơ Đạo Giới (thiếu bot/main.py).")
    for rel, tmp in entries.items():
        sub = _strip_prefix(rel, UPDATE_TOP + UPDATE_FILES)
        if sub is None or sub == ".env" or any(sub.startswith(s) or f"/{s}" in sub for s in UPDATE_SKIP) \
                or sub.endswith((".db", ".db-wal", ".db-shm")):
            continue
        if sub.endswith(".pyc"):
            continue
        dst = root / sub
        if dst.exists() and sha1(dst) == sha1(tmp):
            plan.unchanged += 1
        else:
            plan.files.append((tmp, dst))
    plan.needs_restart = bool(plan.files)
    req = next((t for t, d in plan.files if d.name == "requirements.txt"), None)
    if req is not None:
        plan.info["requirements_changed"] = True
    return plan


def apply_files(plan: Plan, root: Path, backup_dir: Path) -> Path | None:
    """Sao lưu các file sắp bị thay vào backups/<kind>_before_<ts>.zip rồi ghi đè. Trả về đường dẫn bản sao lưu."""
    if not plan.files:
        return None
    backup_dir.mkdir(parents=True, exist_ok=True)
    bk = backup_dir / f"{plan.kind}_before_{time.strftime('%Y%m%d_%H%M%S')}.zip"
    with zipfile.ZipFile(bk, "w", zipfile.ZIP_DEFLATED) as zf:
        for _, dst in plan.files:
            if dst.exists():
                zf.write(dst, dst.relative_to(root).as_posix())
    for tmp, dst in plan.files:
        dst.parent.mkdir(parents=True, exist_ok=True)
        part = dst.with_name(dst.name + ".part")
        shutil.copyfile(tmp, part)
        part.replace(dst)  # thay nguyên tử từng file
    return bk
