"""Màn hình lõi: Menu chính, Nhập đạo, Hồ sơ nhiều trang, Cài đặt, Danh sách lệnh."""
from __future__ import annotations

import asyncio
import datetime as dt
import json

import discord

from ..core import bignum
from ..core.errors import GameError, NotRegistered
from ..core.text import bar
from .common import (COLOR_OK, FormModal, OwnedView, Paginator, Screen, add_field, embed, show)
from .registry import SCREENS, load_all, screen

MENU = [
    ("hoso", "Hồ sơ", "ui.profile", "Thông tin nhân vật"),
    ("tuluyen", "Tu luyện", "ui.cultivate", "Linh tức tuần hoàn, bế quan"),
    ("ngodao", "Ngộ đạo", "ui.enlighten", "Mảnh đạo lý, cảm ngộ"),
    ("dotpha", "Đột phá", "ui.breakthrough", "Xem điều kiện & đột phá"),
    ("daodao", "Đại đạo", "ui.dao", "108 đại đạo"),
    ("noicanh", "Nội cảnh", "ui.inner_world", "Thế giới bên trong"),
    ("congphap", "Công pháp", "ui.technique", "Công pháp & thần thông"),
    ("phapbao", "Pháp bảo", "ui.artifact", "Trang bị pháp bảo"),
    ("linhthu", "Linh thú", "ui.beast", "Linh thú đồng hành"),
    ("nghenghiep", "Nghề nghiệp", "ui.profession", "20 nghề, chế tạo"),
    ("thegioi", "Thế giới", "ui.world", "Bản đồ, khám phá, sự kiện"),
    ("tongmon", "Tông môn", "ui.sect", "Tông môn & bảo khố"),
    ("tuido", "Túi đồ", "ui.inventory", "Vật phẩm, sử dụng"),
    ("nhiemvu", "Nhiệm vụ", "ui.quest", "Nhiệm vụ & thành tựu"),
    ("phucloi", "Phúc lợi", "ui.welfare", "Điểm danh, quà, thư"),
    ("code", "Nhập code", "ui.giftcode", "Giftcode"),
    ("denbu", "Đền bù", "ui.compensation", "Gói đền bù hiện hành"),
    ("denbucu", "Đền bù cũ", "ui.legacy_reward", "Kho đền bù phiên bản trước"),
    ("hethan", "Hết hạn", "btn.hourglass", "Mục đã / sắp hết hạn"),
    ("caidat", "Cài đặt", "ui.settings", "Tùy chỉnh giao diện"),
]
MENU_VANDAO = [
    ("linhvat", "Linh vật", "spirit.linh_mach_3", "Vạn vật hữu linh"),
    ("thiendao", "Thiên Đạo", "heaven.main", "Thiên luật, thiên mệnh, công đức"),
    ("sangdao", "Sáng đạo", "heaven.symbol_00", "Cảnh giới tự sáng"),
    ("sangtaocanhgioi", "Sáng tạo cảnh giới", "heaven.symbol_05", "Nghiên cứu cảnh giới riêng"),
    ("daothong", "Đạo thống", "doctrine.main", "Trường phái, học thuyết, luận đạo"),
    ("thoikhong", "Dòng thời gian", "timeline.mat_phap_gate", "5 thế giới song song"),
    ("nhanqua", "Nhân quả", "karma.main", "Nhân Quả Ấn, lời hứa"),
    ("catnhanqua", "Cắt nhân quả", "karma.cut", "Dùng Nhân Quả Thạch"),
    ("daotang", "Đạo Tàng", "btn.books", "Thư viện tri thức"),
    ("bienniensu", "Biên niên sử", "btn.scroll", "Lịch sử thế giới"),
]


def realm_text(game, ctx) -> str:
    rd = game.reg.realm(ctx.realm_idx)
    return f"{game.emoji.get(rd['emoji'])} **{rd['name']}** · {rd['substages'][ctx.sub_stage]}"


def settings_of(ctx) -> dict:
    try:
        return json.loads(ctx.player.get("settings") or "{}")
    except (TypeError, ValueError):
        return {}


