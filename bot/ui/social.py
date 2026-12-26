"""Màn hình xã hội & kinh tế: tông môn, cửa hàng, chợ, giao dịch, nhiệm vụ, thành tựu, phúc lợi, thư, luân hồi."""
from __future__ import annotations

import json

import discord

from ..core import bignum
from ..core.errors import GameError
from ..core.text import bar
from ..services.sect import BUILDINGS, ROLES
from .common import COLOR_ERR, FormModal, OwnedView, Paginator, Screen, add_field, embed, lines_block, parse_int, reply_error, show
from .registry import screen
from .screens import fmt_ts


def note_field(e, note):
    if note:
        add_field(e, "Kết quả", lines_block(note if isinstance(note, list) else [note], 1000))


def _member_id(raw: str) -> int:
    return parse_int(raw.strip().strip("<@!>"), "ID người chơi")


# ====================================================================== TÔNG MÔN
@screen("tongmon")
async def tongmon_screen(game, user, guild_id, note=None, tab: str = "home") -> Screen:
    await game.players.require(user.id)
    m = await game.sects.my(game.db, user.id)
    v = OwnedView(game, user.id, refresh=lambda: tongmon_screen(game, user, guild_id, None, tab))
    if not m:
        e = embed(game, "Tông Môn", "ui.sect", desc="Đạo hữu đang là tán tu. Gửi đơn gia nhập hoặc tự lập tông môn (Linh Tướng Cảnh, 50.000 Linh Thạch).")
        note_field(e, note)
        sects = await game.sects.list()
        add_field(e, "Tông môn đang tuyển", lines_block([f"• **{s['name']}** (ID {s['sect_id']}) · cấp {s['level']} · danh vọng {s['reputation']}"
                                                         for s in sects if s["recruiting"]], 1000) or "Chưa có")

        async def apply(interaction, values):
            await show(interaction, await tongmon_screen(game, user, guild_id, await game.sects.apply(user.id, int(values[0]))))

        v.select("Xin gia nhập…", [discord.SelectOption(label=s["name"], value=str(s["sect_id"])) for s in sects if s["recruiting"]][:25], apply, row=0)

        async def create(interaction):
            async def submit(it, vals):
                sid = await game.sects.create(user.id, vals["name"], vals.get("desc", ""))
                await show(it, await tongmon_screen(game, user, guild_id, f"Khai tông lập phái thành công (ID {sid})!"))
            await interaction.response.send_modal(FormModal(game, "Thành lập tông môn", [
                ("name", "Tên tông môn", None, None, True, False), ("desc", "Tôn chỉ", None, None, False, True)], submit))
        v.button("Thành lập", create, emoji="🏯", style=discord.ButtonStyle.success, row=1)
        return Screen(e, v)

    sid = m["sect_id"]
    rank = ROLES[m["role"]][1]
    b = json.loads(m["buildings"])
    e = embed(game, f"Tông Môn · {m['name']}", "ui.sect",
              desc=f"{m['description'] or ''}\nCấp **{m['level']}** · linh mạch {m['linh_mach']} · danh vọng {m['reputation']} · "
                   f"{'đang tuyển' if m['recruiting'] else 'đóng tuyển'}\nChức vị: **{ROLES[m['role']][0]}** · cống hiến {m['contribution']}")
    note_field(e, note)
    if tab == "home":
        add_field(e, "Kiến trúc", "\n".join(f"• {d['name']} Lv.{b.get(k, 0)} — {d['effect']}" for k, d in BUILDINGS.items()))
        logs = await game.sects.logs(sid)
        add_field(e, "Lịch sử hoạt động", lines_block([f"{fmt_ts(l['ts'])} {l['text']}" for l in logs[:8]], 1000))
    elif tab == "members":
        mem = await game.sects.members(sid)
        add_field(e, f"Thành viên ({len(mem)}/{game.sects.capacity(m)})", lines_block(
            [f"• **{x['dao_hieu']}** — {ROLES[x['role']][0]} · {game.reg.realm(x['realm_idx'])['name']} · cống hiến {x['contribution']}" for x in mem], 1020))
        if rank >= 2:
            apps = await game.sects.applications(user.id)
            add_field(e, "Đơn xin gia nhập", lines_block([f"• `{a['player_id']}` <@{a['player_id']}>" for a in apps], 500) or "—")
    elif tab == "treasury":
        assets, logs = await game.sects.treasury(sid)
        add_field(e, "Bảo khố", lines_block([f"• {_asset_name(game, a['asset'])}: {bignum.fmt(bignum.to_int(a['amount']))}" for a in assets], 1000) or "Trống")
        add_field(e, "Nhật ký bảo khố", lines_block([f"{fmt_ts(l['ts'])} `{l['player_id']}` {l['action']} {_asset_name(game, l['asset'])} {l['amount']}" for l in logs], 1000))
    elif tab == "library":
        lib = await game.sects.library(sid)
        add_field(e, "Tàng Kinh Các", lines_block([f"• {(game.techniques.get_def(x['technique_id']) or {'name': x['technique_id']})['name']}" for x in lib], 1000) or "Trống")
        rel = await game.sects.relations(sid)
        rel_vi = {"alliance": "Liên minh", "hostile": "Đối địch", "neutral": "Trung lập", "pending_alliance": "Chờ kết minh"}
        add_field(e, "Ngoại giao", lines_block([f"• {r['name']}: {rel_vi.get(r['relation'], r['relation'])}" for r in rel], 500) or "—")

    async def tab_select(interaction, values):
        await show(interaction, await tongmon_screen(game, user, guild_id, None, values[0]))

    v.select("Mục…", [discord.SelectOption(label=l, value=k, default=k == tab) for k, l in
                      (("home", "Tổng quan"), ("members", "Thành viên"), ("treasury", "Bảo khố"), ("library", "Tàng kinh & ngoại giao"))], tab_select, row=0)

    def mk(fn):
        async def cb(interaction):
            await show(interaction, await tongmon_screen(game, user, guild_id, await fn(), tab))
        return cb

    def modal(title, fields, fn):
        async def cb(interaction):
            async def submit(it, vals):
                await show(it, await tongmon_screen(game, user, guild_id, await fn(vals), tab))
            await interaction.response.send_modal(FormModal(game, title, fields, submit))
        return cb

    v.button("Nhiệm vụ tông môn", mk(lambda: game.sects.daily_task(user.id)), emoji="📋", row=1)
    v.button("Cống hiến LT", modal("Cống hiến Linh Thạch", [("n", "Số Linh Thạch", None, None, True, False)],
                                   lambda vals: game.sects.donate(user.id, parse_int(vals["n"], "Số lượng", 1))), emoji="💎", row=1)
    v.button("Góp vật phẩm", modal("Góp vật phẩm vào bảo khố", [("item", "Tên vật phẩm", None, None, True, False), ("n", "Số lượng", "1", "1", True, False)],
                                   lambda vals: _donate_item(game, user.id, vals)), emoji="📦", row=1)
    v.button("Đại hội luận đạo", mk(lambda: game.sects.debate_tournament(user.id)), emoji="☯️", row=1)
    v.button("Tàng kinh", modal("Tàng Kinh Các", [("act", "góp / học", "hoc", "hoc", True, False), ("tech", "Tên công pháp", None, None, True, False)],
                                lambda vals: _library(game, user.id, vals)), emoji="📚", row=2)
    if rank >= 2:
        v.button("Duyệt đơn", modal("Duyệt đơn gia nhập", [("pid", "ID người xin", None, None, True, False)],
                                    lambda vals: game.sects.accept(user.id, _member_id(vals["pid"]))), emoji="✅", row=2)
        v.button("Rút bảo khố", modal("Rút bảo khố", [("asset", "linh_thach hoặc tên vật phẩm", "linh_thach", "linh_thach", True, False),
                                                      ("n", "Số lượng", None, None, True, False)],
                                      lambda vals: game.sects.withdraw(user.id, _asset_key(game, vals["asset"]), parse_int(vals["n"], "Số lượng", 1))), emoji="🏦", row=2)

        async def upgrade(interaction, values):
            await show(interaction, await tongmon_screen(game, user, guild_id, await game.sects.upgrade(user.id, values[0]), tab))
        v.select("Nâng cấp kiến trúc…", [discord.SelectOption(label="Linh Mạch", value="linh_mach", description=f"Lv.{m['linh_mach']}")] +
                 [discord.SelectOption(label=d["name"], value=k, description=f"Lv.{b.get(k, 0)}") for k, d in BUILDINGS.items()], upgrade, row=3)
    if rank >= 3:
        v.button("Bổ nhiệm", modal("Bổ nhiệm chức vị", [("pid", "ID thành viên", None, None, True, False),
                                                        ("role", "pho_tong_chu/truong_lao/chap_su/de_tu/tong_chu", "truong_lao", "truong_lao", True, False)],
                                   lambda vals: game.sects.appoint(user.id, _member_id(vals["pid"]), vals["role"].strip())), emoji="🎖️", row=2)
        v.button("Trục xuất", modal("Trục xuất thành viên", [("pid", "ID thành viên", None, None, True, False)],
                                    lambda vals: game.sects.kick(user.id, _member_id(vals["pid"]))), emoji="🚫", row=2)
    if rank >= 4:
        v.button("Tuyển/Đóng", mk(lambda: game.sects.toggle_recruit(user.id)), emoji="📯", row=1)
        v.button("Ngoại giao", modal("Ngoại giao", [("sid", "ID tông môn khác", None, None, True, False),
                                                    ("rel", "alliance / neutral / hostile", "alliance", "alliance", True, False)],
                                     lambda vals: game.sects.diplomacy(user.id, parse_int(vals["sid"], "ID tông môn", 1), vals["rel"].strip())), emoji="🤝",row=4)
    if rank < 4:
        v.button("Rời tông môn", mk(lambda: game.sects.leave(user.id)), emoji="🚪", style=discord.ButtonStyle.danger, row=1)
    return Screen(e, v)


