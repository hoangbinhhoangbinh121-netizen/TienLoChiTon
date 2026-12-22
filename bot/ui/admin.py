"""Giao diện quản trị: phân tích phần thưởng/tùy chọn từ Modal, xem trước, bản nháp → xác nhận phát hành."""
from __future__ import annotations

import json

import discord

from ..core import bignum
from ..core.clock import now
from ..core.errors import GameError, PermissionDenied
from ..core.text import normalize
from .common import COLOR_OK, FormModal, OwnedView, Screen, add_field, embed, lines_block, show
from .rewards import package_detail
from .screens import fmt_ts

REWARD_HELP = ("Mỗi dòng một phần thưởng:\n`linh_thach 50000` · `tu_linh_dan 30` (id/tên vật phẩm) · `title khai_gioi_gia` · "
               "`buff cultivation_speed 25 72` (phần trăm, số giờ) · hoặc mảng JSON.")


def is_super_admin(game, user_id: int) -> bool:
    return user_id in game.config.admin_ids


def require_super(game, user_id: int) -> None:
    if not is_super_admin(game, user_id):
        raise PermissionDenied("Chỉ quản trị viên trong ADMIN_IDS mới có quyền thao tác này.")


def parse_rewards(game, text: str) -> list[dict]:
    text = (text or "").strip()
    if not text:
        raise GameError("Chưa nhập phần thưởng.")
    if text.startswith("["):
        try:
            rewards = json.loads(text)
        except ValueError as e:
            raise GameError(f"JSON không hợp lệ: {e}") from None
    else:
        rewards = []
        for raw in text.splitlines():
            parts = raw.strip().split()
            if not parts:
                continue
            head = parts[0].lower()
            if head == "title" and len(parts) == 2:
                rewards.append({"type": "title", "key": parts[1]})
            elif head == "buff" and len(parts) == 4:
                rewards.append({"type": "buff", "key": parts[1], "pct": int(parts[2]), "hours": int(parts[3])})
            elif len(parts) >= 2 and parts[-1].replace(".", "").isdigit():
                key, amount = " ".join(parts[:-1]), parts[-1].replace(".", "")
                if key in game.reg.currencies:
                    rewards.append({"type": "currency", "key": key, "amount": amount})
                else:
                    it = game.reg.items.get(key) or game.reg.find_item(key)
                    if not it:
                        raise GameError(f"Không tìm thấy vật phẩm/tiền tệ: {key}")
                    rewards.append({"type": "item", "key": it["id"], "qty": int(amount)})
            else:
                raise GameError(f"Dòng không hợp lệ: `{raw}`\n{REWARD_HELP}")
    errs = game.rewards.validate(rewards, "admin")
    if errs:
        raise GameError("Phần thưởng lỗi: " + "; ".join(errs[:4]))
    return rewards


def parse_options(text: str) -> dict[str, str]:
    """`khoa=giatri; khoa2=giatri2` → dict."""
    out = {}
    for part in (text or "").replace("\n", ";").split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[normalize(k).replace(" ", "_")] = v.strip()
    return out


def opt_int(opts: dict, key: str, default: int = 0) -> int:
    v = opts.get(key)
    if v in (None, ""):
        return default
    try:
        return int(v)
    except ValueError:
        raise GameError(f"Tùy chọn `{key}` phải là số nguyên.") from None


