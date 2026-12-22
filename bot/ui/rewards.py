"""Màn hình Giftcode (modal nhập mã), Đền bù, Kho đền bù cũ (tabs + phân trang), Lịch sử đền bù."""
from __future__ import annotations

import json

import discord

from ..core.errors import GameError
from ..services.compensation import STATUS_TABS
from .common import COLOR_OK, FormModal, OwnedView, Screen, add_field, embed, lines_block, show
from .registry import screen
from .screens import fmt_date, fmt_ts

PER_PAGE = 5


# ====================================================================== GIFTCODE
def giftcode_result_embed(game, res: dict) -> discord.Embed:
    e = embed(game, f"Nhận quà: {res['name']}", "ui.giftcode", color=COLOR_OK,
              desc=f"Mã **{res['code']}** hợp lệ. {res.get('description') or ''}")
    add_field(e, "Phần thưởng", lines_block(res["lines"], 1020))
    return e


def code_modal(game, guild_id) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        res = await game.giftcodes.redeem(interaction.user.id, vals["code"], interaction.guild_id or guild_id)
        await interaction.response.send_message(embed=giftcode_result_embed(game, res))
    return FormModal(game, "Nhập Giftcode", [("code", "Mã quà tặng", "VD: THAISOV1 (không phân biệt hoa thường, khoảng trắng)", None, True, False)],
                     submit)


@screen("code")
async def code_screen(game, user, guild_id) -> Screen:
    await game.players.require(user.id)
    e = embed(game, "Nhập Giftcode", "ui.giftcode", desc="Bấm **Nhập mã** để mở hộp nhập. Mã được tự chuẩn hóa chữ hoa/thường và khoảng trắng.\n"
                                                         "Hoặc dùng `?code <mã>` · `?giftcode <mã>` · `/giftcode`.")
    rows = await game.db.fetchall("SELECT g.code, g.name, r.ts FROM giftcode_redemptions r JOIN giftcodes g ON g.code_id=r.code_id "
                                  "WHERE r.player_id=? ORDER BY r.id DESC LIMIT 10", (user.id,))
    add_field(e, "Đã sử dụng gần đây", "\n".join(f"• **{r[0]}** — {r[1]} · {fmt_ts(r[2])}" for r in rows) or "—")
    v = OwnedView(game, user.id)

    async def open_modal(interaction):
        await interaction.response.send_modal(code_modal(game, guild_id))

    v.button("Nhập mã", open_modal, emoji=game.emoji.partial("ui.giftcode"), style=discord.ButtonStyle.success, row=0)
    return Screen(e, v)


# ====================================================================== ĐỀN BÙ
def package_detail(game, p: dict) -> str:
    rewards = json.loads(p["rewards"]) if isinstance(p["rewards"], str) else p["rewards"]
    desc_rw = []
    for rw in rewards:
        if rw.get("type") == "legacy":
            desc_rw.append(f"(vật phẩm cũ `{rw['old_key']}` ×{rw['qty']} — quy đổi theo bảng ánh xạ)")
        else:
            desc_rw.append(game.rewards.describe_one(rw))
    kind = game.reg.rewards_config["compensation_kinds"].get(p["kind"], p["kind"]) if isinstance(game.reg.rewards_config["compensation_kinds"], dict) else p["kind"]
    cond = []
    if p["min_realm"]:
        cond.append(f"cảnh giới ≥ {game.reg.realm(p['min_realm'])['name']}")
    cond.append({"all": "toàn máy chủ", "guild": "máy chủ chỉ định", "personal": "cá nhân", "cross": "liên máy chủ"}.get(p["scope"], p["scope"]))
    cond.append("cho phép người mới (hồi tố)" if p["retroactive"] else "chỉ người nhập đạo trước sự cố")
    if p["expires_at"]:
        cond.append(f"hạn {fmt_ts(p['expires_at'])}")
    if p["permanent"]:
        cond.append("vĩnh viễn")
    incident = ""
    if p["incident_start"]:
        incident = f"\nSự cố: {fmt_ts(p['incident_start'])} → {fmt_ts(p['incident_end'] or p['incident_start'])}"
    return (f"Loại: {kind} · phiên bản {p['version']} · phát hành {fmt_date(p['released_at'] or p['created_at'])}{incident}\n"
            f"Nguyên nhân: {p['reason'] or '—'}\nĐiều kiện: {', '.join(cond)}\nPhần thưởng: " + ", ".join(desc_rw))


