"""Giftcode Service: nhập code, quản trị code. Nhận thưởng nguyên tử qua RewardService."""
from __future__ import annotations

import json
import time

from ..core.clock import now
from ..core.config import VERSION
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import GIFTCODE_REDEEMED
from ..core.text import normalize_code
from .base import Service

FAIL_LIMIT = 5
FAIL_WINDOW = 300
FAIL_BLOCK = 120


class GiftcodeService(Service):
    def __init__(self, game):
        super().__init__(game)
        self._fails: dict[int, list[float]] = {}

    async def seed_from_registry(self, admin_id: int = 0) -> int:
        """Nạp code mặc định từ data registry (không ghi đè code đã có — admin có thể đã chỉnh)."""
        n = 0
        async with self.db.tx() as tx:
            for gc in self.reg.rewards_config["giftcodes"]:
                errs = self.game.rewards.validate(gc["rewards"], gc["code"])
                if errs:
                    raise GameError("Giftcode registry lỗi: " + "; ".join(errs))
                c = await tx.execute(
                    "INSERT OR IGNORE INTO giftcodes(code, name, description, kind, rewards, per_user_limit, total_limit, min_realm, "
                    "status, created_by, version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (normalize_code(gc["code"]), gc["name"], gc["description"], gc["kind"], json.dumps(gc["rewards"], ensure_ascii=False),
                     gc["per_user_limit"], gc["total_limit"], gc["min_realm"], "active", admin_id, gc["version"], now()))
                n += c.rowcount
        return n

    def _check_spam(self, pid: int) -> None:
        t = time.monotonic()
        fails = [x for x in self._fails.get(pid, []) if t - x < FAIL_WINDOW]
        self._fails[pid] = fails
        if len(fails) >= FAIL_LIMIT and t - fails[-1] < FAIL_BLOCK:
            raise GameError(f"Nhập sai quá nhiều lần. Thử lại sau {int(FAIL_BLOCK - (t - fails[-1])) + 1} giây.")

    def _fail(self, pid: int) -> None:
        self._fails.setdefault(pid, []).append(time.monotonic())

    async def redeem(self, pid: int, raw: str, guild_id: int | None = None) -> dict:
        self._check_spam(pid)
        code = normalize_code(raw or "")
        if not code or len(code) > 40:
            self._fail(pid)
            raise GameError("Mã quà tặng không hợp lệ.")
        try:
            async with self.db.tx() as tx:
                return await self._redeem(tx, pid, code, guild_id)
        except AlreadyClaimed:
            raise
        except GameError:
            self._fail(pid)
            raise

    async def _redeem(self, tx: Tx, pid: int, code: str, guild_id: int | None) -> dict:
        await self.game.players.require(pid, tx)
        g = await tx.fetchone("SELECT * FROM giftcodes WHERE code=?", (code,))
        # 1. tồn tại
        if not g:
            raise GameError("Mã quà tặng không tồn tại.")
        # 2. trạng thái
        if g["status"] != "active":
            raise GameError("Mã quà tặng đã bị vô hiệu hóa.")
        # 3. thời hạn
        t = now()
        if g["start_ts"] and t < g["start_ts"]:
            raise GameError("Mã quà tặng chưa đến thời gian sử dụng.")
        if g["end_ts"] and t > g["end_ts"]:
            raise GameError("Mã quà tặng đã hết hạn.")
        # 4. điều kiện
        realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
        if realm < g["min_realm"]:
            raise GameError(f"Cần đạt **{self.reg.realm(g['min_realm'])['name']}** để nhận mã này.")
        if g["guild_id"] and g["guild_id"] != guild_id:
            raise GameError("Mã này chỉ dùng được trong máy chủ phát hành.")
        if g["target_user"] and g["target_user"] != pid:
            raise GameError("Mã cá nhân này không dành cho đạo hữu.")
        # 5. lịch sử nhận
        used = await tx.fetchval("SELECT COUNT(*) FROM giftcode_redemptions WHERE code_id=? AND player_id=?", (g["code_id"], pid), 0)
        if used >= g["per_user_limit"]:
            raise AlreadyClaimed("Đạo hữu đã sử dụng mã này rồi.")
        # 6. khóa lượt dùng toàn cục (điều kiện nguyên tử)
        c = await tx.execute("UPDATE giftcodes SET used_count=used_count+1 WHERE code_id=? AND (total_limit=0 OR used_count<total_limit)",
                             (g["code_id"],))
        if c.rowcount == 0:
            raise GameError("Mã quà tặng đã hết lượt sử dụng.")
        seq = used + 1
        await tx.execute("INSERT INTO giftcode_redemptions(code_id, player_id, seq, guild_id, ts) VALUES (?,?,?,?,?)",
                         (g["code_id"], pid, seq, guild_id, t))
        # 7. cấp toàn bộ thưởng (lỗi → rollback toàn bộ)
        rewards = json.loads(g["rewards"])
        lines = await self.game.rewards.grant(tx, pid, rewards, source=f"giftcode:{code}", idem_key=f"giftcode:{g['code_id']}:{pid}:{seq}")
        await tx.emit(GIFTCODE_REDEEMED, {"player_id": pid, "code": code})
        await self.game.daos.record_action(tx, pid, "giftcode", 1)
        return {"code": code, "name": g["name"], "description": g["description"], "lines": lines}

    # ---------------------------------------------------------------- quản trị
    async def create(self, admin_id: int, code: str, name: str, rewards: list[dict], *, kind: str = "su_kien", description: str = "",
                     start_ts: int = 0, end_ts: int = 0, total_limit: int = 0, per_user_limit: int = 1, min_realm: int = 0,
                     guild_id: int | None = None, target_user: int | None = None, status: str = "active") -> int:
        code = normalize_code(code)
        if not code or len(code) > 40 or not code.isalnum():
            raise GameError("Mã chỉ gồm chữ và số (sau chuẩn hóa), tối đa 40 ký tự.")
        if kind not in self.reg.rewards_config["code_kinds"]:
            raise GameError("Loại code: " + ", ".join(self.reg.rewards_config["code_kinds"]))
        errs = self.game.rewards.validate(rewards, code)
        if errs:
            raise GameError("Phần thưởng lỗi: " + "; ".join(errs[:3]))
        if status not in ("draft", "active"):
            raise GameError("Trạng thái khởi tạo: draft | active")
        if end_ts and start_ts and end_ts <= start_ts:
            raise GameError("Thời gian hết hạn phải sau thời gian bắt đầu.")
        async with self.db.tx() as tx:
            if await tx.fetchval("SELECT 1 FROM giftcodes WHERE code=?", (code,)):
                raise GameError("Mã đã tồn tại (kiểm tra trùng lặp).")
            cur = await tx.execute(
                "INSERT INTO giftcodes(code, name, description, kind, rewards, start_ts, end_ts, total_limit, per_user_limit, min_realm, "
                "guild_id, target_user, status, created_by, version, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (code, name, description, kind, json.dumps(rewards, ensure_ascii=False), start_ts, end_ts, total_limit, max(1, per_user_limit),
                 min_realm, guild_id, target_user, status, admin_id, VERSION, now()))
            await self.game.audit.log(tx, admin_id, "giftcode.create", code, {"rewards": rewards, "kind": kind})
            return cur.lastrowid

    EDITABLE = {"name", "description", "start_ts", "end_ts", "total_limit", "per_user_limit", "min_realm", "status", "rewards", "guild_id"}

    async def edit(self, admin_id: int, code: str, **fields) -> dict:
        code = normalize_code(code)
        bad = set(fields) - self.EDITABLE
        if bad:
            raise GameError("Không thể sửa: " + ", ".join(bad))
        if "rewards" in fields:
            errs = self.game.rewards.validate(fields["rewards"], code)
            if errs:
                raise GameError("Phần thưởng lỗi: " + "; ".join(errs[:3]))
            fields["rewards"] = json.dumps(fields["rewards"], ensure_ascii=False)
        if "status" in fields and fields["status"] not in ("draft", "active", "disabled"):
            raise GameError("Trạng thái: draft | active | disabled")
        async with self.db.tx() as tx:
            g = await tx.fetchone("SELECT * FROM giftcodes WHERE code=?", (code,))
            if not g:
                raise GameError("Mã không tồn tại.")
            for k, v in fields.items():
                await tx.execute(f"UPDATE giftcodes SET {k}=? WHERE code=?", (v, code))  # k thuộc whitelist EDITABLE
            await self.game.audit.log(tx, admin_id, "giftcode.edit", code, {k: (v if k != "rewards" else json.loads(v)) for k, v in fields.items()})
            return dict(await tx.fetchone("SELECT * FROM giftcodes WHERE code=?", (code,)))

    async def expire(self, admin_id: int, code: str, hours: int = 0) -> dict:
        """Đặt thời hạn kết thúc cho mã: hours=0 → hết hạn ngay (mã vẫn lưu, lịch sử nhận giữ nguyên)."""
        if hours < 0:
            raise GameError("Số giờ phải ≥ 0.")
        return await self.edit(admin_id, code, end_ts=now() + hours * 3600 if hours else now() - 1)

    async def disable(self, admin_id: int, code: str) -> None:
        await self.edit(admin_id, code, status="disabled")

    async def list(self, status: str | None = None, limit: int = 25) -> list[dict]:
        if status:
            rows = await self.db.fetchall("SELECT * FROM giftcodes WHERE status=? ORDER BY code_id DESC LIMIT ?", (status, limit))
        else:
            rows = await self.db.fetchall("SELECT * FROM giftcodes ORDER BY code_id DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    async def stats(self, code: str) -> dict:
        code = normalize_code(code)
        g = await self.db.fetchone("SELECT * FROM giftcodes WHERE code=?", (code,))
        if not g:
            raise GameError("Mã không tồn tại.")
        users = await self.db.fetchval("SELECT COUNT(DISTINCT player_id) FROM giftcode_redemptions WHERE code_id=?", (g["code_id"],), 0)
        recent = await self.db.fetchall("SELECT player_id, ts FROM giftcode_redemptions WHERE code_id=? ORDER BY id DESC LIMIT 10", (g["code_id"],))
        return {"code": dict(g), "unique_users": users, "recent": [dict(r) for r in recent]}

    async def export_csv(self, code: str) -> str:
        code = normalize_code(code)
        g = await self.db.fetchone("SELECT * FROM giftcodes WHERE code=?", (code,))
        if not g:
            raise GameError("Mã không tồn tại.")
        rows = await self.db.fetchall("SELECT player_id, seq, guild_id, ts FROM giftcode_redemptions WHERE code_id=? ORDER BY id", (g["code_id"],))
        lines = ["player_id,seq,guild_id,ts"] + [f"{r[0]},{r[1]},{r[2] or ''},{r[3]}" for r in rows]
        return "\n".join(lines)
