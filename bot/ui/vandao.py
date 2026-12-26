"""Giao diện V1.1.0 Vạn Vật Khai Đạo: linh vật, Thiên Đạo, sáng đạo, đạo thống, dòng thời gian, nhân quả, Đạo Tàng, biên niên sử."""
from __future__ import annotations

import discord

from ..core import bignum
from ..core.clock import day_key
from ..core.errors import GameError
from ..services.doctrine import ROLES
from ..services.timeline import MAX_RUNS_PER_DAY, STAT_NAMES
from .common import (COLOR_ERR, FormModal, OwnedView, Paginator, Screen, add_field, attach_banner, embed, lines_block, parse_int, reply_error, show)
from .registry import screen

G, S, D = discord.ButtonStyle.success, discord.ButtonStyle.secondary, discord.ButtonStyle.danger
STAT_LABEL = {"atk": "Công", "def": "Thủ", "hp": "Khí huyết", "spd": "Tốc", "res": "Kháng", "dao_luc": "Đạo lực", "cultivation_pct": "Tu luyện",
              "drop_pct": "Rơi đồ", "contribution_pct": "Cống hiến", "fatigue_recovery_pct": "Hồi mệt mỏi", "breakthrough_pct": "Đột phá",
              "npc_favor_pct": "Hảo cảm NPC", "craft_pct": "Chế tác", "crit": "Bạo kích"}
CHRONICLE_KINDS = {"di_tuong": "Dị tượng", "khai_dao": "Khai đạo", "canh_gioi": "Cảnh giới tự sáng", "dao_thong": "Đạo thống", "dao_tranh": "Đạo tranh",
                   "ky_nguyen": "Kỷ nguyên", "thoi_khong": "Thời không"}


def pct(bonus: dict) -> str:
    return ", ".join(f"{STAT_LABEL.get(k, k)} {v:+.1f}%".replace(".0%", "%") for k, v in bonus.items()) or "—"


def note_field(e, note) -> None:
    if note:
        add_field(e, "Kết quả", lines_block(note if isinstance(note, list) else [note], 1000))


def opt(game, label, value, desc=None, icon=None, default=False) -> discord.SelectOption:
    return discord.SelectOption(label=str(label)[:100], value=str(value)[:100], description=str(desc)[:100] if desc else None,
                                emoji=game.emoji.partial(icon) if icon else None, default=default)