async def open_screen(game, interaction: discord.Interaction, key: str) -> None:
    load_all()
    fn = SCREENS.get(key)
    if not fn:
        raise GameError("Màn hình không tồn tại.")
    await show(interaction, await fn(game, interaction.user, interaction.guild_id))


# ====================================================================== MENU
async def main_menu(game, user, guild_id) -> Screen:
    if not await game.players.exists(user.id):
        return await nhapdao_screen(game, user, guild_id)
    ctx = await game.players.load(user.id)
    rd = game.reg.realm(ctx.realm_idx)
    e = embed(game, f"Thái Sơ Đạo Giới — {ctx.player['dao_hieu']}", "ui.menu", color=rd["color"],
              desc=f"{realm_text(game, ctx)}\nKhu vực: **{game.reg.regions[ctx.player['current_region']]['name']}**\n"
                   "Chọn hạng mục bên dưới.")
    v = OwnedView(game, user.id, back=False)
    opts = [discord.SelectOption(label=label, value=key, description=desc, emoji=game.emoji.partial(ek))
            for key, label, ek, desc in MENU]

    async def pick(interaction, values):
        await open_screen(game, interaction, values[0])

    v.select("Chọn hạng mục…", opts, pick, row=0)
    v.select("Vạn Vật Khai Đạo…", [discord.SelectOption(label=label, value=key, description=desc, emoji=game.emoji.partial(ek))
                                    for key, label, ek, desc in MENU_VANDAO], pick, row=2)

    async def quick(key):
        async def cb(interaction):
            await open_screen(game, interaction, key)
        return cb

    v.button("Tu luyện", await quick("tuluyen"), emoji=game.emoji.partial("ui.cultivate"), style=discord.ButtonStyle.success, row=1)
    v.button("Đột phá", await quick("dotpha"), emoji=game.emoji.partial("ui.breakthrough"), row=1)
    v.button("Khám phá", await quick("thegioi"), emoji=game.emoji.partial("ui.world"), row=1)
    v.button("Nhiệm vụ", await quick("nhiemvu"), emoji=game.emoji.partial("ui.quest"), row=1)
    return Screen(e, v)


