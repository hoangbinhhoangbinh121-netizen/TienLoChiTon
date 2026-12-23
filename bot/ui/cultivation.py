"""Màn hình tu luyện: tuluyen, bequan, ngodao, dotpha (+ thử thách), phahan, linhcan, thechat, daochung, daodao, noicanh."""
from __future__ import annotations

import asyncio
import json

import discord

from ..core import bignum
from ..core.text import bar
from ..services.cultivation import CLOSED_MODES, NGODAO_METHODS
from .battle import battle_screen
from .cards import attach_card, breakthrough_card, cultivation_card
from ..services.odds import pct
from .common import (COLOR_ERR, COLOR_OK, FormModal, OwnedView, Paginator, Screen, add_field, attach_banner, embed, lines_block,
                     parse_int, show)
from .registry import screen
from .screens import realm_text, settings_of


# ====================================================================== TU LUYỆN
@screen("tuluyen")
async def tuluyen_screen(game, user, guild_id, result=None) -> Screen:
    ctx = await game.players.load(user.id)
    rd = game.reg.realm(ctx.realm_idx)
    req = game.stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
    if result is None:
        e = embed(game, "Linh Tức Tuần Hoàn", "ui.cultivate", color=rd["color"],
                  desc=f"{realm_text(game, ctx)}\nHấp thu → Chuyển hóa → Vận chuyển → Tinh luyện → Tích lũy → Củng cố.")
        f = game.stats.cultivation_factors(ctx)
        add_field(e, "Hệ số hiện tại", "\n".join(f"• {k}: ×{v:.2f}" for k, v in f.items()))
        add_field(e, "Tổng hiệu suất", f"×{game.stats.product(f):.2f}", True)
        add_field(e, "Mệt mỏi", f"{game.stats.current_fatigue(ctx)}/200", True)
    else:
        e = embed(game, f"Tu luyện +{bignum.fmt(result.gain, True)} tu vi", "ui.cultivate", color=rd["color"],
                  desc=lines_block(result.steps, 2000))
        add_field(e, "Hiệu suất", " · ".join(f"{k} ×{v:.2f}" for k, v in result.factors.items()))
        if result.extras:
            add_field(e, "Thu hoạch", lines_block(result.extras, 1000))
        if result.capped:
            add_field(e, "⚠️ Bình cảnh", "Tu vi đã chạm giới hạn tích lũy, hãy đột phá (`?dotpha`).")
        add_field(e, "Mệt mỏi", f"{result.fatigue}/200 — luân phiên khám phá, chiến đấu để hồi phục", True)
    add_field(e, "Tu vi", f"{bignum.fmt(ctx.tu_vi, True)} / {bignum.fmt(req, True)}\n{bar(min(ctx.tu_vi, req), req)}")
    v = OwnedView(game, user.id, refresh=lambda: tuluyen_screen(game, user, guild_id))

    async def cultivate(interaction):
        res = await game.cultivation.cultivate(user.id)
        await show(interaction, await tuluyen_screen(game, user, guild_id, res))

    async def closed(interaction):
        await show(interaction, await bequan_screen(game, user, guild_id))

    async def brk(interaction):
        await show(interaction, await dotpha_screen(game, user, guild_id))

    v.button("Tu luyện", cultivate, emoji=game.emoji.partial("ui.cultivate"), style=discord.ButtonStyle.success, row=0)
    v.button("Bế quan", closed, emoji=game.emoji.partial("ui.closed_door"), row=0)
    v.button("Đột phá", brk, emoji=game.emoji.partial("ui.breakthrough"), row=0)
    return attach_card(Screen(e, v), await asyncio.to_thread(cultivation_card, game, ctx, result), settings_of(ctx))