async def comp_screen(game, user, guild_id, *, legacy: bool, tab: str = "unclaimed", page: int = 0, selected: str | None = None,
                      note=None) -> Screen:
    await game.players.require(user.id)
    tabs = await game.compensation.player_view(user.id, guild_id, legacy_only=legacy, current_only=not legacy)
    pkgs = tabs[tab]
    pages = max(1, (len(pkgs) + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, pages - 1))
    chunk = pkgs[page * PER_PAGE:(page + 1) * PER_PAGE]
    title = "Kho Đền Bù Cũ" if legacy else "Đền Bù Máy Chủ"
    e = embed(game, f"{title} · {STATUS_TABS[tab]}", "ui.legacy_reward" if legacy else "ui.compensation",
              desc=" · ".join(f"{STATUS_TABS[k]}: **{len(v_)}**" for k, v_ in tabs.items()) + f"\nTrang {page + 1}/{pages}")
    if note:
        add_field(e, "Kết quả", lines_block(note if isinstance(note, list) else [note], 1000))
    for p in chunk:
        add_field(e, f"{'🎁' if p['_status'] == 'unclaimed' else '•'} {p['name']} (`{p['package_id']}`)",
                  package_detail(game, p) if p["package_id"] == selected else
                  f"Phiên bản {p['version']} · {fmt_date(p['released_at'] or p['created_at'])} · {STATUS_TABS[p['_status']]}")
    if not chunk:
        add_field(e, "Trống", "Không có gói nào trong mục này.")
    v = OwnedView(game, user.id, refresh=lambda: comp_screen(game, user, guild_id, legacy=legacy, tab=tab, page=page, selected=selected))

    def go(**kw):
        params = {"legacy": legacy, "tab": tab, "page": page, "selected": selected} | kw
        return comp_screen(game, user, guild_id, **params)

    async def pick_tab(interaction, values):
        await show(interaction, await go(tab=values[0], page=0, selected=None))

    v.select("Mục…", [discord.SelectOption(label=f"{n} ({len(tabs[k])})", value=k, default=k == tab) for k, n in STATUS_TABS.items()], pick_tab, row=0)

    async def pick(interaction, values):
        await show(interaction, await go(selected=values[0]))

    v.select("Xem chi tiết gói…", [discord.SelectOption(label=p["name"][:100], value=p["package_id"], default=p["package_id"] == selected)
                                   for p in chunk], pick, row=1)
    sel = next((p for p in pkgs if p["package_id"] == selected), None)

    async def claim_one(interaction):
        if not sel:
            raise GameError("Hãy chọn một gói trong danh sách trước.")
        res = await game.compensation.claim(user.id, sel["package_id"], interaction.guild_id)
        await show(interaction, await go(note=[f"Nhận **{res['package']['name']}**:"] + res["lines"], selected=None))

    async def claim_all(interaction):
        await interaction.response.defer()
        done, errors = await game.compensation.claim_all(user.id, interaction.guild_id, legacy_only=legacy, current_only=not legacy)
        lines = [f"Đã nhận {len(done)} gói."] + [f"✅ {d['package']['name']}: " + ", ".join(d["lines"])[:200] for d in done] + \
                [f"⚠️ {err}" for err in errors]
        await show(interaction, await go(note=lines, selected=None, tab="claimed" if done else tab, page=0))

    async def history(interaction):
        await show(interaction, await lichsudenbu_screen(game, user, guild_id))

    async def prev(interaction):
        await show(interaction, await go(page=page - 1, selected=None))

    async def nxt(interaction):
        await show(interaction, await go(page=page + 1, selected=None))

    v.button("Nhận gói này", claim_one, emoji="🎁", style=discord.ButtonStyle.success,
             disabled=not (sel and sel["_status"] == "unclaimed"), row=2)
    v.button("Nhận tất cả gói hợp lệ", claim_all, emoji="📥", style=discord.ButtonStyle.success, disabled=not tabs["unclaimed"], row=2)
    v.button("Xem lịch sử", history, emoji="📜", row=2)
    v.button("Trang trước", prev, emoji="◀️", disabled=page == 0, row=3)
    v.button("Trang sau", nxt, emoji="▶️", disabled=page >= pages - 1, row=3)

    async def expiry(interaction):
        await show(interaction, await hethan_screen(game, user, guild_id))

    v.button("Hết hạn", expiry, emoji=game.emoji.partial("btn.hourglass"), style=discord.ButtonStyle.secondary, row=3)
    return Screen(e, v)