# ====================================================================== NHẬP ĐẠO
async def nhapdao_screen(game, user, guild_id, preset_name: str | None = None) -> Screen:
    if await game.players.exists(user.id):
        raise GameError("Đạo hữu đã nhập đạo rồi.", hint="Dùng `?hoso` để xem hồ sơ.")
    reg = game.reg
    state = {"origin": None, "region": None, "orientation": None, "name": preset_name}

    def render() -> discord.Embed:
        e = embed(game, "Nhập Đạo — Bước vào Thái Sơ Đạo Giới", "ui.enter",
                  desc="Chọn **xuất thân**, **khu vực khởi đầu** và **thiên hướng tu luyện**, rồi bấm **Khai mở linh căn** "
                       "để đặt đạo hiệu. Linh căn, thể chất và bản mệnh đạo chủng sẽ được thiên địa định đoạt.")
        o = reg.origins.get(state["origin"] or "")
        add_field(e, "Xuất thân", f"**{o['name']}** — {o['desc']}\n✅ {o['perk']}\n" +
                  "Ưu: " + ", ".join(f"{k} +{v}" for k, v in o["bonus"].items()) +
                  ("\nHạn chế: " + ", ".join(f"{k} {v}" for k, v in o["penalty"].items()) if o["penalty"] else "")
                  if o else "*Chưa chọn*")
        r = reg.regions.get(state["region"] or "")
        add_field(e, "Khu vực khởi đầu", f"**{r['name']}** · linh khí {r['spirit_qi']} · {r['terrain']}" if r else "*Chưa chọn*", True)
        ori = reg.orientations.get(state["orientation"] or "")
        add_field(e, "Thiên hướng", f"**{ori['name']}** — {ori['desc']}" if ori else "*Chưa chọn*", True)
        if state["name"]:
            add_field(e, "Đạo hiệu dự kiến", f"**{state['name']}**")
        return e

    v = OwnedView(game, user.id, back=False, timeout=600)

    async def set_origin(interaction, values):
        state["origin"] = values[0]
        await interaction.response.edit_message(embed=render(), view=v)

    async def set_region(interaction, values):
        state["region"] = values[0]
        await interaction.response.edit_message(embed=render(), view=v)

    async def set_ori(interaction, values):
        state["orientation"] = values[0]
        await interaction.response.edit_message(embed=render(), view=v)

    v.select("Xuất thân…", [discord.SelectOption(label=o["name"], value=o["id"], description=o["desc"][:100])
                            for o in reg.origins.values()], set_origin, row=0)
    v.select("Khu vực khởi đầu…", [discord.SelectOption(label=r["name"], value=r["id"], description=f"{r['layer_name']} · linh khí {r['spirit_qi']}")
                                   for r in game.players.start_regions()], set_region, row=1)
    v.select("Thiên hướng tu luyện…", [discord.SelectOption(label=o["name"], value=o["id"], description=o["desc"][:100])
                                       for o in reg.orientations.values()], set_ori, row=2)

    async def do_create(interaction: discord.Interaction, name: str):
        res = await game.players.create(user.id, name, state["origin"], state["region"], state["orientation"], guild_id=interaction.guild_id)
        await show(interaction, await created_screen(game, user, res))

    async def open_modal(interaction: discord.Interaction):
        if not all(state[k] for k in ("origin", "region", "orientation")):
            raise GameError("Hãy chọn đủ xuất thân, khu vực và thiên hướng.")

        async def submit(it: discord.Interaction, vals):
            await it.response.defer()
            await do_create(it, vals["name"])

        await interaction.response.send_modal(FormModal(game, "Đặt đạo hiệu", [
            ("name", "Đạo hiệu (2–24 ký tự)", "VD: Lăng Tiêu", state["name"], True, False)], submit))

    v.button("Khai mở linh căn", open_modal, emoji=game.emoji.partial("ui.breakthrough"), style=discord.ButtonStyle.success, row=3)
    return Screen(render(), v)


async def created_screen(game, user, res: dict) -> Screen:
    reg = game.reg
    ctx = await game.players.load(user.id)
    root, body = reg.roots[res["root"]], reg.bodies[res["body"]]
    e = embed(game, f"{ctx.player['dao_hieu']} chính thức nhập đạo!", "status.success", color=COLOR_OK,
              desc=f"Kiếp thứ **{res['life_no']}** bắt đầu tại **{reg.regions[ctx.player['current_region']]['name']}**.")
    add_field(e, "Linh căn", f"**{root['name']}** ({', '.join(reg.elements[x]['name'] for x in root['elements'])}) · tinh thuần {res['purity']}%", True)
    add_field(e, "Thể chất", f"**{body['name']}**", True)
    add_field(e, "Bản mệnh đạo chủng", f"**{ctx.seed['name']}** — giai đoạn {reg.dao_seed['stages'][0]['name']}", False)
    add_field(e, "Hành trang nhập đạo", f"Công pháp: **{reg.techniques[res['technique']]['name']}**\n"
                                        f"Thần thông: **{reg.skills[res['skill']]['name']}**\n500 Linh Thạch")
    if res["inheritance"]:
        inh = res["inheritance"]
        add_field(e, "Kế thừa kiếp trước", f"Từ **{inh.get('past_name', '?')}** — nhân quả {inh.get('karma', 0)}, "
                                           f"{len(inh.get('titles', []))} danh hiệu" + (", 1 pháp bảo" if inh.get("artifact") else ""))
    add_field(e, "Bước tiếp theo", "• `?tuluyen` (hoặc `.tuluyen`) để dẫn khí nhập thể\n• `?nhiemvu` xem chuỗi nhiệm vụ Tân thủ\n"
                                   "• `?phucloi` nhận quà tân thủ · `?code THAISOV1`")
    v = OwnedView(game, user.id)

    async def go(interaction):
        await open_screen(game, interaction, "tuluyen")

    v.button("Bắt đầu tu luyện", go, emoji=game.emoji.partial("ui.cultivate"), style=discord.ButtonStyle.success)
    return Screen(e, v)