def _asset_name(game, asset: str) -> str:
    kind, _, key = asset.partition(":")
    if kind == "cur":
        return game.reg.currencies.get(key, {"name": key})["name"]
    return game.reg.items.get(key, {"name": key})["name"]


def _asset_key(game, raw: str) -> str:
    raw = raw.strip()
    if raw in game.reg.currencies:
        return f"cur:{raw}"
    it = game.reg.find_item(raw)
    if not it:
        raise GameError("Không tìm thấy tài sản.")
    return f"item:{it['id']}"


async def _donate_item(game, pid, vals):
    it = game.reg.find_item(vals["item"])
    if not it:
        raise GameError("Không tìm thấy vật phẩm.")
    return await game.sects.donate_item(pid, it["id"], parse_int(vals["n"], "Số lượng", 1))


async def _library(game, pid, vals):
    from ..core.text import normalize
    q = normalize(vals["tech"])
    tid = next((t["id"] for t in game.reg.techniques.values() if normalize(t["name"]) == q or t["id"] == vals["tech"]), None)
    if not tid:
        raise GameError("Không tìm thấy công pháp.")
    if normalize(vals["act"]).startswith("gop"):
        return await game.sects.library_donate(pid, tid)
    return await game.sects.library_learn(pid, tid)


# ====================================================================== CỬA HÀNG NPC
@screen("cuahang")
async def cuahang_screen(game, user, guild_id, note=None, page: int = 0) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    entries = [s for s in reg.shop if s["realm_req"] <= ctx.realm_idx]
    per = 15
    pages = max(1, (len(entries) + per - 1) // per)
    page = max(0, min(page, pages - 1))
    chunk = entries[page * per:(page + 1) * per]
    e = embed(game, "Cửa Hàng Thương Hội", "ui.shop", desc=f"Chỉ số giá thị trường ×{game.economy.price_index:.2f} (điều tiết lạm phát). "
                                                           f"Giới hạn mua mỗi ngày. Trang {page + 1}/{pages}")
    note_field(e, note)
    add_field(e, "Hàng hóa", lines_block([f"{game.emoji.item(reg.items[s['item']])} **{reg.items[s['item']]['name']}** — "
                                          f"{bignum.fmt(game.economy.shop_price(s))} {reg.currencies[s['currency']]['name']} · tối đa {s['daily_limit']}/ngày"
                                          for s in chunk], 1020))
    v = OwnedView(game, user.id, refresh=lambda: cuahang_screen(game, user, guild_id, None, page))

    async def buy(interaction, values):
        iid = values[0]

        async def submit(it, vals):
            await show(it, await cuahang_screen(game, user, guild_id, await game.economy.shop_buy(user.id, iid, parse_int(vals["n"], "Số lượng", 1, 99)), page))
        await interaction.response.send_modal(FormModal(game, f"Mua {reg.items[iid]['name']}"[:45], [("n", "Số lượng", "1", "1", True, False)], submit))

    v.select("Mua…", [discord.SelectOption(label=reg.items[s["item"]]["name"], value=s["item"],
                                          description=f"{bignum.fmt(game.economy.shop_price(s))} {reg.currencies[s['currency']]['name']}") for s in chunk], buy, row=0)

    async def prev(interaction):
        await show(interaction, await cuahang_screen(game, user, guild_id, None, page - 1))

    async def nxt(interaction):
        await show(interaction, await cuahang_screen(game, user, guild_id, None, page + 1))

    v.button("Trang trước", prev, emoji="◀️", disabled=page == 0, row=1)
    v.button("Trang sau", nxt, emoji="▶️", disabled=page >= pages - 1, row=1)
    return Screen(e, v)


# ====================================================================== CHỢ NGƯỜI CHƠI
@screen("cho")
async def cho_screen(game, user, guild_id, note=None, query: str | None = None, page: int = 0) -> Screen:
    await game.players.require(user.id)
    reg = game.reg
    rows = await game.economy.listings(query, limit=15, offset=page * 15)
    e = embed(game, "Chợ Giao Dịch", "ui.market", desc="Phí giao dịch 5% (tiêu hủy để chống lạm phát). Vật phẩm được ký gửi an toàn đến khi bán/hủy."
                                                       + (f"\nLọc: **{query}**" if query else "") + f" · Trang {page + 1}")
    note_field(e, note)
    add_field(e, "Đơn đang bán", lines_block([f"`#{l['listing_id']}` {reg.items[l['item_id']]['name']} ×{l['qty']}"
                                              + (" (pháp bảo)" if l["instance_id"] else "") +
                                              f" — {bignum.fmt(bignum.to_int(l['price']))} {reg.currencies[l['currency']]['name']} · người bán `{l['seller_id']}`"
                                              for l in rows], 1020) or "Không có đơn")
    v = OwnedView(game, user.id, refresh=lambda: cho_screen(game, user, guild_id, None, query, page))

    async def buy(interaction, values):
        await show(interaction, await cho_screen(game, user, guild_id, await game.economy.buy_listing(user.id, int(values[0])), query, page))

    v.select("Mua đơn…", [discord.SelectOption(label=f"#{l['listing_id']} {reg.items[l['item_id']]['name']} ×{l['qty']}"[:100], value=str(l["listing_id"]),
                                              description=f"{bignum.fmt(bignum.to_int(l['price']))} {reg.currencies[l['currency']]['name']}")
                          for l in rows if l["seller_id"] != user.id], buy, row=0)
    mine = [l for l in rows if l["seller_id"] == user.id]

    async def cancel(interaction, values):
        await show(interaction, await cho_screen(game, user, guild_id, await game.economy.cancel_listing(user.id, int(values[0])), query, page))

    v.select("Hủy đơn của tôi…", [discord.SelectOption(label=f"#{l['listing_id']} {reg.items[l['item_id']]['name']}"[:100], value=str(l["listing_id"]))
                                  for l in mine], cancel, row=1)

    async def sell(interaction):
        async def submit(it, vals):
            lid = await game.economy.list_item(user.id, vals["item"].strip(), parse_int(vals["qty"], "Số lượng", 1),
                                               parse_int(vals["price"], "Giá", 1), vals["cur"].strip() or "linh_thach")
            await show(it, await cho_screen(game, user, guild_id, f"Đăng bán thành công: đơn #{lid}", query, page))
        await interaction.response.send_modal(FormModal(game, "Đăng bán", [
            ("item", "Tên vật phẩm hoặc mã pháp bảo", None, None, True, False), ("qty", "Số lượng", "1", "1", True, False),
            ("price", "Tổng giá", None, None, True, False), ("cur", "Tiền tệ (linh_thach / linh_tinh)", "linh_thach", "linh_thach", True, False)], submit))

    async def search(interaction):
        async def submit(it, vals):
            await show(it, await cho_screen(game, user, guild_id, None, vals["q"] or None, 0))
        await interaction.response.send_modal(FormModal(game, "Tìm vật phẩm", [("q", "Tên vật phẩm (để trống = tất cả)", None, query, False, False)], submit))

    async def hist(interaction):
        h = await game.economy.history(user.id)
        await show(interaction, await cho_screen(game, user, guild_id, [f"{fmt_ts(x['ts'])} {x['kind']} {json.dumps(x['data'], ensure_ascii=False)[:80]}" for x in h]
                                                 or ["Chưa có giao dịch"], query, page))

    async def prev(interaction):
        await show(interaction, await cho_screen(game, user, guild_id, None, query, page - 1))

    async def nxt(interaction):
        await show(interaction, await cho_screen(game, user, guild_id, None, query, page + 1))

    v.button("Đăng bán", sell, emoji="🏷️", style=discord.ButtonStyle.success, row=2)
    v.button("Tìm kiếm", search, emoji="🔍", row=2)
    v.button("Lịch sử", hist, emoji="📜", row=2)
    v.button("Trang trước", prev, emoji="◀️", disabled=page == 0, row=3)
    v.button("Trang sau", nxt, emoji="▶️", disabled=len(rows) < 15, row=3)
    return Screen(e, v)


# ====================================================================== GIAO DỊCH TRỰC TIẾP
class TradeOffer(discord.ui.View):
    """Lời mời giao dịch trực tiếp — người nhận xác nhận, người gửi có thể hủy."""

    def __init__(self, game, offer: dict):
        super().__init__(timeout=300)
        self.game, self.offer = game, offer
        self.message: discord.Message | None = None

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id not in (self.offer["from"], self.offer["to"]):
            await interaction.response.send_message("Giao dịch này không liên quan đến đạo hữu.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Chấp nhận", emoji="🤝", style=discord.ButtonStyle.success)
    async def accept(self, interaction, _b):
        try:
            msg = await self.game.economy.accept_trade(self.offer["id"], interaction.user.id)
        except GameError as e:
            await reply_error(interaction, self.game, e)
            return
        self.stop()
        await interaction.response.edit_message(embed=embed(self.game, "Giao dịch hoàn tất", "status.success", desc=msg), view=None)

    @discord.ui.button(label="Hủy / Từ chối", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction, _b):
        self.game.economy.decline_trade(self.offer["id"], interaction.user.id)
        self.stop()
        await interaction.response.edit_message(embed=embed(self.game, "Giao dịch đã hủy", "status.failed", color=COLOR_ERR), view=None)

    async def on_timeout(self):
        self.game.economy.pending_trades.pop(self.offer["id"], None)
        if self.message:
            try:
                await self.message.edit(view=None, content="Lời mời giao dịch đã hết hạn.")
            except discord.HTTPException:
                pass


async def trade_offer(game, a, b, item: str, qty: int, price: int, currency: str) -> tuple[discord.Embed, TradeOffer]:
    offer = await game.economy.propose_trade(a.id, b.id, item, qty, price, currency)
    reg = game.reg
    e = embed(game, "Lời mời giao dịch", "ui.trade",
              desc=f"{b.mention}, **{a.display_name}** đề nghị trao **{reg.items[offer['item']]['name']}** ×{offer['qty']}"
                   + (f" (`{offer['instance']}`)" if offer["instance"] else "") +
                   f" đổi lấy **{bignum.fmt(offer['price'])} {reg.currencies[offer['currency']]['name']}** (phí 2% bên bán chịu).")
    return e, TradeOffer(game, offer)


# ====================================================================== NHIỆM VỤ
QUEST_CATS = {"tan_thu": "Tân thủ", "hang_ngay": "Hằng ngày", "hang_tuan": "Hằng tuần", "hang_thang": "Hằng tháng", "cot_truyen": "Cốt truyện",
              "nghe_nghiep": "Nghề nghiệp", "tong_mon": "Tông môn", "npc": "NPC", "dai_dao": "Đại đạo", "noi_canh": "Nội cảnh",
              "the_gioi": "Thế giới", "van_dao": "Vạn đạo", "an": "Thành tựu ẩn"}


@screen("nhiemvu")
async def nhiemvu_screen(game, user, guild_id, category: str | None = None, note=None) -> Screen:
    await game.players.require(user.id)
    board = await game.quests.board(user.id, category)
    cats = sorted({q["category"] for q in game.reg.quests.values()})
    e = embed(game, "Nhiệm Vụ" + (f" · {QUEST_CATS.get(category, category)}" if category else ""), "ui.quest",
              desc="Tiến độ tự động cập nhật theo hoạt động — không cần lệnh đồng bộ.")
    note_field(e, note)
    rows = []
    for q in board[:20]:
        qd = q["quest"]
        prog = " · ".join(f"{p}/{o['count']}" for p, o in zip(q["progress"], qd["objectives"]))
        icon = {"active": "🔸", "completed": "🎁", "claimed": "✅"}[q["status"]]
        rows.append(f"{icon} **{qd['name']}** [{QUEST_CATS.get(qd['category'], qd['category'])}] — {prog}")
    add_field(e, "Danh sách", lines_block(rows, 1020) or "Không có nhiệm vụ")
    v = OwnedView(game, user.id, refresh=lambda: nhiemvu_screen(game, user, guild_id, category))

    async def cat(interaction, values):
        await show(interaction, await nhiemvu_screen(game, user, guild_id, None if values[0] == "_all" else values[0]))

    v.select("Phân loại…", [discord.SelectOption(label="Tất cả", value="_all", default=category is None)] +
             [discord.SelectOption(label=QUEST_CATS.get(c, c), value=c, default=c == category) for c in cats][:24], cat, row=0)

    async def claim(interaction, values):
        await show(interaction, await nhiemvu_screen(game, user, guild_id, category, await game.quests.claim(user.id, values[0])))

    v.select("Nhận thưởng…", [discord.SelectOption(label=q["quest"]["name"][:100], value=q["quest"]["id"]) for q in board if q["status"] == "completed"][:25],
             claim, row=1)

    async def claim_all(interaction):
        lines = await game.quests.claim_all(user.id)
        await show(interaction, await nhiemvu_screen(game, user, guild_id, category, lines or ["Không có nhiệm vụ nào chờ nhận thưởng."]))

    async def ach(interaction):
        await show(interaction, await thanhtuu_screen(game, user, guild_id))

    v.button("Nhận tất cả", claim_all, emoji="🎁", style=discord.ButtonStyle.success, row=2)
    v.button("Thành tựu", ach, emoji="🏆", row=2)
    return Screen(e, v)


@screen("thanhtuu")
async def thanhtuu_screen(game, user, guild_id) -> Screen:
    await game.players.require(user.id)
    items, got = await game.quests.achievements(user.id)
    pages = []
    for i in range(0, len(items), 12):
        e = embed(game, f"Thành Tựu ({len(got)}/{len(game.reg.achievements)})", "ui.achievement")
        rows = [f"{'🏆' if a['done'] else '▫️'} **{a['def']['name']}** — {min(a['progress'], a['def']['count'])}/{a['def']['count']}"
                + (" *(ẩn)*" if a["def"]["hidden"] else "") for a in items[i:i + 12]]
        e.description = "\n".join(rows)
        pages.append(e)
    v = Paginator(game, user.id, pages)
    return Screen(v.current, v)


# ====================================================================== PHÚC LỢI
@screen("phucloi")
async def phucloi_screen(game, user, guild_id, note=None) -> Screen:
    await game.players.require(user.id)
    st = await game.welfare.status(user.id)
    reg = game.reg
    ck = st["checkin"]
    e = embed(game, "Phúc Lợi", "ui.welfare", desc="Quà đăng nhập, tân thủ, mốc cảnh giới, cộng đồng, sự kiện. "
                                                   "Mọi phần thưởng (giftcode, đền bù, nhiệm vụ, thư) dùng chung Reward Service.")
    note_field(e, note)
    add_field(e, "Điểm danh", f"{'✅ Đã điểm danh hôm nay' if st['checked_today'] else '🔸 Chưa điểm danh'}\n"
                              f"Chuỗi {ck['streak'] if ck else 0} ngày · tổng {ck['total'] if ck else 0}", True)
    add_field(e, "Quà tân thủ", "✅ Đã nhận" if st["newbie_claimed"] else "🎁 Có thể nhận (1 lần/tài khoản)", True)
    add_field(e, "Mốc cảnh giới", "\n".join(f"{'✅' if m['claimed'] else ('🎁' if m['reached'] else '🔒')} {reg.realm(m['realm'])['name']}"
                                            for m in st["milestones"]))
    c = st["community"]
    add_field(e, "Quà cộng đồng", f"{bar(c['progress'], c['goal'])} {c['progress']}/{c['goal']} (vòng {c['round']})" + ("\n🎁 Có thể nhận" if c["claimable"] else ""))
    ex = reg.rewards_config["welfare"]["event_exchange"]
    add_field(e, "Đổi quà sự kiện", f"{reg.items[ex['item']]['name']}: {st['event_item']}/{ex['qty']}", True)
    v = OwnedView(game, user.id, refresh=lambda: phucloi_screen(game, user, guild_id))

    def mk(fn, fmt=None):
        async def cb(interaction):
            res = await fn()
            await show(interaction, await phucloi_screen(game, user, guild_id, fmt(res) if fmt else res))
        return cb

    v.button("Điểm danh", mk(lambda: game.welfare.checkin(user.id), lambda r: [f"Chuỗi {r['streak']} ngày"] + r["lines"]), emoji="📅",
             style=discord.ButtonStyle.success, disabled=st["checked_today"], row=0)
    v.button("Quà tân thủ", mk(lambda: game.welfare.claim_newbie(user.id)), emoji="🎁", disabled=st["newbie_claimed"], row=0)
    v.button("Quà cộng đồng", mk(lambda: game.welfare.claim_community(user.id)), emoji="🌏", disabled=not c["claimable"], row=0)
    v.button("Đổi quà sự kiện", mk(lambda: game.welfare.exchange_event(user.id)), emoji="🎆", disabled=st["event_item"] < ex["qty"], row=0)

    async def milestone(interaction, values):
        await show(interaction, await phucloi_screen(game, user, guild_id, await game.welfare.claim_milestone(user.id, int(values[0]))))

    v.select("Nhận quà mốc cảnh giới…", [discord.SelectOption(label=reg.realm(m["realm"])["name"], value=str(m["realm"]))
                                         for m in st["milestones"] if m["reached"] and not m["claimed"]], milestone, row=1)

    async def mail(interaction):
        await show(interaction, await thu_screen(game, user, guild_id))

    async def hist(interaction):
        h = await game.welfare.history(user.id)
        await show(interaction, await phucloi_screen(game, user, guild_id, [f"{fmt_ts(x['ts'])} {x['source']}: " +
                                                                            ", ".join(game.rewards.describe(x["rewards"]))[:120] for x in h] or ["Chưa có"]))

    v.button("Thư tín", mail, emoji="✉️", row=2)
    v.button("Lịch sử nhận thưởng", hist, emoji="📜", row=2)
    return Screen(e, v)


# ====================================================================== THƯ
@screen("thu")
async def thu_screen(game, user, guild_id, note=None, selected: int | None = None, archived: bool = False) -> Screen:
    await game.players.require(user.id)
    inbox = await game.mail.inbox(user.id, guild_id, include_archived=archived)
    e = embed(game, "Thư Tín" + (" · lưu trữ" if archived else ""), "ui.mail", desc=f"{len(inbox)} thư")
    note_field(e, note)
    add_field(e, "Hộp thư", lines_block([f"{'📭' if m['claimed_at'] or not m['attachments'] else '📬'}{'🗄️' if m['archived'] else ''} `#{m['mail_id']}` "
                                         f"**{m['title']}** — {m['sender']} · {fmt_ts(m['created_at'])}" for m in inbox[:20]], 1020) or "Trống")
    v = OwnedView(game, user.id, refresh=lambda: thu_screen(game, user, guild_id, None, selected, archived))
    if selected:
        m = await game.mail.read(user.id, selected, guild_id)
        add_field(e, f"#{m['mail_id']} · {m['title']}", m["body"][:800] + ("\n\n**Đính kèm:** " + ", ".join(game.rewards.describe(m["attachments"]))
                                                                           if m["attachments"] else ""))

        async def claim(interaction):
            await show(interaction, await thu_screen(game, user, guild_id, await game.mail.claim(user.id, selected, guild_id), selected, archived))

        async def arch(interaction):
            await game.mail.archive(user.id, selected, guild_id)
            await show(interaction, await thu_screen(game, user, guild_id, "Đã lưu trữ thư.", None, archived))

        v.button("Nhận đính kèm", claim, emoji="🎁", style=discord.ButtonStyle.success, row=1)
        v.button("Lưu trữ", arch, emoji="🗄️", row=1)

    async def pick(interaction, values):
        await show(interaction, await thu_screen(game, user, guild_id, None, int(values[0]), archived))

    v.select("Đọc thư…", [discord.SelectOption(label=f"#{m['mail_id']} {m['title']}"[:100], value=str(m["mail_id"])) for m in inbox[:25]], pick, row=0)

    async def claim_all(interaction):
        n, lines = await game.mail.claim_all(user.id, guild_id)
        await show(interaction, await thu_screen(game, user, guild_id, [f"Đã nhận {n} thư"] + lines, None, archived))

    async def toggle(interaction):
        await show(interaction, await thu_screen(game, user, guild_id, None, None, not archived))

    v.button("Nhận tất cả", claim_all, emoji="📥", style=discord.ButtonStyle.success, row=2)
    v.button("Hộp thư" if archived else "Xem lưu trữ", toggle, emoji="🗄️", row=2)
    return Screen(e, v)


# ====================================================================== LUÂN HỒI
@screen("luanhoi")
async def luanhoi_screen(game, user, guild_id) -> Screen:
    pv = await game.reincarnation.preview(user.id)
    reg = game.reg
    k = pv["keep"]
    e = embed(game, "Luân Hồi Chuyển Thế", "ui.reincarnation", color=0x6A1B9A,
              desc="Tự nguyện kết thúc kiếp này và bắt đầu kiếp tu luyện mới. Hồ sơ kiếp trước được lưu vĩnh viễn. "
                   "Quà tân thủ tính theo **tài khoản**, luân hồi không nhận lại.")
    add_field(e, "Đạo quả kiếp này", f"+{pv['dao_qua']} (tổng {pv['total_dao_qua']}) — tăng hiệu suất tu luyện kiếp sau")
    add_field(e, "Được giữ lại", f"• {k['titles']} danh hiệu · {k['achievements']} thành tựu (lịch sử)\n• Danh vọng {bignum.fmt(k['danh_vong'])} · "
                                 f"Kỷ Nguyên Ấn {bignum.fmt(k['ky_nguyen_an'])}\n• Nhân quả {k['karma']}\n"
                                 f"• Pháp bảo kế thừa: {reg.items[k['artifact']['item_id']]['name'] if k['artifact'] else '— (đánh dấu ♾️ trong ?phapbao)'}\n"
                                 f"• Ký ức công pháp: {(game.techniques.get_def(k['technique']) or {'name': '—'})['name'] if k['technique'] else '—'}")
    add_field(e, "Bị mất", "Cảnh giới, tu vi, túi đồ, tiền tệ khác, linh thú, nội cảnh, nghề nghiệp, chức vị tông môn.")
    if pv["blockers"]:
        add_field(e, "⛔ Chưa thể luân hồi", "\n".join(pv["blockers"]))
    lives = await game.reincarnation.past_lives(user.id)
    if lives:
        add_field(e, "Các kiếp trước", "\n".join(f"• Kiếp {l['life_no']}: {l['dao_hieu']} — đạo quả {l['dao_qua']}" for l in lives[:5]))
    v = OwnedView(game, user.id, refresh=lambda: luanhoi_screen(game, user, guild_id))

    async def confirm(interaction):
        async def submit(it, vals):
            if vals["confirm"].strip().upper() != "LUAN HOI":
                raise GameError("Chuỗi xác nhận không đúng, đã hủy luân hồi.")
            res = await game.reincarnation.execute(user.id)
            await show(it, Screen(embed(game, "Luân hồi hoàn tất", "status.success",
                                        desc=f"Kiếp **{res.get('life_no', '?')}** khép lại với {res.get('dao_qua', 0)} đạo quả.\n"
                                             "Dùng `?nhapdao` để bắt đầu kiếp mới, các thứ được giữ lại sẽ tự kế thừa."), None))
        await interaction.response.send_modal(FormModal(game, "Xác nhận luân hồi", [("confirm", "Gõ LUAN HOI để xác nhận", "LUAN HOI", None, True, False)], submit))

    v.button("Luân hồi", confirm, emoji="♻️", style=discord.ButtonStyle.danger, disabled=bool(pv["blockers"]), row=0)
    return Screen(e, v)