def bar(value: int, total: int, width: int = 10) -> str:
    n = min(width, value * width // total) if total else width
    return "▰" * n + "▱" * (width - n)


# ====================================================================== LINH VẬT
@screen("linhvat")
async def linhvat_screen(game, user, guild_id, sid: int | None = None, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    sv, cfg = game.spirits, game.reg.spirits
    sps = await sv.list(game.db, user.id)
    sp = next((x for x in sps if x["id"] == sid), sps[0] if sps else None)
    e = embed(game, "Vạn Vật Hữu Linh", "spirit.linh_mach_3")

    async def reopen(interaction, i=None, n=None):
        await show(interaction, await linhvat_screen(game, user, guild_id, i, n))

    v = OwnedView(game, user.id, refresh=lambda: linhvat_screen(game, user, guild_id, sp["id"] if sp else None))
    if sps:
        async def pick(interaction, values):
            await reopen(interaction, int(values[0]))
        v.select("Chọn linh vật…", [opt(game, x["name"], x["id"], f"{game.reg.spirit_kinds[x['kind']]['name']} · {cfg['stages'][x['stage']]['name']}",
                                        sv.icon(x), x["id"] == sp["id"]) for x in sps], pick, row=0)
    if sp:
        k, nxt = game.reg.spirit_kinds[sp["kind"]], sv.next_stage(sp)
        per = cfg["personalities"][sp["personality"]]
        add_field(e, f"{game.emoji.get(sv.icon(sp))} {sp['name']}" + (" · đồng hành" if sp["active"] else ""),
                  f"{k['name']} · **{cfg['stages'][sp['stage']]['name']}** ({sp['stage']}/6)\n"
                  f"Tính cách: {per['name']} · tâm trạng {sp['mood']}/100 · thân thiết {sp['bond']}/100\n"
                  f"Đồng hành: {pct({k['stat']: k['per_stage'] * sp['stage']})}")
        if nxt:
            have = await game.inventory.count(game.db, user.id, cfg["essence_item"])
            add_field(e, f"Thức tỉnh → {nxt['name']}",
                      f"Linh tính {bar(sp['exp'], nxt['exp'])} {sp['exp']}/{nxt['exp']}\n{game.reg.items[cfg['essence_item']]['name']} {have}/{nxt['essence']} · "
                      f"{game.reg.realm(nxt['realm'])['name']} · tỉ lệ **{sv.evolve_chance(ctx, sp)}%**")
        goal = next((g for g in cfg["goals"] if g["id"] == sp["goal"]), None)
        if goal and sp["stage"] >= 1:
            add_field(e, "Tâm nguyện", f"{goal['name']} {sp['goal_progress']}/{goal['count']} · đã toại nguyện {sp['goals_done']}")
        add_field(e, "Ký ức", lines_block([f"<t:{m['ts']}:d> {m['text']}" for m in reversed(sp["memory"][-5:])], 1000))

        async def talk(interaction):
            await reopen(interaction, sp["id"], await sv.talk(user.id, sp["id"]))

        async def evolve(interaction):
            await reopen(interaction, sp["id"], (await sv.evolve(user.id, sp["id"]))["lines"])

        async def act(interaction):
            await reopen(interaction, sp["id"], await sv.toggle_active(user.id, sp["id"]))

        async def rename(interaction):
            async def done(it, vals):
                await reopen(it, sp["id"], await sv.rename(user.id, sp["id"], vals["name"]))
            await interaction.response.send_modal(FormModal(game, "Đổi tên linh vật", [("name", "Tên mới", "2–24 ký tự", None, True, False)], done))

        async def release(interaction):
            async def done(it, vals):
                if vals["ok"].strip().lower() not in ("thả", "tha"):
                    raise GameError("Chưa xác nhận.")
                await reopen(it, None, await sv.release(user.id, sp["id"]))
            await interaction.response.send_modal(FormModal(game, "Thả linh vật (không hoàn lại)", [("ok", "Gõ THẢ để xác nhận", "THẢ", None, True, False)], done))

        async def feed(interaction, values):
            await reopen(interaction, sp["id"], await sv.feed(user.id, sp["id"], values[0], 1))

        async def feed_all(interaction):
            c = next((c for c in cores if game.reg.items[c["item_id"]]["spirit_kind"] == sp["kind"]), None)
            if not c:
                raise GameError("Không có linh tủy hợp loại.")
            await reopen(interaction, sp["id"], await sv.feed(user.id, sp["id"], c["item_id"], c["qty"]))
        cores = [r for r in await game.inventory.list(game.db, user.id) if "spirit_exp" in game.reg.items.get(r["item_id"], {})]
        cores.sort(key=lambda r: (game.reg.items[r["item_id"]]["spirit_kind"] != sp["kind"], -game.reg.items[r["item_id"]]["grade"]))
        v.select("Nuôi 1 linh tủy…", [opt(game, f"{game.reg.items[r['item_id']]['name']} ×{r['qty']}", r["item_id"], f"+{game.reg.items[r['item_id']]['spirit_exp']}",
                                          f"item.{r['item_id']}") for r in cores], feed, row=1)
        v.button("Trò chuyện", talk, emoji="💬", row=3, disabled=sp["last_talk_day"] == day_key())
        v.button("Thức tỉnh", evolve, emoji="✨", style=G, row=3, disabled=not nxt)
        v.button("Nghỉ" if sp["active"] else "Đồng hành", act, emoji="🤝", row=3)
        v.button("Nuôi hết hợp loại", feed_all, emoji="💎", row=3, disabled=not cores)
        v.button("Đổi tên", rename, emoji="✏️", style=S, row=3)
        v.button("Thả", release, emoji="✖️", style=D, row=4)
    else:
        e.description = "Chưa có linh vật."
    note_field(e, note)

    async def pick_kind(interaction, values):
        await show(interaction, await adopt_screen(game, user, guild_id, values[0]))
    v.select(f"Nhận linh vật mới ({len(sps)}/{cfg['max_owned']})…", [opt(game, x["name"], x["id"], f"{STAT_LABEL[x['stat']]} +{x['per_stage']}%/giai đoạn", f"spirit.{x['id']}_1")
                                                                for x in cfg["kinds"]], pick_kind, row=2)
    return Screen(e, v)


async def adopt_screen(game, user, guild_id, kind: str) -> Screen:
    ctx = await game.players.load(user.id)
    k = game.reg.spirit_kinds[kind]
    c = await game.spirits.candidates(game.db, ctx, kind)
    b = k["bind"]
    need = {"item": f"Tiêu hao {b.get('qty')} vật phẩm cùng loại", "currency": f"Tiêu hao {bignum.fmt(b.get('amount', '0'))} linh thạch", "technique": "Công pháp đã học",
            "region": "Khu vực đang đứng" + (f" ({', '.join(b['terrains'])})" if b.get("terrains") else ""), "secret": "Bí cảnh khu vực đang đứng",
            "sect": "Tông môn đang ở", "inner": "Nội cảnh đã khai mở"}[b["type"]]
    e = embed(game, f"Nhận linh vật · {k['name']}", f"spirit.{kind}_1", desc=need)
    v = OwnedView(game, user.id)

    async def pick(interaction, values):
        await show(interaction, await linhvat_screen(game, user, guild_id, None, await game.spirits.adopt(user.id, kind, values[0])))

    async def back(interaction):
        await show(interaction, await linhvat_screen(game, user, guild_id))
    if not c:
        add_field(e, "Có thể nhận", "Chưa có đối tượng phù hợp")
    v.select("Chọn đối tượng…", [opt(game, lb, ref) for ref, lb in c], pick, row=0)
    v.button("Linh vật", back, emoji="◀️", style=S, row=3)
    return Screen(e, v)


# ====================================================================== THIÊN ĐẠO
@screen("thiendao")
async def thiendao_screen(game, user, guild_id, note=None) -> Screen:
    await game.players.require(user.id)
    h, cfg = game.heaven, game.reg.heaven
    st = h.state
    left = st["epoch_start"] + cfg["epoch_days"] * 86400
    e = embed(game, "Thiên Đạo", "heaven.main", desc=f"Kỷ nguyên **{st['epoch']}** · kết thúc <t:{left}:R>")
    add_field(e, "Ý chí", f"{game.emoji.get('heaven.will_' + st['will'])} **{h.will()['name']}** · {pct(h.will()['bonus'])}")
    add_field(e, "Thiên luật", "\n".join(
        f"{game.emoji.get('heaven.law_' + k)} {d['name']} **{(st['laws'][k] - 100) / (2 if k == 'dot_pha' else 1):+g}{' điểm %' if k == 'dot_pha' else '%'}**"
        for k, d in cfg["laws"].items()))
    d = await h.destiny(game.db, user.id)
    if d:
        state = {"claimed": "đã nhận thưởng", "done": "hoàn thành", "active": f"{d['progress']}/{d['target']}"}[d["status"]]
        add_field(e, "Thiên mệnh hôm nay", f"**{d['def']['name']}** · {state}")
    ranks = await h.ranking()
    add_field(e, "Công đức kỷ nguyên", lines_block([f"{i}. {r['name']} — {r['points']}" for i, r in enumerate(ranks, 1)], 1000))
    f = await h.firsts()
    add_field(e, "Khai sáng", f"Đại đạo {f.get('dao', 0)}/108 · cảnh giới {f.get('realm', 0)}/35")
    note_field(e, note)
    v = OwnedView(game, user.id, refresh=lambda: thiendao_screen(game, user, guild_id))

    async def take(interaction):
        await show(interaction, await thiendao_screen(game, user, guild_id, await h.take_destiny(user.id)))

    async def claim(interaction):
        await show(interaction, await thiendao_screen(game, user, guild_id, await h.claim_destiny(user.id)))

    async def hist(interaction):
        await show(interaction, await bienniensu_screen(game, user, guild_id))
    v.button("Nhận thiên mệnh", take, emoji="📜", style=G, row=0, disabled=d is not None)
    v.button("Lĩnh thưởng", claim, emoji="🎁", row=0, disabled=not d or d["status"] != "done")
    v.button("Biên niên sử", hist, emoji="📚", style=S, row=0)
    return Screen(e, v)


@screen("bienniensu")
async def bienniensu_screen(game, user, guild_id, kind: str | None = None) -> Screen:
    rows = await game.heaven.history(kind)
    pages = []
    for i in range(0, max(1, len(rows)), 12):
        e = embed(game, "Đạo Giới Biên Niên Sử" + (f" · {CHRONICLE_KINDS[kind]}" if kind else ""), "btn.books",
                  desc=lines_block([f"<t:{r['ts']}:d> {game.emoji.get('omen.%02d' % r['data']['gif']) + ' ' if r['kind'] == 'di_tuong' else ''}{r['text']}"
                                    for r in rows[i:i + 12]]))
        pages.append(e)

    def extra(v):
        async def pick(interaction, values):
            await show(interaction, await bienniensu_screen(game, user, guild_id, None if values[0] == "all" else values[0]))
        v.select("Loại sự kiện…", [opt(game, "Tất cả", "all", default=not kind)] + [opt(game, n, k, default=k == kind) for k, n in CHRONICLE_KINDS.items()], pick, row=0)
    scr = Screen(pages[0], None)
    scr.view = Paginator(game, user.id, pages, extra=extra)
    omen = next((r for r in rows if r["kind"] == "di_tuong"), None)
    if omen:
        attach_banner(game, scr, game.emoji.icons.get("omen.%02d" % omen["data"]["gif"], {}).get("file"))
    return scr


# ====================================================================== SÁNG ĐẠO
def realm_line(game, r: dict) -> str:
    c = game.creation
    return (f"{game.emoji.get(c.pick('symbols', r['symbol'])['emoji'])} **{r['name']}** · {r['creator_name']} · {game.reg.daos[r['dao_id']]['name']}\n"
            f"　{c.pick('directions', r['direction'])['name']} / {c.pick('rules', r['rule'])['name']} · viên mãn: {pct(r['power'])}\n"
            f"　Điều kiện: {c.pick('conditions', r['condition'])['name']}")


@screen("sangdao")
async def sangdao_screen(game, user, guild_id, note=None) -> Screen:
    await game.players.require(user.id)
    c = game.creation
    cur, mine, allr = await c.active(game.db, user.id), await c.practices(game.db, user.id), await c.recognized()
    e = embed(game, "Sáng Đạo", "heaven.symbol_00")
    if cur:
        add_field(e, f"Đang vận chuyển · cấp {cur['level']}/9", f"{realm_line(game, cur)}\nHiện tại: {pct(c.bonus_of(cur))} · tiến độ {cur['exp']}/{c.exp_need(cur['level'])}")
    add_field(e, "Cảnh giới được Thiên Đạo công nhận", lines_block([realm_line(game, r) + f" · {r['followers']} người tu" for r in allr[:6]], 1000))
    note_field(e, note)
    v = OwnedView(game, user.id, refresh=lambda: sangdao_screen(game, user, guild_id))

    async def again(interaction, n):
        await show(interaction, await sangdao_screen(game, user, guild_id, n))

    async def inherit(interaction, values):
        await again(interaction, await c.inherit(user.id, int(values[0])))

    async def active(interaction, values):
        await again(interaction, await c.set_active(user.id, int(values[0])))

    async def practice(interaction):
        await again(interaction, await c.practice(user.id))

    async def make(interaction):
        await show(interaction, await sangtaocanhgioi_screen(game, user, guild_id))

    async def toggle(interaction):
        own = next((r for r in mine if r["creator_id"] == user.id), None)
        if not own:
            raise GameError("Chưa có cảnh giới tự khai sáng.")
        await again(interaction, await c.toggle_open(user.id, cur["id"] if cur and cur["creator_id"] == user.id else own["id"]))
    known = {r["id"] for r in mine}
    v.select("Nhận truyền thừa…", [opt(game, r["name"], r["id"], pct(r["power"]), f"heaven.symbol_{r['symbol'][1:]}") for r in allr
                                    if r["id"] not in known and r["is_open"]], inherit, row=0)
    v.select("Đổi cảnh giới vận chuyển…", [opt(game, r["name"], r["id"], f"Cấp {r['level']}", default=bool(r["active"])) for r in mine], active, row=1)
    v.button("Tu luyện", practice, emoji="✨", style=G, row=2, disabled=not cur)
    v.button("Tự sáng tạo cảnh giới", make, emoji="➕", row=2)
    v.button("Đóng/mở truyền thừa", toggle, emoji="🔒", style=S, row=2, disabled=not any(r["creator_id"] == user.id for r in mine))
    return Screen(e, v)


@screen("sangtaocanhgioi")
async def sangtaocanhgioi_screen(game, user, guild_id, note=None, state: dict | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    c, cfg = game.creation, game.reg.creation
    r = await c.current_research(game.db, user.id)
    e = embed(game, "Tự sáng tạo cảnh giới", "heaven.symbol_05")
    v = OwnedView(game, user.id, refresh=lambda: sangtaocanhgioi_screen(game, user, guild_id))

    async def again(interaction, n=None, stt=None):
        await show(interaction, await sangtaocanhgioi_screen(game, user, guild_id, n, stt))

    async def hub(interaction):
        await show(interaction, await sangdao_screen(game, user, guild_id))
    if r:
        add_field(e, "Đang nghiên cứu", f"{realm_line(game, r)}\n{bar(r['progress'], 100)} {r['progress']}%")
        add_field(e, "Mỗi lần nghiên cứu", f"{game.reg.items[cfg['research_item']]['name']} ×1 · {cfg['research_cam_ngo']} cảm ngộ · hồi {cfg['research_cooldown'] // 60} phút")

        async def research(interaction):
            await again(interaction, await c.research(user.id))

        async def trial(interaction):
            await again(interaction, (await c.trial(user.id))["lines"])

        async def abandon(interaction):
            async def done(it, vals):
                if vals["ok"].strip().lower() not in ("hủy", "huy"):
                    raise GameError("Chưa xác nhận.")
                await again(it, await c.abandon(user.id))
            await interaction.response.send_modal(FormModal(game, "Hủy nghiên cứu (không hoàn phí)", [("ok", "Gõ HỦY để xác nhận", "HỦY", None, True, False)], done))
        v.button("Nghiên cứu", research, emoji="📝", style=G, row=0, disabled=r["progress"] >= 100)
        v.button("Khảo nghiệm Thiên Đạo", trial, emoji="⚔️", row=0, disabled=r["progress"] < 100)
        v.button("Hủy", abandon, emoji="✖️", style=D, row=0)
    else:
        req = await c.requirements(game.db, ctx)
        add_field(e, "Điều kiện", "\n".join(f"{'✅' if ok else '❌'} {n}: {t}" for n, ok, t in req))
        st = state or {"dao": None, "direction": None, "rule": None, "condition": None}
        daos = sorted((d for d in ctx.daos if d["level"] >= 1), key=lambda d: -d["level"])
        chosen = [game.reg.daos[st["dao"]]["name"] if st["dao"] else "—"] + [c.pick(t, st[k])["name"] if st[k] else "—"
                                                                              for t, k in (("directions", "direction"), ("rules", "rule"), ("conditions", "condition"))]
        ready = all(st.values())
        add_field(e, "Lựa chọn", "Đại đạo: **{}** · Hướng: **{}** · Quy luật: **{}** · Điều kiện tu: **{}**".format(*chosen))
        if ready:
            add_field(e, "Sức mạnh khi viên mãn", pct(c.power(ctx.realm_idx, st["dao"], st["direction"], st["rule"], st["condition"])))

        def setter(key):
            async def cb(interaction, values):
                await again(interaction, None, st | {key: values[0]})
            return cb

        async def found(interaction):
            async def done(it, vals):
                sym = next((s for s in cfg["symbols"] if s["name"].lower() == vals["symbol"].lower()), None)
                if not sym:
                    raise GameError("Biểu tượng: " + ", ".join(s["name"] for s in cfg["symbols"]))
                x = await c.create(user.id, name=vals["name"], dao_id=st["dao"], direction=st["direction"], rule=st["rule"], condition=st["condition"], symbol=sym["id"])
                await again(it, f"Bắt đầu nghiên cứu **{x['name']}**")
            await interaction.response.send_modal(FormModal(game, "Đặt tên cảnh giới", [
                ("name", "Tên cảnh giới", "2–24 ký tự", None, True, False),
                ("symbol", "Biểu tượng", ", ".join(s["name"] for s in cfg["symbols"]), cfg["symbols"][0]["name"], True, False)], done))
        v.select("Nền tảng đại đạo…", [opt(game, game.reg.daos[d["dao_id"]]["name"], d["dao_id"], f"Cấp {d['level']}", None, d["dao_id"] == st["dao"]) for d in daos], setter("dao"), row=0)
        v.select("Hướng tiến hóa…", [opt(game, x["name"], x["id"], pct({k: w * 100 for k, w in x["weights"].items()}).replace("+", "").replace("%", "% trọng số"), None,
                                         x["id"] == st["direction"]) for x in cfg["directions"]], setter("direction"), row=1)
        v.select("Quy luật đặc trưng…", [opt(game, x["name"], x["id"], pct(x["bonus"]), None, x["id"] == st["rule"]) for x in cfg["rules"]], setter("rule"), row=2)
        v.select("Điều kiện tu luyện…", [opt(game, x["name"], x["id"], f"Ngân sách sức mạnh +{x['bonus'] * 100:.0f}%", None, x["id"] == st["condition"]) for x in cfg["conditions"]],
                 setter("condition"), row=3)
        v.button("Khai sáng", found, emoji="✨", style=G, row=4, disabled=not ready or not all(ok for _n, ok, _t in req))
    note_field(e, note)
    v.button("Sáng đạo", hub, emoji="◀️", style=S, row=4)
    return Screen(e, v)


# ====================================================================== ĐẠO THỐNG
def _uid(raw: str) -> int:
    return parse_int(raw.strip().strip("<@!>"), "ID người chơi")


@screen("daothong")
async def daothong_screen(game, user, guild_id, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    ds, cfg = game.doctrines, game.reg.doctrine
    m = await ds.mine(game.db, user.id)
    v = OwnedView(game, user.id, refresh=lambda: daothong_screen(game, user, guild_id))

    async def again(interaction, n):
        await show(interaction, await daothong_screen(game, user, guild_id, n))
    if not m:
        rows = await ds.list()
        e = embed(game, "Đạo Thống", "doctrine.main")
        add_field(e, "Trăm nhà", lines_block([f"{game.emoji.get('doctrine.level_%d' % ds.level(d))} **{d['name']}** · cấp {ds.level(d)} · {d['members']}/{ds.capacity(d)} người · "
                                              f"{game.reg.daos[d['dao_id']]['name']}{' · ngủ yên' if not d['members'] else ''}" for d in rows], 1000))
        cost = ", ".join(f"{bignum.fmt(a)} {game.reg.currencies[k]['name']}" for k, a in cfg["cost"].items())
        add_field(e, "Lập đạo thống", f"{game.reg.realm(cfg['min_realm'])['name']} · đại đạo cấp {cfg['min_dao_level']} · {cost}")

        async def join(interaction, values):
            await again(interaction, await ds.join(user.id, int(values[0])))

        async def found(interaction):
            async def done(it, vals):
                await again(it, await ds.found(user.id, vals["name"], vals["thesis"]))
            await interaction.response.send_modal(FormModal(game, "Lập đạo thống", [("name", "Tên đạo thống", "2–24 ký tự", None, True, False),
                                                                                  ("thesis", "Học thuyết", "10–300 ký tự", None, True, True)], done))
        v.select("Bái nhập / phục hưng…", [opt(game, d["name"], d["id"], d["thesis"], f"doctrine.level_{ds.level(d)}") for d in rows if d["recruiting"] or not d["members"]], join, row=0)
        v.button("Lập đạo thống", found, emoji="➕", style=G, row=1)
        note_field(e, note)
        return Screen(e, v)
    lv, mem, techs = ds.level(m), await ds.members(m["id"]), await ds.techniques(m["id"])
    e = embed(game, m["name"], f"doctrine.level_{lv}", desc=f"*{m['thesis']}*")
    nxt = cfg["level_base"] * lv * lv if lv < cfg["max_level"] else None
    grp = list(dict.fromkeys(d["group"] for d in game.reg.daos.values())).index(game.reg.daos[m["dao_id"]]["group"])
    add_field(e, f"Cấp {lv}", f"Uy vọng {m['prestige']}{f'/{nxt}' if nxt else ''} · {game.emoji.get('doctrine.group_%02d' % grp)} {game.reg.daos[m['dao_id']]['name']} · khai tổ {m['founder_name']}\n"
                              f"Môn đồ hưởng: {pct(await ds.bonus(game.db, user.id))}")
    add_field(e, "Của đạo hữu", f"{game.emoji.get('doctrine.role_' + m['role'])} {ROLES[m['role']]} · cống hiến {m['contribution']}")
    add_field(e, f"Thành viên {len(mem)}/{ds.capacity(m)}", lines_block([f"{ROLES[x['role']]} · {x['name']} — {x['contribution']}" for x in mem[:15]], 1000))
    name = lambda t: (game.techniques.get_def(t) or {"name": t})["name"]  # noqa: E731
    add_field(e, f"{game.emoji.get('doctrine.technique')} Công pháp {len(techs)}/{cfg['max_techniques']}", ", ".join(name(t) for t in techs) or "—")
    note_field(e, note)
    known = {t["technique_id"] for t in ctx.techniques}

    async def learn(interaction, values):
        await again(interaction, await ds.learn_technique(user.id, values[0]))

    async def submit(interaction, values):
        await again(interaction, await ds.submit_technique(user.id, values[0]))

    async def debate(interaction):
        await again(interaction, await ds.debate_npc(user.id))

    async def leave(interaction):
        async def done(it, vals):
            if vals["ok"].strip().lower() not in ("rời", "roi"):
                raise GameError("Chưa xác nhận.")
            await again(it, await ds.leave(user.id))
        await interaction.response.send_modal(FormModal(game, "Rời đạo thống", [("ok", "Gõ RỜI để xác nhận", "RỜI", None, True, False)], done))

    async def recruit(interaction):
        await again(interaction, await ds.toggle_recruit(user.id))

    async def heir(interaction, values):
        await again(interaction, await ds.set_heir(user.id, _uid(values[0])))
    v.select(f"Học công pháp ({cfg['learn_cost']} cống hiến)…", [opt(game, name(t), t) for t in techs if t not in known], learn, row=0)
    v.select("Truyền công pháp vào kho…", [opt(game, name(t["technique_id"]), t["technique_id"]) for t in ctx.techniques
                                           if t["stage"] >= 1 and t["technique_id"] not in techs], submit, row=1)
    if m["role"] == "to_su":
        v.select("Chọn người kế thừa…", [opt(game, x["name"], x["user_id"], ROLES[x["role"]], "doctrine.heir") for x in mem if x["user_id"] != user.id], heir, row=2)
    v.button("Luận đạo với NPC", debate, emoji=game.emoji.partial("doctrine.debate"), style=G, row=3)
    if m["role"] != "mon_do":
        v.button("Ngừng thu nhận" if m["recruiting"] else "Mở thu nhận", recruit, emoji=game.emoji.partial("doctrine.recruit"), style=S, row=3)
    v.button("Rời", leave, emoji="🚪", style=D, row=3)
    return Screen(e, v)


class DebateInvite(discord.ui.View):
    """Lời mời luận đạo: chỉ người được mời mới đồng ý được, không ai bị ép."""

    def __init__(self, game, a, b):
        super().__init__(timeout=300)
        self.game, self.a, self.b = game, a, b
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in (self.a.id, self.b.id):
            await interaction.response.send_message("Lời mời này không dành cho đạo hữu.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Đồng ý", emoji="🤝", style=discord.ButtonStyle.success)
    async def accept(self, interaction, _b):
        if interaction.user.id != self.b.id:
            await reply_error(interaction, self.game, GameError("Chỉ người được mời mới có thể đồng ý."))
            return
        self.stop()
        try:
            lines = await self.game.doctrines.debate_player(self.a.id, self.b.id)
        except GameError as e:
            await reply_error(interaction, self.game, e)
            return
        await interaction.response.edit_message(embed=embed(self.game, "Đạo tranh", "doctrine.debate", desc=lines_block(lines)), view=None)

    @discord.ui.button(label="Từ chối / Hủy", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction, _b):
        self.stop()
        await interaction.response.edit_message(embed=embed(self.game, "Lời mời luận đạo đã hủy", "status.failed", color=COLOR_ERR), view=None)

    async def on_timeout(self):
        if self.message:
            try:
                await self.message.edit(view=None, content="Lời mời luận đạo đã hết hạn.")
            except discord.HTTPException:
                pass


async def debate_invite(game, a, b) -> tuple[discord.Embed, DebateInvite]:
    await game.doctrines.check_debate(a.id, b.id)
    ma, mb = await game.doctrines.mine(game.db, a.id), await game.doctrines.mine(game.db, b.id)
    return embed(game, "Mời luận đạo", "doctrine.debate", desc=f"{b.mention}: **{ma['name']}** ({a.display_name}) mời **{mb['name']}** luận đạo."), DebateInvite(game, a, b)


# ====================================================================== DÒNG THỜI GIAN
@screen("thoikhong")
async def thoikhong_screen(game, user, guild_id, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    ts = game.timelines
    run = await ts.active(game.db, user.id)
    v = OwnedView(game, user.id, refresh=lambda: thoikhong_screen(game, user, guild_id))

    async def again(interaction, n):
        await show(interaction, await thoikhong_screen(game, user, guild_id, n))
    if run:
        tl, st = run["def"], run["state"]
        node = tl["nodes"][run["step"]]
        e = embed(game, f"{tl['name']} · {run['step'] + 1}/{len(tl['nodes'])}", tl["emoji"], desc=f"{game.emoji.get('timeline.%s_node' % tl['id'])} **{node['title']}** · {node['npc']}")
        q = tl["quest"]
        add_field(e, "Ổn định", f"{bar(st['stability'], 100)} {st['stability']}", True)
        add_field(e, "Tài nguyên bản địa", " · ".join(f"{game.emoji.get('timeline.%s_res_%d' % (tl['id'], i))} {n} {st['res'][i]}" for i, n in enumerate(tl["resources"])))
        add_field(e, "Nhiệm vụ", f"{tl['resources'][q['res']]} {st['res'][q['res']]}/{q['qty']}")
        if st["log"]:
            add_field(e, "Đã qua", lines_block(st["log"], 1000))
        for i, ch in enumerate(node["choices"]):
            async def pick(interaction, idx=i, step=run["step"]):
                await again(interaction, (await ts.choose(user.id, step, idx))["lines"])
            v.button(f"{ch['label']} · {ts.chance(ctx, tl, ch)}% ({STAT_NAMES[ch['stat']]})", pick, row=i)

        async def leave(interaction):
            await again(interaction, await ts.abandon(user.id))
        v.button("Rời đi (không thưởng)", leave, emoji="🚪", style=D, row=3)
    else:
        used, tickets = await ts.quota(game.db, user.id)
        ends = await ts.endings(user.id)
        e = embed(game, "Dòng Thời Gian Song Song", "timeline.mat_phap_gate",
                  desc=f"Lượt miễn phí: **{max(0, 1 - used)}** · lượt thêm: **{tickets}** · hôm nay {used}/{MAX_RUNS_PER_DAY}")
        for tl in game.reg.timelines.values():
            got = ends.get(tl["id"], set())
            add_field(e, f"{game.emoji.get(tl['emoji'])} {tl['name']} — {tl['theme']}", f"{game.reg.realm(tl['realm_req'])['name']}\nKết cục: " + " · ".join(
                f"{game.emoji.get('timeline.%s_end_%s' % (tl['id'], a))} {x['name'] if a in got else '???'}" for a, x in tl["endings"].items()))

        async def start(interaction, values):
            await again(interaction, await ts.start(user.id, values[0]))
        v.select("Bước vào…", [opt(game, tl["name"], tl["id"], tl["theme"], tl["emoji"]) for tl in game.reg.timelines.values() if ctx.realm_idx >= tl["realm_req"]], start, row=0)
        if not v.children or not any(isinstance(c, discord.ui.Select) for c in v.children):
            e.description += f"\nCần **{game.reg.realm(min(t['realm_req'] for t in game.reg.timelines.values()))['name']}** để bước vào."
    note_field(e, note)
    return Screen(e, v)


# ====================================================================== NHÂN QUẢ
def seal_line(game, s: dict) -> str:
    k, lv = game.reg.karma_kinds[s["kind"]], [i for i, x in enumerate(game.reg.karma["levels"]) if abs(s["weight"]) >= x["min"]][-1]
    return (f"{game.emoji.get('karma.%s_%d' % (s['kind'], lv))} **{k['name']}** · {s['name']} · {s['weight']:+d} ({game.karma.level_name(s['weight'])})"
            + (f" · hạn <t:{s['due']}:R>" if s["due"] else ""))


async def _seal_screen(game, user, guild_id, cut: bool, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    d = await game.karma.view(user.id)
    self_fn = catnhanqua_screen if cut else nhanqua_screen
    e = embed(game, "Cắt Nhân Quả" if cut else "Nhân Quả", "karma.cut" if cut else "karma.main",
              desc=f"Nhân quả bản thân **{d['karma']:+d}** · kiếp {d['life_no']}\n{game.emoji.get('karma.luck')} Cơ duyên **{d['luck']:+g}** · {pct({'drop_pct': d['luck'], 'npc_favor_pct': 2 * d['luck']})}")
    old = lambda s: f" · {game.emoji.get('karma.past')} kiếp {s['life_no']}" if s["life_no"] < d["life_no"] else ""  # noqa: E731
    add_field(e, f"Nhân Quả Ấn ({d['total']})", lines_block([seal_line(game, s) + old(s) for s in d["seals"][:12]], 1020))
    note_field(e, note)
    v = OwnedView(game, user.id, refresh=lambda: self_fn(game, user, guild_id))

    async def again(interaction, n):
        await show(interaction, await self_fn(game, user, guild_id, n))

    async def other(interaction):
        await show(interaction, await (nhanqua_screen if cut else catnhanqua_screen)(game, user, guild_id))
    o = lambda s, desc, icon=None: opt(game, f"{game.reg.karma_kinds[s['kind']]['name']} · {s['name']}", s["id"], desc, icon)  # noqa: E731
    if cut:
        have = await game.inventory.count(game.db, user.id, game.reg.karma["cut_item"])
        add_field(e, game.reg.items[game.reg.karma["cut_item"]]["name"], f"×{have}")

        async def do_cut(interaction, values):
            await again(interaction, await game.karma.cut(user.id, int(values[0])))
        v.select("Cắt đứt…", [o(s, f"{s['weight']:+d} · Nhân Quả Thạch ×{game.karma.cut_cost(ctx, s)}") for s in d["seals"]], do_cut, row=0)
    else:
        async def do_resolve(interaction, values):
            await again(interaction, await game.karma.resolve(user.id, int(values[0])))

        async def do_promise(interaction, values):
            await again(interaction, await game.karma.promise(user.id, values[0]))
        v.select(f"Kết nhân quả (ấn ≥ {game.reg.karma['resolve_min']}, 1 lần/ngày)…", [o(s, f"{s['weight']:+d}", "karma.resolve") for s in d["seals"]
                                                                       if s["weight"] >= game.reg.karma["resolve_min"] and not s["due"]], do_resolve, row=0)
        npcs = await game.db.fetchall("SELECT npc_id FROM npcs WHERE region_id=? ORDER BY npc_id LIMIT 25", (ctx.player["current_region"],))
        v.select("Hứa giúp NPC trong khu vực…", [opt(game, game.reg.npcs[n[0]]["name"], n[0], game.reg.npcs[n[0]].get("role"), "karma.promise") for n in npcs if n[0] in game.reg.npcs], do_promise, row=1)
    v.button("Nhân quả" if cut else "Cắt nhân quả", other, emoji="◀️" if cut else "✖️", style=S, row=3)
    return Screen(e, v)


@screen("nhanqua")
async def nhanqua_screen(game, user, guild_id, note=None) -> Screen:
    return await _seal_screen(game, user, guild_id, False, note)


@screen("catnhanqua")
async def catnhanqua_screen(game, user, guild_id, note=None) -> Screen:
    return await _seal_screen(game, user, guild_id, True, note)


# ====================================================================== ĐẠO TÀNG
@screen("daotang")
async def daotang_screen(game, user, guild_id, category: str | None = None, note=None, entry: int | None = None) -> Screen:
    ctx = await game.players.load(user.id)
    lib = game.library
    cats = lib.cfg["categories"]
    pts, total = await lib.points(game.db, user.id)
    v = OwnedView(game, user.id, refresh=lambda: daotang_screen(game, user, guild_id, category, None, entry))

    async def again(interaction, n=None, cat=category, en=None):
        await show(interaction, await daotang_screen(game, user, guild_id, cat, n, en))
    if entry:
        x = await lib.get(game.db, entry)
        e = embed(game, x["title"], "btn.scroll", desc=x["body"])
        add_field(e, cats[x["category"]], f"#{x['id']} · {x['author_name']} (kiếp {x['life_no']}) · ⭐ {x['votes']} · {x['studies']} lượt tham ngộ")
        note_field(e, note)

        async def vote(interaction):
            await again(interaction, await lib.vote(user.id, entry), en=entry)

        async def study(interaction):
            await again(interaction, await lib.study(user.id, entry), en=entry)

        async def back(interaction):
            await again(interaction)
        own = x["author_id"] == user.id
        v.button("Tham ngộ", study, emoji="📚", style=G, row=0, disabled=own)
        v.button("Tán thưởng", vote, emoji="⭐", row=0, disabled=own)
        v.button("Đạo Tàng", back, emoji="◀️", style=S, row=0)
        return Screen(e, v)
    rows = await lib.list(category)
    e = embed(game, "Đạo Tàng" + (f" · {cats[category]}" if category else ""), "btn.books", desc=f"Điểm tri thức **{pts}** (tổng {total})")
    add_field(e, "Ghi chép", lines_block([f"`#{x['id']}` **{x['title']}** · {x['author_name']} · ⭐ {x['votes']}" for x in rows[:12]], 1000))
    note_field(e, note)

    async def pick_cat(interaction, values):
        await again(interaction, None, None if values[0] == "all" else values[0])

    async def read(interaction, values):
        await again(interaction, None, en=int(values[0]))

    async def swap(interaction, values):
        await again(interaction, await lib.exchange(user.id, values[0]))

    async def write(interaction):
        if not category:
            raise GameError("Chọn phân loại trước.")
        await show(interaction, await write_screen(game, user, guild_id, category))

    async def inherit(interaction, values):
        await again(interaction, await lib.inherit(user.id, int(values[0])))
    v.select("Phân loại…", [opt(game, "Tất cả", "all", default=not category)] + [opt(game, n, k, default=k == category) for k, n in cats.items()], pick_cat, row=0)
    v.select("Đọc…", [opt(game, x["title"], x["id"], f"{cats[x['category']]} · {x['author_name']}") for x in rows], read, row=1)
    herit = await lib.heritage(game.db, ctx)
    if herit:
        v.select(f"Nhận lại công pháp kiếp trước ({lib.cfg['inherit_cost']} điểm)…",
                 [opt(game, game.techniques.get_def(x["ref"])["name"], x["id"], f"Kiếp {x['life_no']}") for x in herit], inherit, row=2)
    v.select("Đổi điểm tri thức…", [opt(game, game.reg.items[x["id"]]["name"], x["id"], f"{x['cost']} điểm", f"item.{x['id']}") for x in lib.cfg["exchange"]], swap, row=3)
    v.button("Ghi chép", write, emoji="📝", style=G, row=4, disabled=not category)
    return Screen(e, v)


async def write_screen(game, user, guild_id, category: str) -> Screen:
    ctx = await game.players.load(user.id)
    lib = game.library
    refs = await lib.refs(game.db, ctx, category)
    e = embed(game, f"Ghi chép · {lib.cfg['categories'][category]}", "btn.note", desc="Chọn chủ đề" if refs else "Chưa có chủ đề đủ hiểu biết để ghi chép.")
    v = OwnedView(game, user.id)

    async def pick(interaction, values):
        ref = values[0]

        async def done(it, vals):
            lines = await lib.publish(user.id, category, ref, vals["title"], vals["body"])
            await show(it, await daotang_screen(game, user, guild_id, category, lines))
        await interaction.response.send_modal(FormModal(game, "Công bố ghi chép", [("title", "Tiêu đề", "3–80 ký tự", dict(refs)[ref][:80], True, False),
                                                                                 ("body", "Nội dung", f"{lib.cfg['body_min']}–{lib.cfg['body_max']} ký tự", None, True, True)], done))

    async def back(interaction):
        await show(interaction, await daotang_screen(game, user, guild_id, category))
    v.select("Chủ đề…", [opt(game, n, r) for r, n in refs], pick, row=0)
    v.button("Đạo Tàng", back, emoji="◀️", style=S, row=1)
    return Screen(e, v)