# ====================================================================== GIFTCODE
async def code_detail_screen(game, user, code: str, note: str | None = None) -> Screen:
    st = await game.giftcodes.stats(code)
    g = st["code"]
    kinds = game.reg.rewards_config["code_kinds"]
    e = embed(game, f"Giftcode {g['code']} · {g['name']}", "ui.giftcode", desc=(note + "\n" if note else "") + (g["description"] or ""))
    add_field(e, "Phần thưởng", lines_block(game.rewards.describe(json.loads(g["rewards"])), 1000))
    add_field(e, "Thông tin", f"ID {g['code_id']} · loại {kinds.get(g['kind'], g['kind'])} · trạng thái **{g['status']}** · phiên bản {g['version']}\n"
                              f"Bắt đầu {fmt_ts(g['start_ts'])} · hết hạn {fmt_ts(g['end_ts']) if g['end_ts'] else 'vĩnh viễn'}\n"
                              f"Lượt dùng {g['used_count']}/{g['total_limit'] or '∞'} · mỗi tài khoản {g['per_user_limit']} · "
                              f"cảnh giới ≥ {game.reg.realm(g['min_realm'])['name']}\n"
                              f"Máy chủ: {g['guild_id'] or 'mọi máy chủ'} · cá nhân: {g['target_user'] or '—'} · người tạo `{g['created_by']}`")
    add_field(e, "Thống kê", f"{st['unique_users']} người đã nhận\n" + "\n".join(f"• `{r['player_id']}` {fmt_ts(r['ts'])}" for r in st["recent"]))
    v = OwnedView(game, user.id, back=False, refresh=lambda: code_detail_screen(game, user, code))
    if g["status"] in ("draft", "disabled"):
        async def activate(interaction):
            require_super(game, interaction.user.id)
            await game.giftcodes.edit(interaction.user.id, code, status="active")
            await show(interaction, await code_detail_screen(game, user, code, "✅ Đã kích hoạt (phát hành)."))
        v.button("Xác nhận phát hành", activate, emoji="✅", style=discord.ButtonStyle.success)
    if g["status"] == "active":
        async def disable(interaction):
            require_super(game, interaction.user.id)
            await game.giftcodes.disable(interaction.user.id, code)
            await show(interaction, await code_detail_screen(game, user, code, "⛔ Đã vô hiệu hóa."))
        v.button("Vô hiệu hóa", disable, emoji="⛔", style=discord.ButtonStyle.danger)
    return Screen(e, v)


def code_create_modal(game, prefill: str | None = None) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        require_super(game, interaction.user.id)
        rewards = parse_rewards(game, vals["rewards"])
        o = parse_options(vals["opts"])
        hours = opt_int(o, "hours")
        start = now() + opt_int(o, "start_in_hours") * 3600
        await game.giftcodes.create(
            interaction.user.id, vals["code"], vals["name"], rewards, kind=vals["kind"] or "su_kien", description=o.get("desc", ""),
            start_ts=start if opt_int(o, "start_in_hours") else 0, end_ts=(start + hours * 3600) if hours else 0,
            total_limit=opt_int(o, "total"), per_user_limit=opt_int(o, "per_user", 1), min_realm=opt_int(o, "min_realm"),
            guild_id=opt_int(o, "guild") or None, target_user=opt_int(o, "user") or None, status=o.get("status", "draft"))
        scr = await code_detail_screen(game, interaction.user, vals["code"], "📝 Đã tạo (mặc định là **bản nháp** — kiểm tra rồi bấm Xác nhận phát hành).")
        await interaction.response.send_message(embed=scr.embed, view=scr.view, ephemeral=True)

    kinds = ", ".join(game.reg.rewards_config["code_kinds"])
    return FormModal(game, "Tạo giftcode", [
        ("code", "Mã (chữ + số)", "VD: SUKIEN2027", prefill, True, False),
        ("name", "Tên gói quà", None, None, True, False),
        ("kind", "Loại code", kinds[:100], "su_kien", True, False),
        ("rewards", "Phần thưởng (mỗi dòng 1 mục)", "linh_thach 50000\ntu_linh_dan 10", None, True, True),
        ("opts", "Tùy chọn key=value; …", "total=0;per_user=1;min_realm=0;hours=0;guild=0;user=0;status=draft;desc=", None, False, True),
    ], submit)