@screen("denbu")
async def denbu_screen(game, user, guild_id) -> Screen:
    return await comp_screen(game, user, guild_id, legacy=False)


@screen("denbucu")
async def denbucu_screen(game, user, guild_id) -> Screen:
    return await comp_screen(game, user, guild_id, legacy=True)


@screen("lichsudenbu")
async def lichsudenbu_screen(game, user, guild_id) -> Screen:
    await game.players.require(user.id)
    rows = await game.compensation.my_history(user.id)
    src = {"live": "nhận trực tiếp", "legacy_import": "nhận ở phiên bản cũ (nhập dữ liệu)"}
    e = embed(game, "Lịch Sử Nhận Đền Bù", "ui.compensation",
              desc=lines_block([f"• **{r['name']}** (v{r['version']}) — {fmt_ts(r['claimed_at'])} · {src.get(r['source'], r['source'])}" for r in rows], 3800)
              if rows else "Chưa nhận gói đền bù nào.")
    v = OwnedView(game, user.id, refresh=lambda: lichsudenbu_screen(game, user, guild_id))

    async def cur(interaction):
        await show(interaction, await denbu_screen(game, user, guild_id))

    async def old(interaction):
        await show(interaction, await denbucu_screen(game, user, guild_id))

    v.button("Đền bù", cur, emoji=game.emoji.partial("ui.compensation"), row=0)
    v.button("Đền bù cũ", old, emoji=game.emoji.partial("ui.legacy_reward"), row=0)
    return Screen(e, v)


# ====================================================================== HẾT HẠN
BUFF_NAMES = {"cultivation_speed": "Hiệu suất tu luyện", "array": "Trận pháp tụ linh"}


@screen("hethan")
async def hethan_screen(game, user, guild_id) -> Screen:
    """Tổng hợp mục đã hết hạn và sắp hết hạn (7 ngày): gói đền bù, thư có quà, hiệu ứng tăng ích."""
    await game.players.require(user.id)
    ov = await game.compensation.expiry_overview(user.id, guild_id)
    e = embed(game, "Hết Hạn & Sắp Hết Hạn", "btn.hourglass",
              desc="Gói đền bù và thư có quà **sắp hết hạn** trong 7 ngày cần nhận sớm. Mục **đã hết hạn** không nhận được nữa "
                   "(trừ khi quản trị viên mở lại).")

    def rel(ts):
        return f"<t:{int(ts)}:R>"

    soon = [f"🎁 **{p['name']}** (đền bù) — hết hạn {rel(p['expires_at'])}" for p in ov["comp_soon"]] + \
           [f"✉️ **{m['title']}** (thư có quà) — hết hạn {rel(m['expires_at'])}" for m in ov["mail_soon"]]
    add_field(e, f"⏳ Sắp hết hạn ({len(soon)})", lines_block(soon, 1000) if soon else "Không có mục nào sắp hết hạn.")
    buffs = [f"• {BUFF_NAMES.get(b['buff_key'], b['buff_key'])} +{b['pct']}% — còn tới {rel(b['expires_at'])}" for b in ov["buffs"]]
    add_field(e, f"✨ Hiệu ứng đang có ({len(buffs)})", lines_block(buffs, 1000) if buffs else "Không có hiệu ứng tăng ích nào.")
    gone = [f"• **{p['name']}** (đền bù, v{p['version']}) — hết hạn {fmt_ts(p['expires_at'])}" for p in ov["comp_expired"]] + \
           [f"• **{m['title']}** (thư) — hết hạn {fmt_ts(m['expires_at'])}" for m in ov["mail_expired"]]
    add_field(e, f"⛔ Đã hết hạn ({len(gone)})", lines_block(gone, 1000) if gone else "Không có mục nào đã hết hạn.")
    v = OwnedView(game, user.id, refresh=lambda: hethan_screen(game, user, guild_id))

    async def cur(interaction):
        await show(interaction, await denbu_screen(game, user, guild_id))

    async def old(interaction):
        await show(interaction, await denbucu_screen(game, user, guild_id))

    async def mail(interaction):
        from .registry import SCREENS
        await show(interaction, await SCREENS["thu"](game, user, guild_id))

    v.button("Đền bù", cur, emoji=game.emoji.partial("ui.compensation"), row=0)
    v.button("Đền bù cũ", old, emoji=game.emoji.partial("ui.legacy_reward"), row=0)
    v.button("Thư tín", mail, emoji=game.emoji.partial("ui.mail"), row=0)
    return Screen(e, v)