# ====================================================================== HỒ SƠ
async def profile_pages(game, target_id: int, viewer_id: int) -> list[discord.Embed]:
    reg = game.reg
    ctx = await game.players.load(target_id)
    rd = reg.realm(ctx.realm_idx)
    st = ctx.stats
    p = ctx.player
    title = reg.titles.get(p["active_title"] or "", {}).get("name", "—")
    req = game.stats.tu_vi_req(ctx.realm_idx, min(ctx.sub_stage, 3))
    curs = await game.currency.all(game.db, target_id)
    color = rd["color"]

    e1 = embed(game, f"Hồ sơ · {p['dao_hieu']}", "ui.profile", color=color, desc=f"🏷️ Danh hiệu: **{title}**\n{realm_text(game, ctx)}")
    add_field(e1, "Tu vi", f"{bignum.fmt(ctx.tu_vi, True)} / {bignum.fmt(req, True)}\n{bar(min(ctx.tu_vi, req), req)}")
    add_field(e1, "Kỷ nguyên", f"{rd['era_name']} — {reg.meta['eras'][rd['era']]['desc']}")
    add_field(e1, "Năng lực cảnh giới", rd["ability"], True)
    add_field(e1, "Căn cơ", str(st["can_co"]), True)
    add_field(e1, "Phá hạn", str(ctx.realm["limit_breaks"]), True)
    sect = ctx.sect["name"] if ctx.sect else "Tán tu"
    add_field(e1, "Tông môn", sect, True)
    add_field(e1, "Danh vọng", bignum.fmt(curs.get("danh_vong", 0)), True)
    add_field(e1, "Khu vực", reg.regions[p["current_region"]]["name"], True)
    add_field(e1, "Xuất thân · Thiên hướng", f"{reg.origins[p['origin']]['name']} · {reg.orientations[p['orientation']]['name']}")
    add_field(e1, "Thời gian nhập đạo", f"<t:{p['created_at']}:D> (kiếp {p['life_no']})")

    e2 = embed(game, f"Thuộc tính · {p['dao_hieu']}", "ui.stats", color=color)
    for k, label in (("linh_luc", "Linh lực"), ("than_hon", "Thần hồn"), ("the_chat", "Thể chất"), ("ngo_tinh", "Ngộ tính"),
                     ("khi_van", "Khí vận"), ("dao_tam", "Đạo tâm"), ("cam_ngo", "Cảm ngộ"), ("impurity", "Tạp chất")):
        add_field(e2, label, str(st[k]), True)
    add_field(e2, "Nhân quả", str(p["karma"]), True)
    cs = game.stats.combat_stats(ctx)
    add_field(e2, "Chỉ số chiến đấu", f"Sinh lực {int(cs['hp'])} · Linh lực {int(cs['mp'])} · Công {int(cs['atk'])} · Thủ {int(cs['def'])}\n"
                                      f"Tốc {int(cs['spd'])} · Kháng {int(cs['res'])} · Đạo lực {int(cs['dao_luc'])}")
    add_field(e2, "Chiến lực", f"**{bignum.fmt(game.stats.power(ctx))}**")
    opened = sum(1 for m in ctx.meridians if m["level"] > 0)
    add_field(e2, "Kinh mạch", f"{opened}/{len(ctx.meridians)} khai mở", True)
    add_field(e2, "Mệt mỏi", f"{game.stats.current_fatigue(ctx)}/200", True)

    e3 = embed(game, f"Đạo đồ · {p['dao_hieu']}", "ui.dao", color=color)
    root, body = reg.roots[ctx.talents["root_id"]], reg.bodies[ctx.talents["body_id"]]
    add_field(e3, "Linh căn", f"{root['name']} · {ctx.talents['root_purity']}%", True)
    add_field(e3, "Thể chất", body["name"], True)
    si = game.daos.seed_info(ctx.seed)
    add_field(e3, "Bản mệnh đạo chủng", f"**{ctx.seed['name']}** · {si['stage']['name']} · ổn định {ctx.seed['stability']}"
              + (f"\nDung hợp: {ctx.seed['fusion']}" if ctx.seed["fusion"] else ""))
    md = ctx.main_dao
    add_field(e3, "Đại đạo chủ tu", f"{reg.daos[md['dao_id']]['name']} · {reg.meta['dao_levels'][min(md['level'], len(reg.meta['dao_levels']) - 1)]}"
              if md else "Chưa chủ tu", True)
    add_field(e3, "Đại đạo đã lĩnh ngộ", str(len(ctx.daos)), True)
    mt = ctx.main_technique
    if mt:
        td = game.techniques.get_def(mt["technique_id"]) or {"name": mt["technique_id"]}
        add_field(e3, "Công pháp chủ tu", f"{td['name']} · {game.techniques.stage_name(mt['stage'])}")
    st_inner = reg.inner_world["stages"][ctx.inner["stage"]]
    add_field(e3, "Nội cảnh", f"{st_inner['name']} · diện tích {ctx.inner['area']}", True)

    e4 = embed(game, f"Tài sản & thành tựu · {p['dao_hieu']}", "ui.inventory", color=color)
    add_field(e4, "Tiền tệ", "\n".join(f"{game.emoji.get(c['emoji'])} {c['name']}: **{bignum.fmt(curs.get(c['id'], 0))}**"
                                       for c in reg.currencies.values()))
    arts = [f"[{a['slot']}] {reg.items[a['item_id']]['name']} +{a['level']}" for a in ctx.artifacts]
    add_field(e4, "Pháp bảo đang trang bị", "\n".join(arts) or "—")
    beast = ctx.active_beast
    add_field(e4, "Linh thú đồng hành", f"{beast['nickname'] or reg.beasts[beast['species_id']]['name']} Lv.{beast['level']}" if beast else "—", True)
    ach = await game.db.fetchval("SELECT COUNT(*) FROM player_achievements WHERE player_id=?", (target_id,), 0)
    add_field(e4, "Thành tựu", f"{ach}/{len(reg.achievements)}", True)
    add_field(e4, "Danh hiệu sở hữu", ", ".join(reg.titles[t]["name"] for t in ctx.titles if t in reg.titles) or "—")
    return [e1, e2, e3, e4]


