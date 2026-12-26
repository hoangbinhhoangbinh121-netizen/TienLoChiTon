"""Màn hình công pháp, thần thông, túi đồ, pháp bảo, linh thú, nghề nghiệp."""
from __future__ import annotations

import json

import discord

from ..core import bignum
from ..core.errors import GameError
from ..services.beasts import beast_exp_next
from ..services.professions import exp_to_next
from .common import FormModal, OwnedView, Screen, add_field, embed, lines_block, parse_int, show
from .registry import screen

CATEGORY_NAMES = {"linh_thach": "Linh thạch", "linh_duoc": "Linh dược", "dan_duoc": "Đan dược", "khoang_thach": "Khoáng thạch",
                  "nguyen_lieu": "Nguyên liệu", "cong_phap": "Công pháp", "phap_bao": "Pháp bảo", "dao_van": "Đạo văn",
                  "truyen_thua": "Truyền thừa", "nhiem_vu": "Vật phẩm nhiệm vụ", "su_kien": "Vật phẩm sự kiện", "cong_cu": "Công cụ nghề",
                  "linh_vat": "Linh vật", "di_vat": "Di vật", "dao_khi": "Đạo khí"}
SLOT_NAMES = {"vu_khi": "Vũ khí", "ho_than": "Hộ thân", "bao_vat": "Bảo vật", "phu_tro": "Phụ trợ"}


def grade_name(game, g: int) -> str:
    return game.reg.grades[max(0, min(g, len(game.reg.grades) - 1))]


def note_field(e, note):
    if note:
        add_field(e, "Kết quả", lines_block(note if isinstance(note, list) else [note], 1000))


