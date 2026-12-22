"""Compensation Service: gói đền bù (nháp → phát hành → lưu trữ/mở lại), kho đền bù cũ (legacy),
nhập dữ liệu bot cũ có xác thực HMAC, bảng ánh xạ vật phẩm, danh sách cần đối soát.

Nguyên tắc:
- Gói chỉ nhận được khi admin đã publish (không tự động phát vô hạn).
- Không xóa gói cũ; archive vẫn hiển thị trong kho đền bù cũ.
- Không tự đánh dấu đã nhận: chỉ bản ghi có trong dữ liệu import mới thành claim 'legacy_import'.
- Người chơi mới chỉ nhận gói cũ nếu gói cho phép hồi tố (retroactive).
- Vật phẩm cũ không còn tồn tại → chỉ nhận khi admin đã xác nhận ánh xạ.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from ..core.clock import now
from ..core.config import VERSION
from ..core.db import Tx
from ..core.errors import AlreadyClaimed, GameError
from ..core.events import COMPENSATION_CLAIMED, LEGACY_REWARD_CLAIMED
from .base import Service

STATUS_TABS = {"unclaimed": "Chưa nhận", "claimed": "Đã nhận", "ineligible": "Không đủ điều kiện", "expired": "Đã hết hạn",
               "permanent": "Đền bù vĩnh viễn"}


def canonical(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def sign_payload(payload: dict, secret: str) -> str:
    body = {k: v for k, v in payload.items() if k != "signature"}
    return hmac.new(secret.encode(), canonical(body), hashlib.sha256).hexdigest()


class CompensationService(Service):
    # ---------------------------------------------------------------- quản trị
    async def create(self, admin_id: int, *, name: str, kind: str, rewards: list[dict] | None = None, template: str | None = None,
                     reason: str = "", incident_start: int | None = None, incident_end: int | None = None, scope: str = "all",
                     guild_ids: list[int] | None = None, min_realm: int = 0, retroactive: bool = False, permanent: bool = False,
                     expires_at: int = 0, version: str = VERSION, players: list[int] | None = None) -> str:
        if kind not in self.reg.rewards_config["compensation_kinds"]:
            raise GameError("Loại đền bù: " + ", ".join(self.reg.rewards_config["compensation_kinds"]))
        if template:
            tpl = next((t for t in self.reg.rewards_config["compensation_templates"] if t["id"] == template), None)
            if not tpl:
                raise GameError("Mẫu đền bù không tồn tại.")
            rewards = tpl["rewards"]
        if not rewards:
            raise GameError("Cần phần thưởng (rewards) hoặc mẫu (template).")
        errs = self.game.rewards.validate(rewards, "compensation")
        if errs:
            raise GameError("Phần thưởng lỗi: " + "; ".join(errs[:3]))
        if scope not in ("all", "guild", "personal", "cross"):
            raise GameError("Phạm vi: all | guild | personal | cross")
        if scope == "personal" and not players:
            raise GameError("Đền bù cá nhân cần danh sách người chơi.")
        pkg_id = f"cmp_{now()}_{secrets.token_hex(3)}"
        async with self.db.tx() as tx:
            await tx.execute(
                "INSERT INTO compensation_packages(package_id, name, kind, version, reason, incident_start, incident_end, scope, guild_ids, "
                "rewards, min_realm, created_before, retroactive, permanent, expires_at, status, created_by, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (pkg_id, name, kind, version, reason, incident_start, incident_end, scope, json.dumps(guild_ids or []),
                 json.dumps(rewards, ensure_ascii=False), min_realm, incident_end or now(), int(retroactive), int(permanent), expires_at,
                 "draft", admin_id, now()))
            for p in players or []:
                await tx.execute("INSERT OR IGNORE INTO compensation_eligibility(package_id, player_id, status) VALUES (?,?, 'eligible')",
                                 (pkg_id, p))
            await self.game.audit.log(tx, admin_id, "compensation.create", pkg_id, {"name": name, "kind": kind, "scope": scope})
        return pkg_id

    async def _get(self, q, pkg_id: str) -> dict:
        r = await q.fetchone("SELECT * FROM compensation_packages WHERE package_id=?", (pkg_id,))
        if not r:
            raise GameError("Gói đền bù không tồn tại.")
        return dict(r)

    async def unmapped(self, q, rewards: list[dict]) -> list[str]:
        out = []
        for rw in rewards:
            if rw.get("type") == "legacy":
                if not await q.fetchval("SELECT 1 FROM legacy_reward_mappings WHERE old_key=?", (rw["old_key"],)):
                    out.append(rw["old_key"])
        return out

    async def publish(self, admin_id: int, pkg_id: str) -> dict:
        async with self.db.tx() as tx:
            p = await self._get(tx, pkg_id)
            if p["status"] == "published":
                raise GameError("Gói đã được phát hành.")
            missing = await self.unmapped(tx, json.loads(p["rewards"]))
            if missing:
                raise GameError("Còn vật phẩm cũ chưa ánh xạ: " + ", ".join(missing[:10]))
            await tx.execute("UPDATE compensation_packages SET status='published', released_at=COALESCE(released_at, ?) WHERE package_id=?",
                             (now(), pkg_id))
            await self.game.audit.log(tx, admin_id, "compensation.publish", pkg_id, {})
            return await self._get(tx, pkg_id)

    async def archive(self, admin_id: int, pkg_id: str) -> None:
        async with self.db.tx() as tx:
            await self._get(tx, pkg_id)
            await tx.execute("UPDATE compensation_packages SET status='archived', legacy=1 WHERE package_id=?", (pkg_id,))
            await self.game.audit.log(tx, admin_id, "compensation.archive", pkg_id, {})

    async def reopen(self, admin_id: int, pkg_id: str, expires_at: int = 0) -> None:
        async with self.db.tx() as tx:
            await self._get(tx, pkg_id)
            await tx.execute("UPDATE compensation_packages SET status='published', expires_at=? WHERE package_id=?", (expires_at, pkg_id))
            await self.game.audit.log(tx, admin_id, "compensation.reopen", pkg_id, {"expires_at": expires_at})

    async def expire(self, admin_id: int, pkg_id: str, hours: int = 0) -> int:
        """Đặt hạn cho gói: hours=0 → hết hạn ngay. Gói vĩnh viễn bị bỏ cờ vĩnh viễn. Không xóa gói, lịch sử nhận giữ nguyên."""
        if hours < 0:
            raise GameError("Số giờ phải ≥ 0.")
        ts = now() + hours * 3600 if hours else now() - 1
        async with self.db.tx() as tx:
            await self._get(tx, pkg_id)
            await tx.execute("UPDATE compensation_packages SET expires_at=?, permanent=0 WHERE package_id=?", (ts, pkg_id))
            await self.game.audit.log(tx, admin_id, "compensation.expire", pkg_id, {"expires_at": ts})
        return ts

    async def expiry_overview(self, pid: int, guild_id: int | None = None, soon_days: int = 7) -> dict:
        """Tổng hợp mục đã/sắp hết hạn của người chơi: gói đền bù (hiện hành + cũ), thư có quà, hiệu ứng tăng ích."""
        tabs = await self.player_view(pid, guild_id)
        t = now()
        soon_cut = t + soon_days * 86400
        out = {"comp_expired": tabs["expired"],
               "comp_soon": [p for p in tabs["unclaimed"] if p["expires_at"] and p["expires_at"] <= soon_cut and not p["permanent"]]}
        created = await self.db.fetchval("SELECT first_seen FROM accounts WHERE user_id=?", (pid,), 0)
        mail_sql = ("SELECT m.*, c.claimed_at FROM mail m LEFT JOIN mail_claims c ON c.mail_id=m.mail_id AND c.player_id=? "
                    "WHERE (m.recipient_id=? OR (m.recipient_id IS NULL AND (m.guild_id IS NULL OR m.guild_id=?) "
                    "AND (m.min_created_before IS NULL OR m.min_created_before>=?))) AND m.expires_at>0 AND c.claimed_at IS NULL "
                    "AND m.attachments!='[]' AND m.expires_at {} ? ORDER BY m.expires_at DESC LIMIT 25")
        args = (pid, pid, guild_id or 0, created)
        out["mail_expired"] = [dict(r) for r in await self.db.fetchall(mail_sql.format("<="), args + (t,))]
        out["mail_soon"] = [dict(r) for r in await self.db.fetchall(mail_sql.format(">"), args + (t,)) if r["expires_at"] <= soon_cut]
        out["buffs"] = [dict(r) for r in await self.db.fetchall(
            "SELECT buff_key, pct, expires_at, source FROM player_buffs WHERE player_id=? AND expires_at>? ORDER BY expires_at", (pid, t))]
        return out

    async def history(self, pkg_id: str) -> dict:
        p = await self._get(self.db, pkg_id)
        claims = await self.db.fetchall("SELECT * FROM compensation_claims WHERE package_id=? ORDER BY claimed_at DESC LIMIT 20", (pkg_id,))
        total = await self.db.fetchval("SELECT COUNT(*) FROM compensation_claims WHERE package_id=?", (pkg_id,), 0)
        by_src = await self.db.fetchall("SELECT source, COUNT(*) FROM compensation_claims WHERE package_id=? GROUP BY source", (pkg_id,))
        return {"package": p, "claims": [dict(c) for c in claims], "total": total, "by_source": {r[0]: r[1] for r in by_src}}

    async def list_admin(self, status: str | None = None) -> list[dict]:
        if status:
            rows = await self.db.fetchall("SELECT * FROM compensation_packages WHERE status=? ORDER BY created_at DESC LIMIT 25", (status,))
        else:
            rows = await self.db.fetchall("SELECT * FROM compensation_packages ORDER BY created_at DESC LIMIT 25")
        return [dict(r) for r in rows]

    async def set_mapping(self, admin_id: int, old_key: str, new_reward: dict) -> None:
        errs = self.game.rewards.validate([new_reward], f"mapping {old_key}")
        if errs:
            raise GameError("; ".join(errs))
        async with self.db.tx() as tx:
            await tx.execute("INSERT INTO legacy_reward_mappings(old_key, new_reward, confirmed_by, confirmed_at) VALUES (?,?,?,?) "
                             "ON CONFLICT(old_key) DO UPDATE SET new_reward=excluded.new_reward, confirmed_by=excluded.confirmed_by, "
                             "confirmed_at=excluded.confirmed_at", (old_key, json.dumps(new_reward, ensure_ascii=False), admin_id, now()))
            await tx.execute("UPDATE legacy_reconciliation SET resolved=1 WHERE reason LIKE ? AND resolved=0", (f"%{old_key}%",))
            await self.game.audit.log(tx, admin_id, "compensation.mapping", old_key, new_reward)

    async def reconciliation(self, only_open: bool = True) -> list[dict]:
        rows = await self.db.fetchall("SELECT * FROM legacy_reconciliation WHERE resolved=? OR ?=0 ORDER BY id DESC LIMIT 50",
                                      (0, 1 if only_open else 0))
        return [dict(r) for r in rows]

    async def resolve_reconciliation(self, admin_id: int, rec_id: int, action: str) -> str:
        """action: 'dismiss' (bỏ qua) | 'mark_claimed' (admin xác nhận người chơi đã nhận ở bot cũ)."""
        async with self.db.tx() as tx:
            rec = await tx.fetchone("SELECT * FROM legacy_reconciliation WHERE id=?", (rec_id,))
            if not rec or rec["resolved"]:
                raise GameError("Bản ghi không tồn tại hoặc đã xử lý.")
            if action == "mark_claimed":
                if not rec["package_id"] or not (rec["player_ref"] or "").isdigit():
                    raise GameError("Bản ghi thiếu package/người chơi hợp lệ.")
                await self._get(tx, rec["package_id"])
                await tx.execute("INSERT OR IGNORE INTO compensation_claims(package_id, player_id, claimed_at, source) VALUES (?,?,?, 'legacy_import')",
                                 (rec["package_id"], int(rec["player_ref"]), now()))
            elif action != "dismiss":
                raise GameError("Hành động: dismiss | mark_claimed")
            await tx.execute("UPDATE legacy_reconciliation SET resolved=1 WHERE id=?", (rec_id,))
            await self.game.audit.log(tx, admin_id, "compensation.reconcile", str(rec_id), {"action": action})
            return f"Đã xử lý đối soát #{rec_id}: {action}"

    # ---------------------------------------------------------------- import legacy (có xác thực)
    async def import_legacy(self, admin_id: int, payload: dict, secret: str) -> dict:
        if not secret:
            raise GameError("Chưa cấu hình LEGACY_IMPORT_SECRET — không thể xác thực dữ liệu import.")
        sig = payload.get("signature", "")
        if not hmac.compare_digest(sig, sign_payload(payload, secret)):
            raise GameError("Chữ ký dữ liệu không hợp lệ — từ chối import.")
        batch_hash = hashlib.sha256(canonical({k: v for k, v in payload.items() if k != "signature"})).hexdigest()
        summary = {"packages": 0, "packages_pending_mapping": 0, "claims": 0, "duplicates": 0, "reconciliation": 0}
        async with self.db.tx() as tx:
            if await tx.fetchval("SELECT 1 FROM legacy_imports WHERE batch_hash=?", (batch_hash,)):
                raise GameError("Lô dữ liệu này đã được import trước đó.")
            src = payload.get("source", "legacy")
            pkg_ids = set()
            for p in payload.get("packages", []):
                pid_ = str(p.get("package_id", "")).strip()
                if not pid_ or not p.get("name") or not isinstance(p.get("rewards"), list):
                    await self._recon(tx, None, None, "package thiếu trường bắt buộc", p)
                    summary["reconciliation"] += 1
                    continue
                pkg_id = f"legacy_{src}_{pid_}"
                pkg_ids.add(pid_)
                rewards = []
                bad = False
                for rw in p["rewards"]:
                    if "old_key" in rw:
                        rewards.append({"type": "legacy", "old_key": str(rw["old_key"]), "qty": int(rw.get("qty", 1))})
                    elif self.game.rewards.validate([rw], pkg_id):
                        bad = True
                    else:
                        rewards.append(rw)
                if bad:
                    await self._recon(tx, pkg_id, None, "phần thưởng không hợp lệ", p)
                    summary["reconciliation"] += 1
                    continue
                missing = await self.unmapped(tx, rewards)
                status = "archived" if not missing else "draft"
                c = await tx.execute(
                    "INSERT OR IGNORE INTO compensation_packages(package_id, name, kind, version, reason, released_at, scope, rewards, "
                    "retroactive, permanent, expires_at, status, legacy, created_by, created_at, created_before) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?)",
                    (pkg_id, p["name"], p.get("kind", "cap_nhat") if p.get("kind") in self.reg.rewards_config["compensation_kinds"] else "cap_nhat",
                     str(p.get("version", "legacy")), p.get("reason", ""), int(p.get("released_at", 0)) or None, "all",
                     json.dumps(rewards, ensure_ascii=False), int(bool(p.get("retroactive"))), int(bool(p.get("permanent"))),
                     int(p.get("expires_at", 0)), status, admin_id, now(), int(p.get("released_at", 0)) or now()))
                if c.rowcount == 0:
                    summary["duplicates"] += 1
                    continue
                summary["packages"] += 1
                if missing:
                    summary["packages_pending_mapping"] += 1
                    await self._recon(tx, pkg_id, None, "thiếu ánh xạ vật phẩm cũ: " + ",".join(missing), {"missing": missing})
                    summary["reconciliation"] += 1
            for cl in payload.get("claims", []):
                raw_pkg = str(cl.get("package_id", ""))
                user = cl.get("user_id")
                pkg_id = f"legacy_{src}_{raw_pkg}"
                exists = await tx.fetchval("SELECT 1 FROM compensation_packages WHERE package_id=?", (pkg_id,))
                if not exists or not str(user).isdigit():
                    await self._recon(tx, pkg_id if exists else None, str(user), "claim không xác định được gói/người chơi", cl)
                    summary["reconciliation"] += 1
                    continue
                c = await tx.execute("INSERT OR IGNORE INTO compensation_claims(package_id, player_id, claimed_at, source) VALUES (?,?,?, 'legacy_import')",
                                     (pkg_id, int(user), int(cl.get("claimed_at", 0)) or now()))
                summary["claims" if c.rowcount else "duplicates"] += 1
            for el in payload.get("eligible", []):
                pkg_id = f"legacy_{src}_{el.get('package_id', '')}"
                user = el.get("user_id")
                if not str(user).isdigit() or not await tx.fetchval("SELECT 1 FROM compensation_packages WHERE package_id=?", (pkg_id,)):
                    await self._recon(tx, None, str(user), "eligibility không xác định được gói/người chơi", el)
                    summary["reconciliation"] += 1
                    continue
                await tx.execute("INSERT OR IGNORE INTO compensation_eligibility(package_id, player_id, status, note) VALUES (?,?, 'eligible', ?)",
                                 (pkg_id, int(user), f"import {src}"))
                summary["eligible"] = summary.get("eligible", 0) + 1
            await tx.execute("INSERT INTO legacy_imports(batch_hash, imported_by, imported_at, summary) VALUES (?,?,?,?)",
                             (batch_hash, admin_id, now(), json.dumps(summary)))
            await self.game.audit.log(tx, admin_id, "compensation.import", batch_hash[:16], summary)
        return summary

    async def _recon(self, tx: Tx, pkg: str | None, player_ref: str | None, reason: str, raw) -> None:
        await tx.execute("INSERT INTO legacy_reconciliation(package_id, player_ref, reason, raw, created_at) VALUES (?,?,?,?,?)",
                         (pkg, player_ref, reason, json.dumps(raw, ensure_ascii=False, default=str), now()))

    # ---------------------------------------------------------------- phía người chơi
    async def classify(self, q, pid: int, p: dict, guild_id: int | None = None) -> str:
        """Trả về: claimed | ineligible | expired | unclaimed (không xét tab permanent)."""
        if await q.fetchval("SELECT 1 FROM compensation_claims WHERE package_id=? AND player_id=?", (p["package_id"], pid)):
            return "claimed"
        if p["status"] == "draft":
            return "ineligible"
        if p["expires_at"] and now() > p["expires_at"] and not p["permanent"]:
            return "expired"
        if p["status"] == "archived" and not p["permanent"] and not p["legacy"]:
            return "expired"
        explicit = await q.fetchval("SELECT status FROM compensation_eligibility WHERE package_id=? AND player_id=?", (p["package_id"], pid))
        if explicit == "ineligible":
            return "ineligible"
        if p["scope"] == "personal" and explicit != "eligible":
            return "ineligible"
        if p["scope"] == "guild":
            gids = json.loads(p["guild_ids"])
            home = await q.fetchval("SELECT home_guild FROM players WHERE player_id=?", (pid,))
            if home not in gids and guild_id not in gids:
                return "ineligible"
        realm = await q.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
        if realm < p["min_realm"]:
            return "ineligible"
        if not p["retroactive"] and explicit != "eligible":
            first = await q.fetchval("SELECT first_seen FROM accounts WHERE user_id=?", (pid,), now())
            cutoff = p["created_before"] or p["released_at"] or p["created_at"]
            if first > cutoff:
                return "ineligible"
        if p["legacy"] and await self.unmapped(q, json.loads(p["rewards"])):
            return "ineligible"
        return "unclaimed"

    async def player_view(self, pid: int, guild_id: int | None = None, legacy_only: bool = False,
                          current_only: bool = False) -> dict[str, list[dict]]:
        """legacy_only: kho đền bù cũ (?denbucu). current_only: gói hiện hành (?denbu). Mặc định: tất cả."""
        sql = "SELECT * FROM compensation_packages WHERE status IN ('published','archived')"
        if legacy_only:
            sql += " AND (legacy=1 OR status='archived')"
        elif current_only:
            sql += " AND legacy=0 AND status='published'"
        rows = [dict(r) for r in await self.db.fetchall(sql + " ORDER BY COALESCE(released_at, created_at) DESC")]
        tabs: dict[str, list[dict]] = {k: [] for k in STATUS_TABS}
        for p in rows:
            st = await self.classify(self.db, pid, p, guild_id)
            p["_status"] = st
            tabs[st].append(p)
            if p["permanent"]:
                tabs["permanent"].append(p)
        return tabs

    async def resolve_rewards(self, q, rewards: list[dict]) -> list[dict]:
        out = []
        for rw in rewards:
            if rw.get("type") == "legacy":
                m = await q.fetchval("SELECT new_reward FROM legacy_reward_mappings WHERE old_key=?", (rw["old_key"],))
                if not m:
                    raise GameError(f"Vật phẩm cũ `{rw['old_key']}` đang chờ đối soát, chưa thể nhận.")
                new = json.loads(m)
                if new["type"] == "item":
                    new = {**new, "qty": int(new.get("qty", 1)) * rw["qty"]}
                elif new["type"] == "currency":
                    new = {**new, "amount": str(int(new["amount"]) * rw["qty"])}
                out.append(new)
            else:
                out.append(rw)
        return out

    async def claim(self, pid: int, pkg_id: str, guild_id: int | None = None) -> dict:
        async with self.db.tx() as tx:
            await self.game.players.require(pid, tx)
            p = await self._get(tx, pkg_id)
            st = await self.classify(tx, pid, p, guild_id)
            if st == "claimed":
                raise AlreadyClaimed("Đạo hữu đã nhận gói đền bù này.")
            if st == "expired":
                raise GameError("Gói đền bù đã hết hạn.")
            if st == "ineligible":
                raise GameError("Đạo hữu không đủ điều kiện nhận gói này.")
            rewards = await self.resolve_rewards(tx, json.loads(p["rewards"]))
            await tx.execute("INSERT INTO compensation_claims(package_id, player_id, claimed_at, source) VALUES (?,?,?, 'live')",
                             (pkg_id, pid, now()))
            lines = await self.game.rewards.grant(tx, pid, rewards, source=f"compensation:{pkg_id}", idem_key=f"comp:{pkg_id}:{pid}")
            await tx.emit(LEGACY_REWARD_CLAIMED if p["legacy"] else COMPENSATION_CLAIMED, {"player_id": pid, "package": pkg_id})
            return {"package": p, "lines": lines}

    async def claim_all(self, pid: int, guild_id: int | None = None, legacy_only: bool = False,
                        current_only: bool = False) -> tuple[list[dict], list[str]]:
        tabs = await self.player_view(pid, guild_id, legacy_only, current_only)
        done, errors = [], []
        for p in tabs["unclaimed"]:
            try:
                done.append(await self.claim(pid, p["package_id"], guild_id))  # mỗi gói một giao dịch nguyên tử
            except GameError as e:
                errors.append(f"{p['name']}: {e.message}")
        return done, errors

    async def my_history(self, pid: int) -> list[dict]:
        rows = await self.db.fetchall("SELECT c.*, p.name, p.version FROM compensation_claims c JOIN compensation_packages p "
                                      "ON p.package_id=c.package_id WHERE c.player_id=? ORDER BY c.claimed_at DESC LIMIT 25", (pid,))
        return [dict(r) for r in rows]