# ====================================================================== BẾ QUAN
@screen("bequan")
async def bequan_screen(game, user, guild_id, note: list[str] | None = None) -> Screen:
    await game.players.require(user.id)
    st = await game.cultivation.closed_status(user.id)
    e = embed(game, "Bế Quan", "ui.closed_door", desc="Bế quan tính theo thời gian thực, vẫn tiến triển khi ngoại tuyến. "
                                                      "Xuất quan sớm nhận 80% hiệu quả phần đã tu.")
    if note:
        add_field(e, "Kết quả", lines_block(note, 1000))
    v = OwnedView(game, user.id, refresh=lambda: bequan_screen(game, user, guild_id))
    if st:
        m = CLOSED_MODES[st["mode"]]
        add_field(e, "Đang bế quan", f"**{m['name']}** — {m['desc']}\nBắt đầu <t:{st['start']}:R>, kết thúc <t:{st['start'] + st['total']}:R>\n"
                                     f"{bar(st['elapsed'], st['total'])} {st['elapsed'] * 100 // max(1, st['total'])}%")

        async def finish(interaction):
            res = await game.cultivation.closed_finish(user.id)
            lines = [f"Chế độ **{CLOSED_MODES[res['mode']]['name']}** — {res['hours']} giờ" + (" (xuất quan sớm)" if res["early"] else ""),
                     f"Tu vi +{bignum.fmt(res['gain'], True)}"] + res["lines"]
            await show(interaction, await bequan_screen(game, user, guild_id, lines))

        v.button("Xuất quan", finish, emoji="🚪", style=discord.ButtonStyle.danger if not st["done"] else discord.ButtonStyle.success)
    else:
        add_field(e, "Các chế độ", "\n".join(f"• **{m['name']}** — {m['desc']}" for m in CLOSED_MODES.values()))
        state = {"mode": "tinh_luyen"}

        async def pick(interaction, values):
            state["mode"] = values[0]
            await interaction.response.defer()

        v.select("Chế độ bế quan…", [discord.SelectOption(label=m["name"], value=k, description=m["desc"][:100], default=(k == "tinh_luyen"))
                                     for k, m in CLOSED_MODES.items()], pick, row=0)
        for hrs in (1, 4, 8, 12, 24):
            async def start(interaction, _h=hrs):
                await game.cultivation.closed_start(user.id, state["mode"], _h)
                await show(interaction, await bequan_screen(game, user, guild_id, [f"Bắt đầu bế quan {_h} giờ."]))
            v.button(f"{hrs} giờ", start, emoji="⏳", row=1)
    return Screen(e, v)