@screen("hoso")
async def hoso_screen(game, user, guild_id, target: discord.abc.User | None = None) -> Screen:
    tid = target.id if target else user.id
    if not await game.players.exists(tid):
        raise NotRegistered() if tid == user.id else GameError("Người này chưa nhập đạo.")
    pages = await profile_pages(game, tid, user.id)
    ctx = await game.players.load(tid)

    def extra(v: Paginator):
        if tid != user.id:
            return

        async def titles(interaction):
            await show(interaction, await title_screen(game, user, guild_id))
        v.button("Danh hiệu", titles, emoji="🏷️", row=2)

    v = Paginator(game, user.id, pages, extra=extra)
    # thẻ hồ sơ gắn vào trang đầu (tệp đính kèm giữ nguyên khi lật trang)
    from .cards import attach_card, profile_card
    return attach_card(Screen(v.current, v), await asyncio.to_thread(profile_card, game, ctx), settings_of(ctx))


async def title_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    e = embed(game, "Danh hiệu", "ui.title", desc="Chọn danh hiệu để hiển thị trên hồ sơ.")
    owned = [t for t in ctx.titles if t in reg.titles]
    add_field(e, "Đang dùng", reg.titles.get(ctx.player["active_title"] or "", {}).get("name", "—"))
    add_field(e, "Sở hữu", "\n".join(f"• {reg.titles[t]['name']} — {reg.titles[t].get('desc', '')}" for t in owned) or "Chưa có danh hiệu")
    v = OwnedView(game, user.id, refresh=lambda: title_screen(game, user, guild_id))

    async def pick(interaction, values):
        await game.players.set_title(user.id, None if values[0] == "_none" else values[0])
        await show(interaction, await title_screen(game, user, guild_id))

    opts = [discord.SelectOption(label="Không hiển thị", value="_none")] + [
        discord.SelectOption(label=reg.titles[t]["name"][:100], value=t) for t in owned[:24]]
    v.select("Chọn danh hiệu…", opts, pick, row=0)
    return Screen(e, v)