# ====================================================================== CÔNG PHÁP
@screen("congphap")
async def congphap_screen(game, user, guild_id, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    limit = reg.realm(ctx.realm_idx)["unlocks"]["max_techniques"]
    e = embed(game, "Công Pháp", "ui.technique", desc=f"Đã học {len(ctx.techniques)}/{limit}. Học công pháp mới bằng cách **sử dụng bí kíp** trong túi đồ.")
    note_field(e, note)
    for t in ctx.techniques[:10]:
        td = game.techniques.get_def(t["technique_id"])
        if not td:
            continue
        up = td["upgrade"]
        nxt = up[t["stage"] + 1]["mastery_req"] if t["stage"] + 1 < len(up) else None
        flaw = td.get("flaw")
        add_field(e, f"{'⭐ ' if t['is_main'] else ''}{td['name']} · {grade_name(game, td['grade'])} · {reg.elements[td['element']]['name']}",
                  f"{game.techniques.stage_name(t['stage'])} — thuần thục {t['mastery']}" + (f"/{nxt}" if nxt else " (tối đa)") +
                  f"\nHiệu suất ×{td['efficiency']} · " + ", ".join(f"{k}+{v}" for k, v in td["stats"].items()) +
                  (f"\n⚠️ Khiếm khuyết: {flaw['desc']}" + (" (đã khắc phục)" if t["flaw_fixed"] else "") if flaw else "") +
                  (" · *tự sáng tạo*" if td.get("custom") else ""))
    v = OwnedView(game, user.id, refresh=lambda: congphap_screen(game, user, guild_id))
    opts = [discord.SelectOption(label=(game.techniques.get_def(t["technique_id"]) or {"name": t["technique_id"]})["name"][:100],
                                 value=t["technique_id"]) for t in ctx.techniques[:25]]

    async def main(interaction, values):
        await show(interaction, await congphap_screen(game, user, guild_id, await game.techniques.set_main(user.id, values[0])))

    async def fix(interaction, values):
        await show(interaction, await congphap_screen(game, user, guild_id, await game.techniques.fix_flaw(user.id, values[0])))

    async def forget(interaction, values):
        await show(interaction, await congphap_screen(game, user, guild_id, await game.techniques.forget(user.id, values[0])))

    v.select("Đặt công pháp chủ tu…", opts, main, row=0)
    flawed = [o for o, t in zip(opts, ctx.techniques[:25]) if (game.techniques.get_def(t["technique_id"]) or {}).get("flaw") and not t["flaw_fixed"]]
    v.select("Khắc phục khiếm khuyết…", flawed, fix, row=1)
    v.select("Tán công (quên công pháp)…", [o for o, t in zip(opts, ctx.techniques[:25]) if not t["is_main"]], forget, row=2)

    async def create(interaction):
        async def submit(it, vals):
            a = _find_tech(game, ctx, vals["a"])
            b = _find_tech(game, ctx, vals["b"])
            data = await game.techniques.create(user.id, a, b, vals["name"])
            await show(it, await congphap_screen(game, user, guild_id,
                                                 f"Sáng tạo **{data['name']}** ({grade_name(game, data['grade'])}) — hiệu suất ×{data['efficiency']}, "
                                                 + ", ".join(f"{k}+{v_}" for k, v_ in data["stats"].items())))
        await interaction.response.send_modal(FormModal(game, "Diễn hóa công pháp mới", [
            ("a", "Công pháp gốc A (tên)", "đã Viên Mãn", None, True, False),
            ("b", "Công pháp gốc B (tên)", "đã Viên Mãn", None, True, False),
            ("name", "Tên công pháp mới", "2–24 ký tự", None, True, False)], submit))

    async def teach(interaction):
        async def submit(it, vals):
            tid = _find_tech(game, ctx, vals["tech"])
            sid = parse_int(vals["student"].strip("<@!>"), "ID đệ tử")
            msg = await game.techniques.teach(user.id, sid, tid)
            await show(it, await congphap_screen(game, user, guild_id, f"Truyền thụ cho <@{sid}>: {msg}"))
        await interaction.response.send_modal(FormModal(game, "Truyền thừa cho đệ tử", [
            ("tech", "Tên công pháp (≥ Đại Thành)", None, None, True, False),
            ("student", "ID Discord hoặc @mention đồng môn", None, None, True, False)], submit))

    async def skills(interaction):
        await show(interaction, await thanthong_screen(game, user, guild_id))

    v.button("Sáng tạo (dung hợp)", create, emoji="🧬", row=3)
    v.button("Truyền thụ", teach, emoji="🎓", row=3)
    v.button("Thần thông", skills, emoji=game.emoji.partial("ui.skill"), row=3)
    return Screen(e, v)


def _find_tech(game, ctx, query: str) -> str:
    from ..core.text import normalize
    q = normalize(query)
    for t in ctx.techniques:
        td = game.techniques.get_def(t["technique_id"])
        if td and (normalize(td["name"]) == q or t["technique_id"] == query):
            return t["technique_id"]
    raise GameError(f"Không tìm thấy công pháp đã học: {query}")


# ====================================================================== THẦN THÔNG
@screen("thanthong")
async def thanthong_screen(game, user, guild_id, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    slots = reg.realm(ctx.realm_idx)["unlocks"]["skill_slots"]
    e = embed(game, "Thần Thông", "ui.skill", desc=f"Ô thần thông: {slots}. Lĩnh ngộ thần thông mới bằng **Ngọc giản** trong túi đồ; "
                                                   "dùng lại ngọc giản đã học để tăng cấp.")
    note_field(e, note)
    equipped = {s["slot"]: s for s in ctx.skills if s["slot"] is not None}
    add_field(e, "Đang trang bị", "\n".join(f"Ô {i + 1}: " + (f"**{reg.skills[equipped[i]['skill_id']]['name']}** Lv.{equipped[i]['level']}"
                                                             if i in equipped else "—") for i in range(slots)))
    rows = []
    for s in ctx.skills:
        sd = reg.skills[s["skill_id"]]
        rows.append(f"{reg.elements[sd['element']]['emoji']} {sd['name']} Lv.{s['level']} · {sd['kind']} · uy lực ×{sd['power']} · "
                    f"{sd['mp']} linh lực · hồi {sd['cooldown']}" + (f" · {sd['status']} {sd['status_chance']}%" if sd.get("status") else ""))
    add_field(e, "Đã lĩnh ngộ", lines_block(rows, 1000))
    v = OwnedView(game, user.id, refresh=lambda: thanthong_screen(game, user, guild_id))
    state = {"slot": 0}

    async def pick_slot(interaction, values):
        state["slot"] = int(values[0])
        await interaction.response.defer()

    async def equip(interaction, values):
        await show(interaction, await thanthong_screen(game, user, guild_id, await game.techniques.equip_skill(user.id, values[0], state["slot"])))

    v.select("Chọn ô…", [discord.SelectOption(label=f"Ô {i + 1}", value=str(i), default=i == 0) for i in range(slots)], pick_slot, row=0)
    v.select("Trang bị thần thông vào ô…", [discord.SelectOption(label=reg.skills[s["skill_id"]]["name"], value=s["skill_id"])
                                            for s in ctx.skills[:25]], equip, row=1)
    return Screen(e, v)


# ====================================================================== TÚI ĐỒ
@screen("tuido")
async def tuido_screen(game, user, guild_id, category: str | None = None, note=None) -> Screen:
    await game.players.require(user.id)
    reg = game.reg
    items = await game.inventory.list(game.db, user.id)
    insts = await game.inventory.instances(game.db, user.id)
    cats = sorted({reg.items[i["item_id"]]["category"] for i in items if i["item_id"] in reg.items} |
                  {reg.items[i["item_id"]]["category"] for i in insts})
    category = category if category in cats else (cats[0] if cats else None)
    curs = await game.currency.all(game.db, user.id)
    e = embed(game, "Túi Đồ", "ui.inventory", desc=" · ".join(f"{game.emoji.get(c['emoji'])} {bignum.fmt(curs.get(c['id'], 0), True)}"
                                                              for c in reg.currencies.values()))
    note_field(e, note)
    rows, usable = [], []
    for it_row in sorted(items, key=lambda r: (-reg.items[r["item_id"]]["grade"], r["item_id"])):
        it = reg.items.get(it_row["item_id"])
        if not it or it["category"] != category:
            continue
        rows.append(f"{game.emoji.item(it)} **{it['name']}** ×{it_row['qty']} · {grade_name(game, it['grade'])}{' 🔒' if it_row['locked'] else ''}")
        if it.get("use"):
            usable.append(it)
    for inst in insts:
        it = reg.items[inst["item_id"]]
        if it["category"] == category:
            rows.append(f"{game.emoji.item(it)} **{it['name']}** +{inst['level']} `{inst['instance_id']}`{' 🔒' if inst['locked'] else ''}")
    add_field(e, CATEGORY_NAMES.get(category, "Trống") if category else "Trống", lines_block(rows, 1020))
    v = OwnedView(game, user.id, refresh=lambda: tuido_screen(game, user, guild_id, category))

    async def pick_cat(interaction, values):
        await show(interaction, await tuido_screen(game, user, guild_id, values[0]))

    v.select("Phân loại…", [discord.SelectOption(label=CATEGORY_NAMES.get(c, c), value=c, default=c == category) for c in cats], pick_cat, row=0)

    async def use(interaction, values):
        it = reg.items[values[0]]
        t = it["use"]["type"]
        if t in ("choice", "choice_realm_artifact"):
            await show(interaction, await choice_screen(game, user, guild_id, it))
            return

        async def submit(i2, vals):
            qty = parse_int(vals["qty"], "Số lượng", 1, 99)
            await show(i2, await tuido_screen(game, user, guild_id, category, await game.items.use(user.id, it["id"], qty)))

        if it["stackable"] and t not in ("learn_technique", "learn_skill", "legacy", "reroll_root"):
            await interaction.response.send_modal(FormModal(game, f"Dùng {it['name']}", [("qty", "Số lượng (1–99)", "1", "1", True, False)], submit))
        else:
            await show(interaction, await tuido_screen(game, user, guild_id, category, await game.items.use(user.id, it["id"], 1)))

    v.select("Sử dụng vật phẩm…", [discord.SelectOption(label=it["name"][:100], value=it["id"], description=it["desc"][:100]) for it in usable[:25]],
             use, row=1)
    lockable = [reg.items[r["item_id"]] for r in items if r["item_id"] in reg.items and reg.items[r["item_id"]]["category"] == category][:25]

    async def lock(interaction, values):
        await show(interaction, await tuido_screen(game, user, guild_id, category, await game.items.toggle_lock(user.id, values[0])))

    v.select("Khóa / mở khóa…", [discord.SelectOption(label=it["name"][:100], value=it["id"]) for it in lockable], lock, row=2)

    async def artifacts(interaction):
        await show(interaction, await phapbao_screen(game, user, guild_id))

    v.button("Pháp bảo", artifacts, emoji=game.emoji.partial("ui.artifact"), row=3)
    return Screen(e, v)


async def choice_screen(game, user, guild_id, it: dict) -> Screen:
    ctx = await game.players.load(user.id)
    pool = game.items.choice_pool(it, ctx.realm_idx)
    e = embed(game, f"Mở {it['name']}", "ui.inventory", desc="Chọn một phần thưởng trong rương tự chọn.")
    v = OwnedView(game, user.id)

    async def pick(interaction, values):
        lines = await game.items.use(user.id, it["id"], 1, choice=values[0])
        await show(interaction, await tuido_screen(game, user, guild_id, it["category"], lines))

    v.select("Chọn phần thưởng…", [discord.SelectOption(label=game.reg.items[i]["name"][:100], value=i,
                                                       description=f"{grade_name(game, game.reg.items[i]['grade'])} · {game.reg.items[i]['desc']}"[:100])
                                   for i in pool[:25]], pick, row=0)
    return Screen(e, v)


# ====================================================================== PHÁP BẢO
@screen("phapbao")
async def phapbao_screen(game, user, guild_id, note=None, selected: str | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    insts = await game.inventory.instances(game.db, user.id)
    equipped = {a["instance_id"]: a["slot"] for a in ctx.artifacts}
    e = embed(game, "Pháp Bảo & Trang Bị", "ui.artifact", desc="Mỗi pháp bảo là một instance độc nhất. Pháp bảo đặc biệt có thể sinh linh trí, "
                                                               "ghi nhớ chủ nhân và tiến hóa khi ôn dưỡng.")
    note_field(e, note)
    add_field(e, "Đang trang bị", "\n".join(f"{SLOT_NAMES.get(a['slot'], a['slot'])}: {game.emoji.item(reg.items[a['item_id']])} "
                                             f"**{reg.items[a['item_id']]['name']}** +{a['level']}" for a in ctx.artifacts) or "—")
    rows = []
    for i in insts[:15]:
        it = reg.items[i["item_id"]]
        tag = " ⚔️" if i["instance_id"] in equipped else ""
        rows.append(f"`{i['instance_id']}` {it['name']} +{i['level']} · {grade_name(game, it['grade'])}{tag}{' 🔒' if i['locked'] else ''}"
                    f"{' ♾️' if i['inheritable'] else ''}")
    add_field(e, f"Kho pháp bảo ({len(insts)})", "\n".join(rows) or "Chưa có pháp bảo")
    sel = next((i for i in insts if i["instance_id"] == selected), None)
    if sel:
        o = await game.items.origin(user.id, sel["instance_id"])
        it = o["def"]
        ins = json.loads(sel["inscriptions"])
        add_field(e, f"Chi tiết · {it['name']} +{sel['level']}",
                  f"Ô: {SLOT_NAMES.get(it.get('slot'), it.get('slot'))} · " + ", ".join(f"{k}+{v}" for k, v in it.get("stats", {}).items()) +
                  f"\nĐạo văn: {', '.join(reg.items[x]['name'] for x in ins) or '—'}\nLinh trí: {o['sentience_name']} ({sel['sentience']})"
                  f"\nNguồn gốc: {sel['origin']}\nKý ức: " + " · ".join(m["event"] for m in o["memory"][-3:]))
    v = OwnedView(game, user.id, refresh=lambda: phapbao_screen(game, user, guild_id, None, selected))

    async def pick(interaction, values):
        await show(interaction, await phapbao_screen(game, user, guild_id, None, values[0]))

    v.select("Chọn pháp bảo…", [discord.SelectOption(label=f"{reg.items[i['item_id']]['name']} +{i['level']}"[:100], value=i["instance_id"],
                                                    description=i["instance_id"], default=i["instance_id"] == selected) for i in insts[:25]], pick, row=0)
    if sel:
        iid = sel["instance_id"]

        async def act(interaction, fn):
            res = await fn()
            await show(interaction, await phapbao_screen(game, user, guild_id, res, iid if fn is not dismantle_fn else None))

        is_eq = iid in equipped

        async def equip(interaction):
            await act(interaction, lambda: game.items.unequip(user.id, equipped[iid]) if is_eq else game.items.equip(user.id, iid))

        async def enhance(interaction):
            await act(interaction, lambda: game.items.enhance(user.id, iid))

        async def lock(interaction):
            await act(interaction, lambda: game.items.toggle_lock(user.id, iid))

        async def inherit(interaction):
            await act(interaction, lambda: game.items.set_inheritable(user.id, iid))

        def dismantle_fn():
            return game.items.dismantle(user.id, iid)

        async def dismantle(interaction):
            await act(interaction, dismantle_fn)

        v.button("Tháo" if is_eq else "Trang bị", equip, emoji="🛡️", row=1)
        v.button("Cường hóa", enhance, emoji="🔨", row=1)
        v.button("Khóa/Mở", lock, emoji="🔒", row=1)
        v.button("Kế thừa luân hồi", inherit, emoji="♾️", row=1)
        v.button("Phân giải", dismantle, emoji="💥", style=discord.ButtonStyle.danger, row=1)
        dv = [r for r in await game.inventory.list(game.db, user.id) if reg.items.get(r["item_id"], {}).get("category") == "dao_van"]

        async def inscribe(interaction, values):
            await act(interaction, lambda: game.items.inscribe(user.id, iid, values[0]))

        v.select("Khảm đạo văn…", [discord.SelectOption(label=f"{reg.items[r['item_id']]['name']} ×{r['qty']}"[:100], value=r["item_id"])
                                   for r in dv[:25]], inscribe, row=2)
    return Screen(e, v)


# ====================================================================== LINH THÚ
@screen("linhthu")
async def linhthu_screen(game, user, guild_id, note=None, selected: int | None = None) -> Screen:
    beasts = await game.beasts.list(user.id)
    reg = game.reg
    e = embed(game, "Linh Thú", "ui.beast", desc="Kết duyên linh thú khi khám phá. Cho ăn bằng linh dược/đan dược trong túi đồ "
                                                 "(vật phẩm *thức ăn linh thú*). Linh thú hỗ trợ chiến đấu, khám phá, nghề nghiệp và nội cảnh.")
    note_field(e, note)
    for b in beasts[:8]:
        sp = reg.beasts[b["species_id"]]
        add_field(e, f"{'⭐ ' if b['active'] else ''}{'🏞️ ' if b['in_inner_world'] else ''}{b['nickname'] or sp['name']} · Lv.{b['level']}",
                  f"{sp['name']} · {reg.elements[sp['element']]['name']} · tính cách {b['personality']}\n"
                  f"Gắn kết {b['bond']} · huyết mạch {b['bloodline']} · hỗ trợ {sp['support']}\n"
                  f"EXP {b['exp']}/{beast_exp_next(b['level'])} · tiến hóa: " +
                  (f"{reg.beasts[sp['evolve_to']]['name']} (Lv.{sp['evolve_level']})" if sp.get("evolve_to") else "đỉnh"), True)
    if not beasts:
        add_field(e, "Chưa có linh thú", "Dùng `?khampha` để gặp linh thú hoang dã.")
    v = OwnedView(game, user.id, refresh=lambda: linhthu_screen(game, user, guild_id, None, selected))

    async def pick(interaction, values):
        await show(interaction, await linhthu_screen(game, user, guild_id, None, int(values[0])))

    v.select("Chọn linh thú…", [discord.SelectOption(label=f"{b['nickname'] or reg.beasts[b['species_id']]['name']} Lv.{b['level']}"[:100],
                                                    value=str(b["beast_uid"]), default=b["beast_uid"] == selected) for b in beasts[:25]], pick, row=0)
    if selected is not None and any(b["beast_uid"] == selected for b in beasts):
        uid = selected

        def mk(fn):
            async def cb(interaction):
                res = await fn()
                await show(interaction, await linhthu_screen(game, user, guild_id, res, uid))
            return cb

        v.button("Đồng hành", mk(lambda: game.beasts.set_active(user.id, uid)), emoji="⭐", row=1)
        v.button("Vào/Ra nội cảnh", mk(lambda: game.beasts.toggle_inner(user.id, uid)), emoji="🏞️", row=1)
        v.button("Huấn luyện", mk(lambda: game.beasts.train(user.id, uid)), emoji="🥋", row=1)
        v.button("Tiến hóa", mk(lambda: game.beasts.evolve(user.id, uid)), emoji="🧬", row=2)
        v.button("Thức tỉnh huyết mạch", mk(lambda: game.beasts.awaken(user.id, uid)), emoji="🩸", row=2)

        async def rename(interaction):
            async def submit(it, vals):
                await show(it, await linhthu_screen(game, user, guild_id, await game.beasts.rename(user.id, uid, vals["name"]), uid))
            await interaction.response.send_modal(FormModal(game, "Đặt tên linh thú", [("name", "Tên mới", None, None, True, False)], submit))
        v.button("Đặt tên", rename, emoji="✏️", row=2)
    return Screen(e, v)


# ====================================================================== NGHỀ NGHIỆP
@screen("nghenghiep")
async def nghenghiep_screen(game, user, guild_id, prof: str | None = None, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    e = embed(game, "Nghề Nghiệp", "ui.profession", desc="20 nghề liên kết: Linh Thực Sư cung cấp linh dược cho Luyện Đan Sư, "
                                                         "Luyện Khí Sư chế công cụ cho Trận Pháp Sư…")
    note_field(e, note)
    mine = ctx.professions
    add_field(e, "Nghề đã học", "\n".join(f"{game.emoji.get('prof.%s_%d' % (k, p['level'] >= 30))} **{reg.professions[k]['name']}** Lv.{p['level']} "
                                          f"({p['exp']}/{exp_to_next(p['level'])}) · chế tạo {p['crafted']}" for k, p in mine.items()) or "Chưa học nghề")
    v = OwnedView(game, user.id, refresh=lambda: nghenghiep_screen(game, user, guild_id, prof))

    async def pick(interaction, values):
        await show(interaction, await nghenghiep_screen(game, user, guild_id, values[0]))

    v.select("Xem nghề…", [discord.SelectOption(label=p["name"], value=p["id"], description=p["desc"][:100], default=p["id"] == prof,
                                                emoji=game.emoji.partial(p["emoji"]))
                           for p in reg.professions.values()], pick, row=0)
    if prof:
        p = reg.professions[prof]
        prow = mine.get(prof)
        titles = ", ".join("%s (Lv.%s)" % (t["title"], t["level"]) for t in p["titles"])
        add_field(e, f"{p['name']}", f"{p['desc']}\nLiên kết: {', '.join(reg.professions[s]['name'] for s in p['synergy'])}\n"
                  f"Công cụ: {', '.join(reg.items[t]['name'] for t in p['tools'])}\n"
                  f"Danh hiệu: {titles}")
        specs = json.loads(prow["specs"]) if prow else []
        add_field(e, "Cây chuyên môn", "\n".join(f"{'✅' if s['id'] in specs else '▫️'} {s['name']} (Lv.{s['level_req']}) — {s['effect']} {s['value']:+d}%"
                                                 for s in p["spec_tree"]))
        recipes = game.professions.recipes_for(prof)
        lvl = prow["level"] if prow else 0
        add_field(e, "Công thức", lines_block([f"{'✅' if lvl >= r['level_req'] else '🔒'} Lv.{r['level_req']} **{reg.items[r['output']]['name']}** ×{r['qty']} ← "
                                               + ", ".join(f"{reg.items[i['item']]['name']}×{i['qty']}" for i in r["inputs"]) for r in recipes[:12]], 1020))
        if not prow:
            async def learn(interaction):
                await show(interaction, await nghenghiep_screen(game, user, guild_id, prof, await game.professions.learn(user.id, prof)))
            v.button("Bái nhập nghề", learn, emoji="🎓", style=discord.ButtonStyle.success, row=3)
        else:
            async def craft(interaction, values):
                rid = values[0]

                async def submit(it, vals):
                    n = parse_int(vals["n"], "Số mẻ", 1, 10)
                    res = await game.professions.craft(user.id, rid, n)
                    await show(it, await nghenghiep_screen(game, user, guild_id, prof, res["lines"]))
                await interaction.response.send_modal(FormModal(game, "Chế tạo", [("n", "Số mẻ (1–10)", "1", "1", True, False)], submit))

            v.select("Chế tạo…", [discord.SelectOption(label=f"{reg.items[r['output']]['name']} (Lv.{r['level_req']})"[:100], value=r["id"])
                                  for r in recipes if r["level_req"] <= lvl][:25], craft, row=1)

            async def spec(interaction, values):
                await show(interaction, await nghenghiep_screen(game, user, guild_id, prof, await game.professions.choose_spec(user.id, prof, values[0])))
            v.select("Lĩnh hội chuyên môn…", [discord.SelectOption(label=s["name"], value=s["id"], description=f"Lv.{s['level_req']} {s['effect']}")
                                             for s in p["spec_tree"] if s["id"] not in specs], spec, row=2)
    return Screen(e, v)
