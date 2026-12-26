"""Technique Service: công pháp (học, thuần thục, chủ tu, khiếm khuyết, dung hợp/sáng tạo cân bằng, truyền thụ)
và thần thông (lĩnh ngộ, trang bị ô)."""
from __future__ import annotations

import hashlib
import json

from ..core.clock import now
from ..core.db import Tx
from ..core.errors import GameError
from ..core.events import TECHNIQUE_LEARNED
from .base import Service


class TechniqueService(Service):
    def __init__(self, game):
        super().__init__(game)
        self._custom: dict[str, dict] = {}

    async def load_custom(self) -> None:
        for r in await self.db.fetchall("SELECT technique_id, data FROM custom_techniques"):
            self._custom[r[0]] = json.loads(r[1])

    def get_def(self, tid: str) -> dict | None:
        return self.reg.techniques.get(tid) or self._custom.get(tid)

    def stage_name(self, stage: int) -> str:
        return self.reg.meta["mastery_names"][min(stage, 5)]

    async def learn(self, tx: Tx, pid: int, tid: str, ctx=None, check: bool = True) -> str:
        td = self.get_def(tid)
        if not td:
            raise GameError("Công pháp không tồn tại.")
        ctx = ctx or await self.game.players.load(pid, tx)
        if any(t["technique_id"] == tid for t in ctx.techniques):
            raise GameError(f"Đã học **{td['name']}**.")
        if check:
            if ctx.realm_idx < td["req"]["realm"]:
                raise GameError(f"Cần cảnh giới **{self.reg.realm(td['req']['realm'])['name']}** để học {td['name']}.")
            root = self.reg.roots[ctx.talents["root_id"]]
            if td["req"].get("element_affinity") and td["element"] not in root["elements"] and "hon_don" not in root["elements"]:
                raise GameError(f"{td['name']} đòi hỏi linh căn hệ {self.reg.elements[td['element']]['name']}.")
            limit = self.reg.realm(ctx.realm_idx)["unlocks"]["max_techniques"]
            if len(ctx.techniques) >= limit:
                raise GameError(f"Thức hải chỉ chứa {limit} công pháp ở cảnh giới này. Dùng `?congphap quen <tên>` để phế bỏ.")
        await tx.execute("INSERT INTO player_techniques(player_id, technique_id, learned_at, is_main) VALUES (?,?,?,?)",
                         (pid, tid, now(), 0 if ctx.main_technique else 1))
        await tx.emit(TECHNIQUE_LEARNED, {"player_id": pid, "technique": tid})
        await self.game.daos.record_action(tx, pid, "technique", 10)
        return f"Học thành công **{td['name']}** ({self.reg.grade_name(td['grade'])} phẩm)"

    async def forget(self, pid: int, tid: str) -> str:
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT is_main FROM player_techniques WHERE player_id=? AND technique_id=?", (pid, tid))
            if not row:
                raise GameError("Chưa học công pháp này.")
            if row["is_main"]:
                raise GameError("Không thể phế bỏ công pháp chủ tu. Đổi chủ tu trước.")
            await tx.execute("DELETE FROM player_techniques WHERE player_id=? AND technique_id=?", (pid, tid))
            return f"Đã phế bỏ **{self.get_def(tid)['name']}**"

    async def set_main(self, pid: int, tid: str) -> str:
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT 1 FROM player_techniques WHERE player_id=? AND technique_id=?", (pid, tid))
            if not row:
                raise GameError("Chưa học công pháp này.")
            await tx.execute("UPDATE player_techniques SET is_main=0 WHERE player_id=?", (pid,))
            await tx.execute("UPDATE player_techniques SET is_main=1 WHERE player_id=? AND technique_id=?", (pid, tid))
            return f"Chuyển chủ tu sang **{self.get_def(tid)['name']}**"

    async def add_mastery(self, tx: Tx, pid: int, amount: int) -> list[str]:
        row = await tx.fetchone("SELECT * FROM player_techniques WHERE player_id=? AND is_main=1", (pid,))
        if not row:
            return []
        td = self.get_def(row["technique_id"])
        if not td:
            return []
        bonus = 0
        b = await tx.fetchval("SELECT level FROM inner_world_buildings WHERE player_id=? AND building_id='tang_kinh_cac'", (pid,), 0)
        bonus += b * 3
        mastery = row["mastery"] + amount * (100 + bonus) // 100
        stage = row["stage"]
        out = []
        while stage + 1 < len(td["upgrade"]) and mastery >= td["upgrade"][stage + 1]["mastery_req"]:
            stage += 1
            out.append(f"📜 **{td['name']}** đạt **{td['upgrade'][stage]['name']}**")
        await tx.execute("UPDATE player_techniques SET mastery=?, stage=? WHERE player_id=? AND technique_id=?",
                         (mastery, stage, pid, row["technique_id"]))
        return out

    async def fix_flaw(self, pid: int, tid: str) -> str:
        td = self.get_def(tid)
        if not td or not td.get("flaw"):
            raise GameError("Công pháp này không có khiếm khuyết.")
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT * FROM player_techniques WHERE player_id=? AND technique_id=?", (pid, tid))
            if not row:
                raise GameError("Chưa học công pháp này.")
            if row["flaw_fixed"]:
                raise GameError("Khiếm khuyết đã được khắc phục.")
            if row["stage"] < 2:
                raise GameError("Cần đạt **Đại Thành** mới đủ hiểu biết để sửa khiếm khuyết.")
            await self.inv.remove(tx, pid, "ngo_dao_thach", 2 + td["grade"])
            await self.cur.add(tx, pid, "linh_thach", -(2000 * (td["grade"] + 1) ** 2))
            await tx.execute("UPDATE player_techniques SET flaw_fixed=1 WHERE player_id=? AND technique_id=?", (pid, tid))
            return f"Khắc phục khiếm khuyết **{td['flaw']['desc']}** của {td['name']}"

    def balanced_fusion(self, a: dict, b: dict, name: str) -> dict:
        """Bộ quy tắc cân bằng: chỉ số suy ra từ hai công pháp gốc, không cho nhập tay."""
        grade = min(11, max(a["grade"], b["grade"]) + (1 if a["grade"] == b["grade"] else 0))
        eff = round(min(1.0 + 0.2 * grade, (a["efficiency"] + b["efficiency"]) / 2 * 1.08), 2)
        stats: dict[str, int] = {}
        for src in (a["stats"], b["stats"]):
            for k, v in src.items():
                stats[k] = stats.get(k, 0) + v
        budget = 6 + grade * 4
        total = sum(stats.values())
        if total > budget:
            stats = {k: max(1, v * budget // total) for k, v in stats.items()}
        tid = "cp_" + hashlib.sha1(f"{a['id']}|{b['id']}|{name}".encode()).hexdigest()[:10]
        mastery_names = self.reg.meta["mastery_names"]
        return {"id": tid, "name": name, "grade": grade, "element": a["element"], "special": False, "custom": True,
                "req": {"realm": max(a["req"]["realm"], b["req"]["realm"]), "element_affinity": False},
                "efficiency": eff, "stats": stats, "max_realm": min(35, max(a["max_realm"], b["max_realm"]) + 2), "flaw": None,
                "parents": [a["id"], b["id"]],
                "upgrade": [{"stage": i, "name": m, "mastery_req": 130 * (i + 1) * (i + 1) * (1 + grade // 3), "eff_bonus": 0.08 * i}
                            for i, m in enumerate(mastery_names)]}

    async def create(self, pid: int, a_id: str, b_id: str, name: str) -> dict:
        from ..core.text import valid_name
        if not valid_name(name):
            raise GameError("Tên công pháp không hợp lệ (2–24 ký tự).")
        async with self.db.tx() as tx:
            ctx = await self.game.players.load(pid, tx)
            if ctx.realm_idx < 12:
                raise GameError("Sáng tạo công pháp mở từ **Kiến Đạo Cảnh**.")
            rows = {t["technique_id"]: t for t in ctx.techniques}
            for tid in (a_id, b_id):
                if tid not in rows:
                    raise GameError("Cần học cả hai công pháp gốc.")
                if rows[tid]["stage"] < 3:
                    raise GameError("Hai công pháp gốc phải đạt **Viên Mãn**.")
            a, b = self.get_def(a_id), self.get_def(b_id)
            data = self.balanced_fusion(a, b, name.strip())
            if self.get_def(data["id"]):
                raise GameError("Công pháp với tổ hợp & tên này đã tồn tại.")
            await self.inv.remove(tx, pid, "ngo_dao_thach", 5 + data["grade"])
            await tx.execute("INSERT INTO custom_techniques(technique_id, creator_id, name, data, created_at) VALUES (?,?,?,?,?)",
                             (data["id"], pid, data["name"], json.dumps(data, ensure_ascii=False), now()))
            self._custom[data["id"]] = data
            try:
                await self.learn(tx, pid, data["id"], ctx, check=False)
            except Exception:
                self._custom.pop(data["id"], None)
                raise
            return data

    async def teach(self, teacher: int, student: int, tid: str) -> str:
        """Truyền thừa cho đệ tử: người dạy phải Đại Thành, cùng tông môn; đệ tử nhận bí kíp."""
        td = self.get_def(tid)
        if not td:
            raise GameError("Công pháp không tồn tại.")
        async with self.db.tx() as tx:
            row = await tx.fetchone("SELECT stage FROM player_techniques WHERE player_id=? AND technique_id=?", (teacher, tid))
            if not row or row["stage"] < 2:
                raise GameError("Cần tu luyện công pháp đến **Đại Thành** để truyền thụ.")
            s1 = await tx.fetchval("SELECT sect_id FROM sect_members WHERE player_id=?", (teacher,))
            s2 = await tx.fetchval("SELECT sect_id FROM sect_members WHERE player_id=?", (student,))
            if not s1 or s1 != s2:
                raise GameError("Chỉ truyền thụ cho đồng môn cùng tông môn.")
            sctx = await self.game.players.load(student, tx)
            await self.cur.add(tx, teacher, "linh_thach", -(1000 * (td["grade"] + 1)))
            msg = await self.learn(tx, student, tid, sctx)
            await tx.execute("UPDATE player_techniques SET mastery=? WHERE player_id=? AND technique_id=?",
                             (td["upgrade"][1]["mastery_req"] // 2, student, tid))
            await self.cur.add(tx, teacher, "danh_vong", 3)
            await tx.emit("TECHNIQUE_TAUGHT", {"player_id": teacher, "student": student, "technique": tid})
            return msg

    # ---------------------------------------------------------------- thần thông
    async def learn_skill(self, tx: Tx, pid: int, sid: str) -> str:
        sd = self.reg.skills.get(sid)
        if not sd:
            raise GameError("Thần thông không tồn tại.")
        realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
        if realm < sd["realm_req"]:
            raise GameError(f"Cần cảnh giới **{self.reg.realm(sd['realm_req'])['name']}**.")
        row = await tx.fetchone("SELECT level FROM player_skills WHERE player_id=? AND skill_id=?", (pid, sid))
        if row:
            if row["level"] >= 10:
                raise GameError("Thần thông đã đạt cấp tối đa.")
            await tx.execute("UPDATE player_skills SET level=level+1 WHERE player_id=? AND skill_id=?", (pid, sid))
            return f"Thần thông **{sd['name']}** tăng lên cấp {row['level'] + 1}"
        await tx.execute("INSERT INTO player_skills(player_id, skill_id) VALUES (?,?)", (pid, sid))
        return f"Lĩnh ngộ thần thông **{sd['name']}**"

    async def equip_skill(self, pid: int, sid: str, slot: int) -> str:
        async with self.db.tx() as tx:
            realm = await tx.fetchval("SELECT realm_idx FROM player_realms WHERE player_id=?", (pid,), 0)
            slots = self.reg.realm(realm)["unlocks"]["skill_slots"]
            if not 0 <= slot < slots:
                raise GameError(f"Ô thần thông hợp lệ: 1–{slots}.")
            if not await tx.fetchval("SELECT 1 FROM player_skills WHERE player_id=? AND skill_id=?", (pid, sid)):
                raise GameError("Chưa lĩnh ngộ thần thông này.")
            await tx.execute("UPDATE player_skills SET slot=NULL WHERE player_id=? AND slot=?", (pid, slot))
            await tx.execute("UPDATE player_skills SET slot=? WHERE player_id=? AND skill_id=?", (slot, pid, sid))
            return f"Trang bị **{self.reg.skills[sid]['name']}** vào ô {slot + 1}"
