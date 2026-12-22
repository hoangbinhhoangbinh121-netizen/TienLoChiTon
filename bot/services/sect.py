"""Sect Service: thành lập, gia nhập (đơn xin), rời, phân quyền, kiến trúc, linh mạch, tàng kinh các, bảo khố (nhật ký),
nhiệm vụ cống hiến, liên minh/ngoại giao, đại hội luận đạo, truyền thừa."""
from __future__ import annotations

import json
import random

from ..core import bignum
from ..core.clock import day_key, now
from ..core.db import Tx
from ..core.errors import GameError, PermissionDenied
from ..core.events import SECT_JOINED
from ..core.text import normalize, valid_name
from .base import Service

ROLES = {"tong_chu": ("Tông Chủ", 4), "pho_tong_chu": ("Phó Tông Chủ", 3), "truong_lao": ("Trưởng Lão", 2),
         "chap_su": ("Chấp Sự", 1), "de_tu": ("Đệ Tử", 0)}
BUILDINGS = {
    "dai_dien": {"name": "Đại Điện", "effect": "Sức chứa +5 thành viên/cấp", "max": 10},
    "tang_kinh_cac": {"name": "Tàng Kinh Các", "effect": "+3 ô công pháp truyền thừa/cấp", "max": 10},
    "bao_kho": {"name": "Bảo Khố", "effect": "Tăng giới hạn rút/ngày", "max": 10},
    "luyen_dan_phong": {"name": "Luyện Đan Phòng", "effect": "Đan dược phúc lợi hằng ngày", "max": 10},
    "dien_vo_truong": {"name": "Diễn Võ Trường", "effect": "Thưởng luận đạo +10%/cấp", "max": 10},
}
CREATE_COST = 50000
CREATE_REALM = 6