# ====================================================================== NGỘ ĐẠO
@screen("ngodao")
async def ngodao_screen(game, user, guild_id, note: list[str] | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    frags = await game.daos.fragments(user.id)
    reg = game.reg
    e = embed(game, "Ngộ Đạo", "ui.enlighten", desc="Thu thập **mảnh đạo lý** qua quan sát thiên địa, cổ thư, bí cảnh, luận đạo NPC, "
                                                   "nghề nghiệp, nhiệm vụ, sự kiện thế giới. Đủ mảnh thì **kết hợp** để lĩnh ngộ đại đạo.")
    if note:
        add_field(e, "Cảm ngộ", lines_block(note, 1000))
    add_field(e, "Cảm ngộ tích lũy", str(ctx.stats["cam_ngo"]), True)
    lv = {d["dao_id"]: d["level"] for d in ctx.daos}
    rows = []
    for f in frags[:15]:
        d = reg.daos[f["dao_id"]]
        lvl = lv.get(f["dao_id"], 0)
        need = d["evolve"]["level_req_fragments"][lvl] if lvl < 9 else 0
        rows.append(f"{game.emoji.get(d['emoji'])} {d['name']} — {f['count']}/{need or '—'} mảnh (cấp {lvl})")
    add_field(e, "Mảnh đạo lý", "\n".join(rows) or "Chưa có mảnh nào")
    v = OwnedView(game, user.id, refresh=lambda: ngodao_screen(game, user, guild_id))
    for key, (label, _) in NGODAO_METHODS.items():
        async def do(interaction, _k=key):
            lines = await game.cultivation.ngodao(user.id, _k)
            await show(interaction, await ngodao_screen(game, user, guild_id, lines))
        v.button(label, do, emoji="👁️" if key == "quan_sat" else "📖", row=0)
    ready = [f for f in frags if lv.get(f["dao_id"], 0) < 9 and f["count"] >= reg.daos[f["dao_id"]]["evolve"]["level_req_fragments"][lv.get(f["dao_id"], 0)]]

    async def combine(interaction, values):
        lines = await game.daos.combine(user.id, values[0])
        await show(interaction, await ngodao_screen(game, user, guild_id, lines))

    v.select("Kết hợp mảnh đạo lý…", [discord.SelectOption(label=reg.daos[f["dao_id"]]["name"], value=f["dao_id"],
                                                         description=f"{f['count']} mảnh") for f in ready[:25]], combine, row=1)
    return Screen(e, v)


# ====================================================================== ĐỘT PHÁ
def _checks_text(checks) -> str:
    return "\n".join(f"{'✅' if c.ok else '❌'} **{c.label}**: {c.current} / {c.need}" + (f"\n   ↳ {c.hint}" if not c.ok and c.hint else "")
                     for c in checks)


@screen("dotpha")
async def dotpha_screen(game, user, guild_id, result: dict | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    pv = await game.realms.preview(user.id)
    reg = game.reg
    rd = reg.realm(ctx.realm_idx)
    color = rd["color"]
    if result:
        ok = result.get("ok")
        title = "Đột phá thành công!" if ok else ("Chưa đủ điều kiện đột phá" if result.get("blocked") else "Đột phá thất bại")
        if result.get("roll") is not None:
            result.setdefault("lines", []).insert(0, f"🎲 Thiên ý {result['roll']} / cần ≤ {result['preview'].chance}")
        e = embed(game, title, "status.success" if ok else "status.failed",
                  color=COLOR_OK if ok else COLOR_ERR, desc=lines_block(result.get("lines", []), 2000))
        if result.get("reasons"):
            add_field(e, "Nguyên nhân & hướng cải thiện", lines_block(["• " + r for r in result["reasons"]], 1000))
        if result.get("missing"):
            add_field(e, "Điều kiện còn thiếu", _checks_text(result["missing"]))
    else:
        e = embed(game, f"Đột phá → {pv.target}", "ui.breakthrough", color=color, desc=f"Hiện tại: {realm_text(game, ctx)}\n"
                  f"Cơ chế cảnh giới: *{next(m['desc'] for m in reg.meta['mechanics'] if m['id'] == rd['mechanic'])}*")
    add_field(e, "Điều kiện" + (" (đại cảnh giới)" if pv.kind == "major" else ""), _checks_text(pv.checks) or "—")
    add_field(e, "Tỉ lệ thành công", f"**{pv.chance}%**", True)
    add_field(e, "Trạng thái", "Sẵn sàng" if pv.ready else "Chưa đủ điều kiện", True)
    if pv.kind == "major":
        nxt = reg.realm(ctx.realm_idx + 1)
        add_field(e, f"Mở khóa tại {nxt['name']}", f"{nxt['ability']} · tầng thế giới {nxt['unlocks']['layer'] + 1} · "
                                                    f"{nxt['unlocks']['max_techniques']} công pháp · {nxt['unlocks']['skill_slots']} ô thần thông")
    v = OwnedView(game, user.id, refresh=lambda: dotpha_screen(game, user, guild_id))

    async def attempt(interaction):
        res = await game.realms.attempt(user.id)
        await show(interaction, await dotpha_screen(game, user, guild_id, res))

    v.button("Đột phá", attempt, emoji=game.emoji.partial("ui.breakthrough"), style=discord.ButtonStyle.success, disabled=pv.kind == "peak", row=0)
    reqs = [q["type"] for q in rd["requirements"]]
    for kind, label, need in (("guard", "Hộ Cảnh Linh", "combat_guardian"), ("trib", "Thiên Kiếp", "tribulation")):
        if need in reqs and f"{kind}:{ctx.realm_idx}" not in ctx.realm["trials_done"]:
            async def trial(interaction, _k=kind, _l=label):
                res, ok = await game.combat.realm_trial(user.id, _k)
                compact = settings_of(ctx).get("compact", False)
                await show(interaction, battle_screen(game, user.id, f"Thử thách: {_l}", ok, res.rounds,
                                                      ["Thử thách hoàn thành, điều kiện đột phá được ghi nhận." if ok else
                                                       "Thất bại: căn cơ −1. Hãy tu luyện thêm rồi thử lại."], res.summary_hp(), compact))
            v.button(label, trial, emoji="⚔️" if kind == "guard" else "🌩️", row=0)

    async def phahan(interaction):
        await show(interaction, await phahan_screen(game, user, guild_id))

    v.button("Phá hạn", phahan, emoji=game.emoji.partial("ui.limit_break"), style=discord.ButtonStyle.secondary, row=1)
    scr = Screen(e, v)
    if result and result.get("new_realm") is not None:
        attach_banner(game, scr, reg.realm(result["new_realm"])["banner"], settings_of(ctx))
    else:
        attach_card(scr, await asyncio.to_thread(breakthrough_card, game, ctx, pv, result), settings_of(ctx))
    return scr


# ====================================================================== PHÁ HẠN
@screen("phahan")
async def phahan_screen(game, user, guild_id, result: dict | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    checks, cost = game.realms.limit_preview(ctx)
    reg = game.reg
    e = embed(game, "Phá Hạn", "ui.limit_break", desc="Tiếp tục hoàn thiện cảnh giới vượt Đạo Mãn (**không bắt buộc**). "
              "Mỗi lần phá hạn: căn cơ đặc biệt và ngẫu nhiên biến dị đạo chủng / công pháp ẩn / đạo văn độc nhất / danh hiệu / nhánh tiến hóa mới; "
              "đột phá đại cảnh giới +5% tỉ lệ.")
    if result:
        if result["ok"]:
            add_field(e, "Phá hạn thành công", lines_block(result["unlocks"], 1000))
        else:
            add_field(e, "Chưa thể phá hạn", _checks_text(result["missing"]))
    have = await game.inventory.count(game.db, user.id, cost["item"])
    add_field(e, "Điều kiện", _checks_text(checks) + f"\n{'✅' if have >= cost['qty'] else '❌'} **{reg.items[cost['item']]['name']}**: {have} / {cost['qty']}")
    add_field(e, "Số lần đã phá hạn", str(ctx.realm["limit_breaks"]), True)
    v = OwnedView(game, user.id, refresh=lambda: phahan_screen(game, user, guild_id))

    async def go(interaction):
        await show(interaction, await phahan_screen(game, user, guild_id, await game.realms.limit_break(user.id)))

    v.button("Phá hạn", go, emoji=game.emoji.partial("ui.limit_break"), style=discord.ButtonStyle.danger)
    return Screen(e, v)


# ====================================================================== LINH CĂN & THỂ CHẤT
@screen("linhcan")
async def linhcan_screen(game, user, guild_id, note: str | None = None, page: int = 0) -> Screen:
    info = await game.talents.info(user.id)
    reg = game.reg
    root, body, mut = info["root"], info["body"], info["mutation"]
    e1 = embed(game, "Linh Căn", "ui.spirit_root", desc=note or "")
    add_field(e1, "Linh căn", f"**{root['name']}** · phẩm {root['tier']} · hệ số ×{root['mult']}\n"
                              f"Thuộc tính: {', '.join(reg.elements[x]['emoji'] + ' ' + reg.elements[x]['name'] for x in root['elements'])}")
    add_field(e1, "Tinh thuần", f"{info['purity']}% {bar(info['purity'], 100)}")
    apt = next((r for r in game.odds.root_table(info["ctx"].player["origin"]) if r["id"] == root["id"]), None)
    if apt:
        add_field(e1, "Tư chất", f"**{apt['grade']['name']}** · {apt['rarity']} (tỉ lệ khai mở {pct(apt['chance'])}) — xem `?tuchat`")
    if info["root_evo"]:
        ev = info["root_evo"]
        add_field(e1, f"Tiến hóa → {ev['to']['name']}", f"{'✅' if ev['purity'][0] >= ev['purity'][1] else '❌'} Tinh thuần {ev['purity'][0]}/{ev['purity'][1]}\n"
                                                         f"{'✅' if ev['dao'][0] >= ev['dao'][1] else '❌'} Đại đạo cùng hệ cấp {ev['dao'][0]}/{ev['dao'][1]}")
    else:
        add_field(e1, "Tiến hóa", "Linh căn đã ở đỉnh nhánh tiến hóa.")
    add_field(e1, "Biến dị", f"**{mut['name']}** (+{mut['pct']}% {mut['stat']}, −{mut['drawback_pct']}% {mut['drawback']})" if mut else "Chưa biến dị — phá hạn có thể thức tỉnh.")
    add_field(e1, "Quy tắc thay đổi", "Tẩy Linh Đan chỉ dùng được mỗi 30 ngày/tài khoản để tránh khai thác.")

    e2 = embed(game, "Thể Chất", "ui.body")
    add_field(e2, "Thể chất", f"**{body['name']}** · phẩm {body['tier']} · +{body['stat_pct']}% {body['stat']}")
    if info["body_evo"]:
        ev = info["body_evo"]
        it = reg.items[ev["item"][2]]
        add_field(e2, f"Tiến hóa → {ev['to']['name']}", f"{'✅' if ev['realm'][0] >= ev['realm'][1] else '❌'} Cảnh giới {reg.realm(ev['realm'][1])['name']}\n"
                  f"{'✅' if ev['the_chat'][0] >= ev['the_chat'][1] else '❌'} Thể chất {ev['the_chat'][0]}/{ev['the_chat'][1]}\n"
                  f"{'✅' if ev['item'][0] >= ev['item'][1] else '❌'} {it['name']} {ev['item'][0]}/{ev['item'][1]}")
    add_field(e2, "Cây tiến hóa", " → ".join(b["name"] for b in sorted(info["tree"], key=lambda b: b["tier"])))
    hist = info["history"][-6:]
    add_field(e2, "Lịch sử", "\n".join(f"<t:{h['ts']}:d> {h['event']}" for h in hist) or "—")

    def extra(v: Paginator):
        async def evo_root(interaction):
            msg = await game.talents.evolve_root(user.id)
            await show(interaction, await linhcan_screen(game, user, guild_id, f"Linh căn tiến hóa thành **{msg}**!", 0))

        async def evo_body(interaction):
            msg = await game.talents.evolve_body(user.id)
            await show(interaction, await linhcan_screen(game, user, guild_id, f"Thể chất tiến hóa thành **{msg}**!", 1))

        v.button("Tiến hóa linh căn", evo_root, emoji="🌱", disabled=not (info["root_evo"] and info["root_evo"]["ok"]), row=2)
        v.button("Tiến hóa thể chất", evo_body, emoji="💪", disabled=not (info["body_evo"] and info["body_evo"]["ok"]), row=2)

    v = Paginator(game, user.id, [e1, e2], start=page, extra=extra)
    return Screen(v.current, v)


@screen("thechat")
async def thechat_screen(game, user, guild_id) -> Screen:
    return await linhcan_screen(game, user, guild_id, page=1)


# ====================================================================== ĐẠO CHỦNG
@screen("daochung")
async def daochung_screen(game, user, guild_id, note: list[str] | str | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    seed = ctx.seed
    si = game.daos.seed_info(seed)
    e = embed(game, f"Bản Mệnh Đạo Chủng · {seed['name']}", "ui.dao_seed",
              desc=f"Giai đoạn: **{si['stage']['name']}** · kỹ năng **{si['stage']['skill']}**\n"
                   f"Sinh trưởng {seed['growth']}" + (f" / {si['next']['growth_req']} → {si['next']['name']}" if si["next"] else " (Đạo Nguyên)") +
                   f"\nĐộ ổn định {seed['stability']}/100 {bar(seed['stability'], 100)}")
    if note:
        add_field(e, "Biến hóa", lines_block(note if isinstance(note, list) else [note], 1000))
    names = {b["id"]: b["name"] for b in reg.dao_seed["branches"]}
    add_field(e, "Nhánh phát triển (theo lịch sử hành động)", "\n".join(f"• {names[k]}: {v_}" for k, v_ in si["branches"]))
    add_field(e, "Cây tiến hóa", " → ".join(("**" + s["name"] + "**") if s["idx"] == seed["stage"] else s["name"] for s in reg.dao_seed["stages"]))
    if seed["fusion"]:
        add_field(e, "Dung hợp", seed["fusion"])
    hist = json.loads(seed["history"])[-5:]
    add_field(e, "Lịch sử", "\n".join(f"<t:{h['ts']}:d> {h['event']}" for h in hist) or "—")
    v = OwnedView(game, user.id, refresh=lambda: daochung_screen(game, user, guild_id))

    async def evolve(interaction):
        await show(interaction, await daochung_screen(game, user, guild_id, await game.daos.evolve_seed(user.id)))

    v.button("Tiến hóa", evolve, emoji="🌳", style=discord.ButtonStyle.success, row=0)
    if not seed["fusion"]:
        rules = reg.dao_seed["fusion_rules"]

        async def fuse(interaction, values):
            r = rules[int(values[0])]
            res = await game.daos.fuse_seed(user.id, r["a"], r["b"])
            await show(interaction, await daochung_screen(game, user, guild_id, f"Dung hợp thành **{res}**"))

        v.select("Dung hợp nhánh…", [discord.SelectOption(label=r["result"][:100], value=str(i), description=f"{names[r['a']]} + {names[r['b']]}"[:100])
                                     for i, r in enumerate(rules)], fuse, row=1)
    return Screen(e, v)


# ====================================================================== ĐẠI ĐẠO
@screen("daodao")
async def daodao_screen(game, user, guild_id, group: str | None = None, note: str | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    own = {d["dao_id"]: d for d in ctx.daos}
    groups = []
    for d in reg.dao_list:
        if d["group"] not in [g[0] for g in groups]:
            groups.append((d["group"], d["group_name"]))
    group = group or groups[0][0]
    names = reg.meta["dao_levels"]
    md = ctx.main_dao
    e = embed(game, "108 Đại Đạo", "ui.dao", desc=(note + "\n" if note else "") +
              f"Chủ tu: **{reg.daos[md['dao_id']]['name'] if md else 'chưa có'}** · đã lĩnh ngộ {len(own)}/108")
    lines = []
    for d in [d for d in reg.dao_list if d["group"] == group]:
        o = own.get(d["id"])
        lvl = o["level"] if o else 0
        lines.append(f"{game.emoji.get(d['emoji'])} **{d['name']}** — {names[lvl] if lvl else 'chưa lĩnh ngộ'}"
                     f"{' ⭐' if o and o['is_main'] else ''}\n   sinh {reg.elements.get(d['element'], {}).get('name', d['element'])} · "
                     f"bị động +{d['passive']['pct_per_level']}%/cấp {d['passive']['stat']} · chủ động {d['active']['skill_name']}")
    add_field(e, dict(groups)[group], lines_block(lines, 1020))
    if md:
        d = reg.daos[md["dao_id"]]
        rels = []
        for o in ctx.daos:
            if o["dao_id"] != md["dao_id"]:
                rels.append(f"{reg.daos[o['dao_id']]['name']}: {game.daos.relation(md['dao_id'], o['dao_id'])}")
        add_field(e, f"Chủ tu · {d['name']}", f"Đạo văn: {d['inscription']} · Đạo ý: {d['intent']} · Đạo vực: {d['domain']}\n"
                  f"Tương sinh/khắc: " + (", ".join(rels[:6]) or "—"))
    v = OwnedView(game, user.id, refresh=lambda: daodao_screen(game, user, guild_id, group))

    async def pick_group(interaction, values):
        await show(interaction, await daodao_screen(game, user, guild_id, values[0]))

    v.select("Nhóm đại đạo…", [discord.SelectOption(label=n, value=g, default=g == group) for g, n in groups], pick_group, row=0)

    async def set_main(interaction, values):
        name = await game.daos.set_main(user.id, values[0])
        await show(interaction, await daodao_screen(game, user, guild_id, group, f"Chủ tu **{name}**."))

    v.select("Đặt đại đạo chủ tu…", [discord.SelectOption(label=reg.daos[o["dao_id"]]["name"], value=o["dao_id"],
                                                        description=f"cấp {o['level']}") for o in ctx.daos[:25] if o["level"] >= 1], set_main, row=1)

    async def ngodao(interaction):
        await show(interaction, await ngodao_screen(game, user, guild_id))
    v.button("Ngộ đạo", ngodao, emoji=game.emoji.partial("ui.enlighten"), row=2)
    return Screen(e, v)


# ====================================================================== NỘI CẢNH
@screen("noicanh")
async def noicanh_screen(game, user, guild_id, note: list[str] | str | None = None) -> Screen:
    view = await game.inner.view(user.id)
    ctx = view["ctx"]
    reg = game.reg
    iw = reg.inner_world
    st = view["stage"]
    e = embed(game, f"Nội Cảnh · {st['name']}", "ui.inner_world",
              desc=f"Diện tích **{view['area']}** mẫu · cân bằng sinh thái **{view['balance']:+d}** · tu luyện +{st['cultivation_pct']}%\n"
                   f"Sản lượng chờ thu: {view['pending_hours']:.1f} giờ" + ("\n🏙️ Văn minh giả lập: cấp " + str(view["civilization"]) if st["civilization"] else ""))
    if note:
        add_field(e, "Biến hóa", lines_block(note if isinstance(note, list) else [note], 1000))
    tnames = {t["id"]: t["name"] for t in iw["terrains"]}
    add_field(e, "Địa hình", ", ".join(f"{tnames[k]} {v_}" for k, v_ in view["terrains"].items()) or "Hỗn độn sơ khai", True)
    add_field(e, "Quy luật", ", ".join(next(l["name"] for l in iw["laws"] if l["id"] == x) for x in view["laws"]) or "—", True)
    add_field(e, "Kiến trúc", "\n".join(f"• {reg.inner_buildings[b]['name']} Lv.{lv}" for b, lv in view["buildings"].items()) or "Chưa xây dựng")
    if view["next"]:
        nx = view["next"]
        add_field(e, f"Diễn hóa → {nx['name']}", f"Cảnh giới {reg.realm(nx['realm_req'])['name']} · diện tích ≥ {nx['area_req']} · "
                  + ", ".join(f"{bignum.fmt(bignum.to_int(a))} {reg.currencies[c]['name']}" for c, a in nx["cost"].items()))
    v = OwnedView(game, user.id, refresh=lambda: noicanh_screen(game, user, guild_id))

    async def harvest(interaction):
        await show(interaction, await noicanh_screen(game, user, guild_id, await game.inner.harvest(user.id)))

    async def stabilize(interaction):
        await show(interaction, await noicanh_screen(game, user, guild_id, await game.inner.stabilize(user.id)))

    async def advance(interaction):
        await show(interaction, await noicanh_screen(game, user, guild_id, await game.inner.advance_stage(user.id)))

    v.button("Thu hoạch", harvest, emoji="🌾", style=discord.ButtonStyle.success, row=2)
    v.button("Điều hòa sinh thái", stabilize, emoji="⚖️", row=2)
    v.button("Diễn hóa", advance, emoji="🌌", row=2, disabled=view["next"] is None)

    async def expand(interaction, values):
        terrain = values[0]

        async def submit(it, vals):
            n = parse_int(vals["n"], "Số mẫu", 1, 50)
            msg = await game.inner.expand(user.id, terrain, n)
            await show(it, await noicanh_screen(game, user, guild_id, msg))

        await interaction.response.send_modal(FormModal(game, f"Mở rộng {tnames[terrain]}", [("n", "Số mẫu (1–50)", "1", "1", True, False)], submit))

    v.select("Mở rộng địa hình…", [discord.SelectOption(label=t["name"], value=t["id"], description=f"Tăng {t['boost']}") for t in iw["terrains"]],
             expand, row=0)

    async def build(interaction, values):
        await show(interaction, await noicanh_screen(game, user, guild_id, await game.inner.build(user.id, values[0])))

    opts = [discord.SelectOption(label=f"{b['name']} (Lv.{view['buildings'].get(b['id'], 0)})", value=b["id"],
                                 description=f"{b['effect']} +{b['per_level']}/cấp"[:100]) for b in iw["buildings"]]
    v.select("Xây dựng / nâng cấp kiến trúc…", opts, build, row=1)
    laws = [l for l in iw["laws"] if l["id"] not in view["laws"] and l["stage"] <= st["idx"]]
    if laws:
        async def law(interaction, values):
            await show(interaction, await noicanh_screen(game, user, guild_id, await game.inner.set_law(user.id, values[0])))
        v.select("Thiết lập quy luật…", [discord.SelectOption(label=l["name"], value=l["id"], description=f"{l['effect']} {l['value']}") for l in laws],
                 law, row=3)
    return attach_banner(game, Screen(e, v), st["banner"], settings_of(ctx))