async def code_list_embed(game, status: str | None) -> discord.Embed:
    rows = await game.giftcodes.list(status)
    e = embed(game, "Danh sách giftcode" + (f" · {status}" if status else ""), "ui.giftcode")
    e.description = lines_block([f"`{g['code']}` **{g['name']}** — {g['status']} · {g['used_count']}/{g['total_limit'] or '∞'} · "
                                 f"hạn {fmt_ts(g['end_ts']) if g['end_ts'] else '∞'}" for g in rows]) or "Trống"
    return e


# ====================================================================== ĐỀN BÙ
async def comp_detail_screen(game, user, pkg_id: str, note: str | None = None) -> Screen:
    h = await game.compensation.history(pkg_id)
    p = h["package"]
    e = embed(game, f"Gói đền bù · {p['name']}", "ui.compensation", desc=(note + "\n" if note else "") + f"`{p['package_id']}` · trạng thái **{p['status']}**"
              + (" · legacy" if p["legacy"] else ""))
    add_field(e, "Chi tiết (xem trước)", package_detail(game, p))
    add_field(e, "Lịch sử nhận", f"Tổng {h['total']} · " + ", ".join(f"{k}: {v}" for k, v in h["by_source"].items()) + "\n" +
              "\n".join(f"• `{c['player_id']}` {fmt_ts(c['claimed_at'])} ({c['source']})" for c in h["claims"][:10]))
    missing = await game.compensation.unmapped(game.db, json.loads(p["rewards"]))
    if missing:
        add_field(e, "⚠️ Chưa ánh xạ vật phẩm cũ", ", ".join(missing) + "\nDùng `/admin compensation map`.")
    v = OwnedView(game, user.id, back=False, refresh=lambda: comp_detail_screen(game, user, pkg_id))

    def act(label, emoji, style, fn, msg):
        async def cb(interaction):
            require_super(game, interaction.user.id)
            await fn(interaction.user.id)
            await show(interaction, await comp_detail_screen(game, user, pkg_id, msg))
        v.button(label, cb, emoji=emoji, style=style)

    if p["status"] == "draft":
        act("Xác nhận phát hành", "✅", discord.ButtonStyle.success, lambda a: game.compensation.publish(a, pkg_id), "✅ Đã phát hành.")
    if p["status"] == "published":
        act("Lưu trữ", "🗄️", discord.ButtonStyle.secondary, lambda a: game.compensation.archive(a, pkg_id), "🗄️ Đã lưu trữ (chuyển vào kho đền bù cũ).")
    if p["status"] == "archived":
        act("Mở lại", "♻️", discord.ButtonStyle.primary, lambda a: game.compensation.reopen(a, pkg_id), "♻️ Đã mở lại.")
    return Screen(e, v)


def comp_create_modal(game) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        require_super(game, interaction.user.id)
        o = parse_options(vals["opts"])
        tpl_ids = {t["id"] for t in game.reg.rewards_config["compensation_templates"]}
        raw = vals["rewards"].strip()
        template = raw if raw in tpl_ids else None
        rewards = None if template else parse_rewards(game, raw)
        players = [int(x) for x in o.get("players", "").replace(",", " ").split() if x.isdigit()]
        guilds = [int(x) for x in o.get("guilds", "").replace(",", " ").split() if x.isdigit()]
        inc_h = opt_int(o, "incident_hours_ago")
        exp_h = opt_int(o, "expires_hours")
        pkg = await game.compensation.create(
            interaction.user.id, name=vals["name"], kind=vals["kind"], rewards=rewards, template=template, reason=vals["reason"],
            incident_start=(now() - inc_h * 3600) if inc_h else None, incident_end=now() if inc_h else None,
            scope=o.get("scope", "all"), guild_ids=guilds, min_realm=opt_int(o, "min_realm"),
            retroactive=bool(opt_int(o, "retroactive")), permanent=bool(opt_int(o, "permanent")),
            expires_at=(now() + exp_h * 3600) if exp_h else 0, players=players)
        scr = await comp_detail_screen(game, interaction.user, pkg, "📝 Bản nháp đã tạo. Kiểm tra rồi bấm **Xác nhận phát hành**.")
        await interaction.response.send_message(embed=scr.embed, view=scr.view, ephemeral=True)

    return FormModal(game, "Tạo gói đền bù", [
        ("name", "Tên gói", None, None, True, False),
        ("kind", "Loại", ", ".join(game.reg.rewards_config["compensation_kinds"])[:100], "bao_tri", True, False),
        ("reason", "Nguyên nhân / mô tả sự cố", None, None, True, True),
        ("rewards", "Mẫu (bao_tri_lon/su_co_nghiem_trong) hoặc phần thưởng", "bao_tri_lon", None, True, True),
        ("opts", "Tùy chọn key=value; …", "scope=all;min_realm=0;retroactive=0;permanent=0;expires_hours=168;incident_hours_ago=0;players=;guilds=",
         None, False, True),
    ], submit)