class SectService(Service):
    async def my(self, q, pid: int) -> dict | None:
        r = await q.fetchone("SELECT m.*, s.* FROM sect_members m JOIN sects s ON s.sect_id=m.sect_id "
                             "WHERE m.player_id=? AND s.disbanded=0", (pid,))
        return dict(r) if r else None

    async def _require(self, tx: Tx, pid: int, min_rank: int = 0) -> dict:
        m = await self.my(tx, pid)
        if not m:
            raise GameError("Đạo hữu chưa gia nhập tông môn.")
        if ROLES[m["role"]][1] < min_rank:
            raise PermissionDenied("Chức vị không đủ quyền thực hiện thao tác này.")
        return m

    async def _log(self, tx: Tx, sid: int, text: str) -> None:
        await tx.execute("INSERT INTO sect_logs(sect_id, text, ts) VALUES (?,?,?)", (sid, text, now()))

    def capacity(self, sect: dict) -> int:
        b = json.loads(sect["buildings"]) if isinstance(sect["buildings"], str) else sect["buildings"]
        return 10 + 5 * b.get("dai_dien", 0)

    async def create(self, pid: int, name: str, desc: str = "") -> int:
        name = " ".join(name.split())
        if not valid_name(name):
            raise GameError("Tên tông môn không hợp lệ.")
        async with self.db.tx() as tx:
            if await self.my(tx, pid):
                raise GameError("Phải rời tông môn hiện tại trước.")
            realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
            if realm < CREATE_REALM:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(CREATE_REALM)['name']}** để khai tông lập phái.")
            if await tx.fetchval("SELECT 1 FROM sects WHERE name_norm=?", (normalize(name),)):
                raise GameError("Tên tông môn đã tồn tại.")
            await self.cur.add(tx, pid, "linh_thach", -CREATE_COST)
            cur = await tx.execute("INSERT INTO sects(name, name_norm, leader_id, description, created_at) VALUES (?,?,?,?,?)",
                                   (name, normalize(name), pid, desc[:200], now()))
            sid = cur.lastrowid
            await tx.execute("INSERT INTO sect_members(sect_id, player_id, role, joined_at) VALUES (?,?,?,?)", (sid, pid, "tong_chu", now()))
            await self._log(tx, sid, f"Tông môn được thành lập bởi <@{pid}>")
            await tx.emit(SECT_JOINED, {"player_id": pid, "sect": sid, "founder": True})
            return sid

    async def find(self, query: str) -> dict | None:
        r = await self.db.fetchone("SELECT * FROM sects WHERE (name_norm=? OR sect_id=?) AND disbanded=0",
                                   (normalize(query), int(query) if query.isdigit() else -1))
        return dict(r) if r else None

    async def list(self, limit: int = 20) -> list[dict]:
        rows = await self.db.fetchall("SELECT s.*, (SELECT COUNT(*) FROM sect_members m WHERE m.sect_id=s.sect_id) AS members "
                                      "FROM sects s WHERE disbanded=0 ORDER BY reputation DESC, level DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    async def apply(self, pid: int, sid: int) -> str:
        async with self.db.tx() as tx:
            if await self.my(tx, pid):
                raise GameError("Đạo hữu đã có tông môn.")
            s = await tx.fetchone("SELECT * FROM sects WHERE sect_id=? AND disbanded=0", (sid,))
            if not s:
                raise GameError("Tông môn không tồn tại.")
            if not s["recruiting"]:
                raise GameError("Tông môn đang đóng tuyển đệ tử.")
            await tx.execute("INSERT OR IGNORE INTO sect_applications(sect_id, player_id, created_at) VALUES (?,?,?)", (sid, pid, now()))
            return f"Đã gửi đơn bái nhập **{s['name']}**. Chờ trưởng lão duyệt."

    async def accept(self, actor: int, target: int) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, actor, 2)
            sid = m["sect_id"]
            if not await tx.fetchval("SELECT 1 FROM sect_applications WHERE sect_id=? AND player_id=?", (sid, target)):
                raise GameError("Không có đơn bái nhập của người này.")
            if await self.my(tx, target):
                await tx.execute("DELETE FROM sect_applications WHERE player_id=?", (target,))
                raise GameError("Người này đã gia nhập tông môn khác.")
            count = await tx.fetchval("SELECT COUNT(*) FROM sect_members WHERE sect_id=?", (sid,), 0)
            s = await tx.fetchone("SELECT * FROM sects WHERE sect_id=?", (sid,))
            if count >= self.capacity(dict(s)):
                raise GameError("Tông môn đã đủ người. Nâng cấp Đại Điện.")
            await tx.execute("DELETE FROM sect_applications WHERE player_id=?", (target,))
            await tx.execute("INSERT INTO sect_members(sect_id, player_id, joined_at) VALUES (?,?,?)", (sid, target, now()))
            await self._log(tx, sid, f"<@{target}> gia nhập tông môn")
            await tx.emit(SECT_JOINED, {"player_id": target, "sect": sid})
            return f"Đã thu nhận <@{target}> làm đệ tử."

    async def applications(self, pid: int) -> list[dict]:
        m = await self.my(self.db, pid)
        if not m:
            return []
        return [dict(r) for r in await self.db.fetchall("SELECT * FROM sect_applications WHERE sect_id=?", (m["sect_id"],))]

    async def leave(self, pid: int) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, pid)
            if m["role"] == "tong_chu":
                others = await tx.fetchval("SELECT COUNT(*) FROM sect_members WHERE sect_id=? AND player_id<>?", (m["sect_id"], pid), 0)
                if others:
                    raise GameError("Tông chủ phải truyền vị (`?tongmon bonhiem @người tong_chu`) trước khi rời.")
                await tx.execute("UPDATE sects SET disbanded=1 WHERE sect_id=?", (m["sect_id"],))
            await tx.execute("DELETE FROM sect_members WHERE player_id=?", (pid,))
            await self._log(tx, m["sect_id"], f"<@{pid}> rời tông môn")
            return f"Đã rời **{m['name']}**."

    async def appoint(self, actor: int, target: int, role: str) -> str:
        if role not in ROLES:
            raise GameError("Chức vị: " + ", ".join(ROLES))
        async with self.db.tx() as tx:
            m = await self._require(tx, actor, 4 if role in ("tong_chu", "pho_tong_chu") else 3)
            tm = await self.my(tx, target)
            if not tm or tm["sect_id"] != m["sect_id"]:
                raise GameError("Người này không thuộc tông môn.")
            if role == "tong_chu":
                await tx.execute("UPDATE sect_members SET role='pho_tong_chu' WHERE player_id=?", (actor,))
                await tx.execute("UPDATE sects SET leader_id=? WHERE sect_id=?", (target, m["sect_id"]))
            elif ROLES[tm["role"]][1] >= ROLES[m["role"]][1]:
                raise PermissionDenied("Không thể bổ nhiệm người có chức vị ngang hoặc cao hơn.")
            if role == "truong_lao":
                elders = await tx.fetchval("SELECT COUNT(*) FROM sect_members WHERE sect_id=? AND role='truong_lao'", (m["sect_id"],), 0)
                if elders >= 2 + m["level"]:
                    raise GameError("Số trưởng lão đã đạt giới hạn theo cấp tông môn.")
            await tx.execute("UPDATE sect_members SET role=? WHERE player_id=?", (role, target))
            await self._log(tx, m["sect_id"], f"<@{target}> được bổ nhiệm {ROLES[role][0]}")
            return f"Bổ nhiệm <@{target}> làm **{ROLES[role][0]}**"

    async def kick(self, actor: int, target: int) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, actor, 2)
            tm = await self.my(tx, target)
            if not tm or tm["sect_id"] != m["sect_id"]:
                raise GameError("Người này không thuộc tông môn.")
            if ROLES[tm["role"]][1] >= ROLES[m["role"]][1]:
                raise PermissionDenied("Không thể trục xuất người có chức vị ngang hoặc cao hơn.")
            await tx.execute("DELETE FROM sect_members WHERE player_id=?", (target,))
            await self._log(tx, m["sect_id"], f"<@{target}> bị trục xuất")
            return f"Đã trục xuất <@{target}>."

    async def toggle_recruit(self, actor: int) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, actor, 3)
            await tx.execute("UPDATE sects SET recruiting=1-recruiting WHERE sect_id=?", (m["sect_id"],))
            v = await tx.fetchval("SELECT recruiting FROM sects WHERE sect_id=?", (m["sect_id"],))
            return "Mở tuyển đệ tử" if v else "Đóng tuyển đệ tử"

    # ---------------------------------------------------------------- bảo khố & cống hiến
    async def _treasury_add(self, tx: Tx, sid: int, asset: str, delta: int) -> int:
        cur = bignum.to_int(await tx.fetchval("SELECT amount FROM sect_treasury WHERE sect_id=? AND asset=?", (sid, asset), "0"))
        new = cur + delta
        if new < 0:
            raise GameError("Bảo khố không đủ.")
        await tx.execute("INSERT INTO sect_treasury(sect_id, asset, amount) VALUES (?,?,?) "
                         "ON CONFLICT(sect_id, asset) DO UPDATE SET amount=excluded.amount", (sid, asset, str(new)))
        return new

    async def donate(self, pid: int, amount: int) -> str:
        if amount < 100:
            raise GameError("Cống hiến tối thiểu 100 Linh Thạch.")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            m = await self._require(tx, pid)
            await self.cur.add(tx, pid, "linh_thach", -amount)
            await self._treasury_add(tx, m["sect_id"], "cur:linh_thach", amount)
            contrib = int(amount // 100 * (1 + self.game.stats.bonus_pct(ctx).get("contribution_pct", 0) / 100))
            await tx.execute("UPDATE sect_members SET contribution=contribution+? WHERE player_id=?", (contrib, pid))
            await self.cur.add(tx, pid, "cong_hien", contrib)
            await tx.execute("UPDATE sects SET reputation=reputation+? WHERE sect_id=?", (max(1, contrib // 10), m["sect_id"]))
            await tx.execute("INSERT INTO sect_treasury_logs(sect_id, player_id, action, asset, amount, ts) VALUES (?,?,?,?,?,?)",
                             (m["sect_id"], pid, "donate", "cur:linh_thach", str(amount), now()))
            await tx.emit("SECT_DONATED", {"player_id": pid, "sect": m["sect_id"], "amount": amount})
            return f"Cống hiến {bignum.fmt(amount)} Linh Thạch → +{contrib} Cống Hiến"

    async def donate_item(self, pid: int, item_id: str, qty: int) -> str:
        it = self.reg.item(item_id)
        if not it["stackable"] or not it["tradeable"]:
            raise GameError("Chỉ cống nạp vật phẩm có thể giao dịch & xếp chồng.")
        async with self.db.tx() as tx:
            m = await self._require(tx, pid)
            await self.inv.remove(tx, pid, item_id, qty)
            await self._treasury_add(tx, m["sect_id"], f"item:{item_id}", qty)
            contrib = max(1, it["value"] * qty // 200)
            await tx.execute("UPDATE sect_members SET contribution=contribution+? WHERE player_id=?", (contrib, pid))
            await self.cur.add(tx, pid, "cong_hien", contrib)
            await tx.execute("INSERT INTO sect_treasury_logs(sect_id, player_id, action, asset, amount, ts) VALUES (?,?,?,?,?,?)",
                             (m["sect_id"], pid, "donate", f"item:{item_id}", str(qty), now()))
            await tx.emit("SECT_DONATED", {"player_id": pid, "sect": m["sect_id"], "item": item_id})
            return f"Cống nạp {it['name']} ×{qty} → +{contrib} Cống Hiến"

    async def withdraw(self, pid: int, asset: str, amount: int) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, pid, 3)
            b = json.loads(m["buildings"])
            today = await tx.fetchval("SELECT COUNT(*) FROM sect_treasury_logs WHERE sect_id=? AND player_id=? AND action='withdraw' "
                                      "AND ts>?", (m["sect_id"], pid, now() - 86400), 0)
            if today >= 3 + b.get("bao_kho", 0):
                raise GameError("Đã đạt giới hạn rút bảo khố hôm nay.")
            await self._treasury_add(tx, m["sect_id"], asset, -amount)
            if asset.startswith("cur:"):
                await self.cur.add(tx, pid, asset[4:], amount)
            elif asset.startswith("item:"):
                await self.inv.add(tx, pid, asset[5:], amount, origin="bảo khố tông môn")
            else:
                raise GameError("Tài sản không hợp lệ.")
            await tx.execute("INSERT INTO sect_treasury_logs(sect_id, player_id, action, asset, amount, ts) VALUES (?,?,?,?,?,?)",
                             (m["sect_id"], pid, "withdraw", asset, str(amount), now()))
            return f"Rút {amount} `{asset}` khỏi bảo khố (đã ghi nhật ký)."

    async def treasury(self, sid: int) -> tuple[list[dict], list[dict]]:
        assets = [dict(r) for r in await self.db.fetchall("SELECT * FROM sect_treasury WHERE sect_id=? AND amount<>'0'", (sid,))]
        logs = [dict(r) for r in await self.db.fetchall("SELECT * FROM sect_treasury_logs WHERE sect_id=? ORDER BY id DESC LIMIT 15", (sid,))]
        return assets, logs

    async def upgrade(self, pid: int, building: str) -> str:
        if building not in BUILDINGS and building != "linh_mach":
            raise GameError("Kiến trúc: linh_mach, " + ", ".join(BUILDINGS))
        async with self.db.tx() as tx:
            m = await self._require(tx, pid, 2)
            sid = m["sect_id"]
            b = json.loads(m["buildings"])
            lvl = m["linh_mach"] if building == "linh_mach" else b.get(building, 0)
            if lvl >= 10:
                raise GameError("Đã đạt cấp tối đa.")
            cost = 20000 * (lvl + 1) ** 2
            await self._treasury_add(tx, sid, "cur:linh_thach", -cost)
            if building == "linh_mach":
                await tx.execute("UPDATE sects SET linh_mach=linh_mach+1 WHERE sect_id=?", (sid,))
            else:
                b[building] = lvl + 1
                await tx.execute("UPDATE sects SET buildings=? WHERE sect_id=?", (json.dumps(b), sid))
            total = m["linh_mach"] + sum(b.values()) + (1 if building == "linh_mach" else 0)
            await tx.execute("UPDATE sects SET level=MAX(level, ?) WHERE sect_id=?", (1 + total // 5, sid))
            await tx.execute("INSERT INTO sect_treasury_logs(sect_id, player_id, action, asset, amount, ts) VALUES (?,?,?,?,?,?)",
                             (sid, pid, f"upgrade:{building}", "cur:linh_thach", str(cost), now()))
            await self._log(tx, sid, f"{BUILDINGS.get(building, {'name': 'Linh Mạch'})['name']} lên cấp {lvl + 1}")
            await tx.emit("SECT_BUILT", {"player_id": pid, "sect": sid, "building": building})
            return f"Nâng **{BUILDINGS.get(building, {'name': 'Linh Mạch'})['name']}** lên cấp {lvl + 1} (−{bignum.fmt(cost)} từ bảo khố)"

    async def daily_task(self, pid: int) -> list[str]:
        """Nhiệm vụ tông môn hằng ngày: tuần tra linh mạch → cống hiến + phúc lợi đan dược."""
        async with self.db.tx() as tx:
            m = await self._require(tx, pid)
            c = await tx.execute("INSERT OR IGNORE INTO welfare_claims(player_id, claim_key, claimed_at) VALUES (?,?,?)",
                                 (pid, f"sect_task:{day_key()}", now()))
            if c.rowcount == 0:
                raise GameError("Hôm nay đã làm nhiệm vụ tông môn.")
            contrib = 20 + 5 * m["level"]
            await tx.execute("UPDATE sect_members SET contribution=contribution+? WHERE player_id=?", (contrib, pid))
            await self.cur.add(tx, pid, "cong_hien", contrib)
            lines = [f"Tuần tra linh mạch tông môn: +{contrib} Cống Hiến"]
            b = json.loads(m["buildings"])
            if b.get("luyen_dan_phong"):
                q = b["luyen_dan_phong"]
                await self.inv.add(tx, pid, "tu_linh_dan", q, origin="phúc lợi tông môn")
                lines.append(f"Luyện Đan Phòng phát Tụ Linh Đan ×{q}")
            await tx.emit("SECT_DONATED", {"player_id": pid, "sect": m["sect_id"], "task": True})
            return lines

    # ---------------------------------------------------------------- tàng kinh các / truyền thừa
    async def library_donate(self, pid: int, tid: str) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, pid)
            row = await tx.fetchone("SELECT stage FROM player_techniques WHERE player_id=? AND technique_id=?", (pid, tid))
            if not row or row["stage"] < 2:
                raise GameError("Cần tu luyện công pháp này đến Đại Thành để chép vào Tàng Kinh Các.")
            b = json.loads(m["buildings"])
            count = await tx.fetchval("SELECT COUNT(*) FROM sect_library WHERE sect_id=?", (m["sect_id"],), 0)
            if count >= 3 + 3 * b.get("tang_kinh_cac", 0):
                raise GameError("Tàng Kinh Các đã đầy. Nâng cấp kiến trúc.")
            c = await tx.execute("INSERT OR IGNORE INTO sect_library(sect_id, technique_id, donated_by, ts) VALUES (?,?,?,?)",
                                 (m["sect_id"], tid, pid, now()))
            if c.rowcount == 0:
                raise GameError("Tàng Kinh Các đã có công pháp này.")
            td = self.game.techniques.get_def(tid)
            reward = 50 * (td["grade"] + 1)
            await self.cur.add(tx, pid, "cong_hien", reward)
            await self._log(tx, m["sect_id"], f"<@{pid}> chép {td['name']} vào Tàng Kinh Các")
            return f"Chép **{td['name']}** vào Tàng Kinh Các (+{reward} Cống Hiến)"

    async def library_learn(self, pid: int, tid: str) -> str:
        async with self.db.tx() as tx:
            m = await self._require(tx, pid)
            if not await tx.fetchval("SELECT 1 FROM sect_library WHERE sect_id=? AND technique_id=?", (m["sect_id"], tid)):
                raise GameError("Tàng Kinh Các không có công pháp này.")
            td = self.game.techniques.get_def(tid)
            cost = 100 * (td["grade"] + 1) ** 2
            await self.cur.add(tx, pid, "cong_hien", -cost)
            return await self.game.techniques.learn(tx, pid, tid) + f" (−{cost} Cống Hiến)"

    async def library(self, sid: int) -> list[dict]:
        return [dict(r) for r in await self.db.fetchall("SELECT * FROM sect_library WHERE sect_id=?", (sid,))]

    # ---------------------------------------------------------------- ngoại giao
    async def diplomacy(self, pid: int, other_sid: int, relation: str) -> str:
        if relation not in ("alliance", "hostile", "neutral"):
            raise GameError("Quan hệ: alliance | hostile | neutral")
        async with self.db.tx() as tx:
            m = await self._require(tx, pid, 3)
            sid = m["sect_id"]
            if sid == other_sid:
                raise GameError("Không thể thiết lập quan hệ với chính mình.")
            other = await tx.fetchone("SELECT * FROM sects WHERE sect_id=? AND disbanded=0", (other_sid,))
            if not other:
                raise GameError("Tông môn không tồn tại.")
            if relation == "alliance":
                pending = await tx.fetchval("SELECT relation FROM sect_relations WHERE sect_a=? AND sect_b=?", (other_sid, sid))
                if pending == "pending_alliance":
                    for a, b in ((sid, other_sid), (other_sid, sid)):
                        await tx.execute("INSERT INTO sect_relations(sect_a, sect_b, relation, since) VALUES (?,?,?,?) "
                                         "ON CONFLICT(sect_a, sect_b) DO UPDATE SET relation=excluded.relation, since=excluded.since",
                                         (a, b, "alliance", now()))
                    await self._log(tx, sid, f"Kết minh với {other['name']}")
                    await self._log(tx, other_sid, f"Kết minh với {m['name']}")
                    return f"🤝 Liên minh với **{other['name']}** được thiết lập!"
                await tx.execute("INSERT INTO sect_relations(sect_a, sect_b, relation, since) VALUES (?,?,?,?) "
                                 "ON CONFLICT(sect_a, sect_b) DO UPDATE SET relation=excluded.relation, since=excluded.since",
                                 (sid, other_sid, "pending_alliance", now()))
                return f"Đã gửi lời mời kết minh tới **{other['name']}**. Họ cần đáp lại bằng lời mời kết minh."
            for a, b in ((sid, other_sid), (other_sid, sid)):
                if relation == "neutral" or a == sid:
                    await tx.execute("INSERT INTO sect_relations(sect_a, sect_b, relation, since) VALUES (?,?,?,?) "
                                     "ON CONFLICT(sect_a, sect_b) DO UPDATE SET relation=excluded.relation, since=excluded.since",
                                     (a, b, relation, now()))
            await self._log(tx, sid, f"Tuyên bố quan hệ {relation} với {other['name']}")
            return f"Quan hệ với **{other['name']}**: {relation}"

    async def relations(self, sid: int) -> list[dict]:
        return [dict(r) for r in await self.db.fetchall("SELECT r.*, s.name FROM sect_relations r JOIN sects s ON s.sect_id=r.sect_b "
                                                        "WHERE r.sect_a=?", (sid,))]

    async def debate_tournament(self, pid: int, rng: random.Random | None = None) -> list[str]:
        """Đại hội luận đạo: xếp hạng thành viên theo đạo hạnh, phát cống hiến & mảnh đạo lý (1 lần/ngày/tông)."""
        rng = rng or random.Random()
        async with self.db.tx() as tx:
            m = await self._require(tx, pid, 2)
            sid = m["sect_id"]
            c = await tx.execute("INSERT OR IGNORE INTO world_state(key, value) VALUES (?,?)", (f"sect_debate:{sid}:{day_key()}", "1"))
            if c.rowcount == 0:
                raise GameError("Hôm nay tông môn đã tổ chức đại hội luận đạo.")
            members = [r[0] for r in await tx.fetchall("SELECT player_id FROM sect_members WHERE sect_id=?", (sid,))]
            scores = []
            for p in members:
                ctx = await self.game.players.load(p, tx)
                score = sum(d["level"] for d in ctx.daos) * 10 + ctx.realm_idx * 5 + ctx.stats["ngo_tinh"] + rng.randint(0, 20)
                scores.append((score, p, ctx))
            scores.sort(reverse=True)
            b = json.loads(m["buildings"])
            mult = 1 + 0.1 * b.get("dien_vo_truong", 0)
            lines = [f"🏛️ **Đại Hội Luận Đạo — {m['name']}**"]
            for rank, (score, p, ctx) in enumerate(scores[:10], start=1):
                contrib = int((60 - rank * 5) * mult)
                await self.cur.add(tx, p, "cong_hien", contrib)
                await tx.execute("UPDATE sect_members SET contribution=contribution+? WHERE player_id=?", (contrib, p))
                if rank <= 3:
                    await self.game.daos.gain_fragment(tx, ctx, rng, source="đại hội luận đạo", count=4 - rank)
                await tx.emit("SECT_DEBATE", {"player_id": p, "sect": sid, "rank": rank})
                lines.append(f"`#{rank}` <@{p}> — đạo hạnh {score} · +{contrib} cống hiến" + (" · mảnh đạo lý" if rank <= 3 else ""))
            await tx.execute("UPDATE sects SET reputation=reputation+? WHERE sect_id=?", (len(members) * 2, sid))
            await self._log(tx, sid, "Tổ chức đại hội luận đạo")
            return lines

    async def members(self, sid: int) -> list[dict]:
        return [dict(r) for r in await self.db.fetchall("SELECT m.*, p.dao_hieu, r.realm_idx FROM sect_members m "
                                                        "JOIN players p ON p.player_id=m.player_id "
                                                        "JOIN player_realms r ON r.player_id=m.player_id WHERE m.sect_id=? "
                                                        "ORDER BY m.contribution DESC", (sid,))]

    async def logs(self, sid: int) -> list[dict]:
        return [dict(r) for r in await self.db.fetchall("SELECT * FROM sect_logs WHERE sect_id=? ORDER BY id DESC LIMIT 15", (sid,))]