# ====================================================================== CÀI ĐẶT
SETTING_LABELS = {"banners": ("Hiển thị banner", True), "compact": ("Rút gọn nhật ký chiến đấu", False),
                  "mail_ping": ("Nhắc khi có thư mới", True)}


@screen("caidat")
async def settings_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    s = settings_of(ctx)
    e = embed(game, "Cài đặt", "ui.settings", desc="Bấm để bật/tắt tùy chọn hiển thị cá nhân.")
    v = OwnedView(game, user.id, refresh=lambda: settings_screen(game, user, guild_id))
    for key, (label, default) in SETTING_LABELS.items():
        on = s.get(key, default)
        add_field(e, label, "🟢 Bật" if on else "⚪ Tắt", True)

        async def toggle(interaction, _k=key, _on=on):
            await game.players.update_settings(user.id, **{_k: not _on})
            await show(interaction, await settings_screen(game, user, guild_id))
        v.button(label, toggle, style=discord.ButtonStyle.success if on else discord.ButtonStyle.secondary, row=0)
    add_field(e, "Tiền tố lệnh", " ".join(f"`{p}`" for p in game.config.prefixes) + " và lệnh gạch chéo `/`")
    return Screen(e, v)


# ====================================================================== DANH SÁCH LỆNH
COMMAND_GROUPS = [
    ("Khởi đầu", "nhapdao, menu, hoso/profile, caidat, lenh"),
    ("Tu luyện", "tuluyen, bequan, ngodao, dotpha, phahan, linhcan, thechat, daochung, daodao, noicanh"),
    ("Công pháp & trang bị", "congphap, thanthong, tuido, dung, khoa, phapbao, trangbi, linhthu, nghenghiep"),
    ("Thế giới & chiến đấu", "thegioi, bando, didi, khampha, bicanh, npc, daohuu, thach dau, phoban, boss"),
    ("Xã hội & kinh tế", "tongmon, cuahang, cho, giaodich, luanhoi/chuyenthe"),
    ("Vạn Vật Khai Đạo", "linhvat, thiendao, sangdao, sangtaocanhgioi, daothong, luandao @người, thoikhong, nhanqua, catnhanqua, daotang, bienniensu"),
    ("Phúc lợi & quà", "nhiemvu, thanhtuu, phucloi, diemdanh, thu, code/giftcode, denbu, denbucu, lichsudenbu, hethan"),
    ("Bảng tỉ lệ", "tilerot (tỉ lệ rơi mọi vật phẩm), tuchat (tư chất linh căn / thể chất)"),
    ("Quản trị (slash)", "/admin code create|edit|disable|list|stats|export · /admin compensation create|publish|archive|"
                         "reopen|expire|import|history|preview|map|reconcile · /admin emoji sync|report · /admin andaotang · /admin audit"),
    ("Sao lưu & cài file (admin)", "backupdb, dungbackup (dùng file backupdb), saoluu, khoiphuc, caifile (Google Drive / link / đính kèm), khoidonglai"),
]


async def command_list(game) -> discord.Embed:
    pf = " ".join(f"`{p}`" for p in game.config.prefixes)
    e = embed(game, "Danh sách lệnh", "ui.menu", desc=f"Tiền tố: {pf} hoặc `/`. Ví dụ: `?tuluyen`, `.tuluyen`, `/tuluyen`.")
    for name, cmds in COMMAND_GROUPS:
        add_field(e, name, cmds)
    return e


def fmt_ts(ts: int) -> str:
    return f"<t:{int(ts)}:f>" if ts else "—"


def fmt_date(ts: int) -> str:
    return dt.datetime.fromtimestamp(ts, dt.timezone(dt.timedelta(hours=7))).strftime("%d/%m/%Y") if ts else "—"