async def comp_list_embed(game, status: str | None) -> discord.Embed:
    rows = await game.compensation.list_admin(status)
    e = embed(game, "Gói đền bù" + (f" · {status}" if status else ""), "ui.compensation")
    out = []
    for p in rows:
        n = await game.db.fetchval("SELECT COUNT(*) FROM compensation_claims WHERE package_id=?", (p["package_id"],), 0)
        out.append(f"`{p['package_id']}` **{p['name']}** — {p['status']}{' · legacy' if p['legacy'] else ''} · {n} đã nhận")
    e.description = lines_block(out) or "Trống"
    return e


async def reconcile_embed(game) -> discord.Embed:
    rows = await game.compensation.reconciliation()
    e = embed(game, "Danh sách cần đối soát", "ui.legacy_reward",
              desc="Bản ghi không đủ dữ liệu đáng tin cậy — **không tự suy đoán**. Xử lý: `/admin compensation reconcile id action` "
                   "(dismiss | mark_claimed) hoặc thêm ánh xạ.")
    add_field(e, "Đang mở", lines_block([f"#{r['id']} · gói `{r['package_id'] or '—'}` · người chơi `{r['player_ref'] or '—'}` — {r['reason']}" for r in rows], 1020)
              or "Không có")
    return e


async def audit_embed(game) -> discord.Embed:
    rows = await game.audit.recent(20)
    e = embed(game, "Nhật ký thao tác quản trị", "ui.settings")
    e.description = lines_block([f"{fmt_ts(r['ts'])} `{r['admin_id']}` **{r['action']}** {r['target'] or ''}" for r in rows]) or "Trống"
    return e


def mail_modal(game) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        require_super(game, interaction.user.id)
        att = parse_rewards(game, vals["att"]) if vals["att"].strip() else []
        o = parse_options(vals["opts"])
        rec = opt_int(o, "user") or None
        async with game.db.tx() as tx:
            mid = await game.mail.send(tx, recipient=rec, title=vals["title"], body=vals["body"], attachments=att,
                                       guild_id=interaction.guild_id if o.get("guild_only", "0") == "1" else None,
                                       expires_at=(now() + opt_int(o, "expires_hours") * 3600) if opt_int(o, "expires_hours") else 0,
                                       only_existing=o.get("only_existing", "0") == "1")
            await game.audit.log(tx, interaction.user.id, "mail.send", str(mid), {"recipient": rec, "title": vals["title"], "attachments": att})
        await interaction.response.send_message(embed=embed(game, "Đã gửi thư", "status.success", color=COLOR_OK,
                                                            desc=f"Thư #{mid} → {'<@' + str(rec) + '>' if rec else 'toàn máy chủ'}"), ephemeral=True)

    return FormModal(game, "Gửi thư", [
        ("title", "Tiêu đề", None, None, True, False), ("body", "Nội dung", None, None, True, True),
        ("att", "Đính kèm (tùy chọn)", "linh_thach 1000", None, False, True),
        ("opts", "Tùy chọn", "user=0;guild_only=0;expires_hours=0;only_existing=0", None, False, False)], submit)


def fmt_big(v) -> str:
    return bignum.fmt(bignum.to_int(v))
