"""Giao diện sao lưu / khôi phục / cài file (Google Drive, link, đính kèm) — chỉ quản trị viên trong ADMIN_IDS."""
from __future__ import annotations

import discord

from ..core import installer
from ..core.errors import GameError
from .admin import require_super
from .common import COLOR_OK, FOOTER, FormModal, error_embed, OwnedView, Screen, add_field, embed, lines_block, show

KIND_LABEL = {"auto": "tự động", "manual": "thủ công", "pre_restore": "trước khôi phục"}
DEFAULT_UPLOAD_LIMIT = 10 * 1024 * 1024

INSTALL_HELP = (
    "**Các chỗ có thể ghi đè** (`loai`):\n"
    "• `db` — database người chơi (`.db`, hoặc `.zip`/`.gz` chứa nó). Bot sao lưu bản hiện tại rồi mới thay.\n"
    "• `assets` — emoji & banner (`.zip` như bộ art kit: `assets/emoji/...`, `assets/banners/...`). Giữ đúng tên file.\n"
    "• `data` — dữ liệu game `data/*.json` (`.zip` hoặc 1 file `.json`). Kiểm tra hợp lệ trước khi ghi.\n"
    "• `update` — cập nhật code bot (`.zip` bản phát hành). Không đụng `.env`, database, backups.\n\n"
    "**Nguồn:** link Google Drive (chia sẻ *Bất kỳ ai có đường liên kết*), Dropbox, GitHub, link tải trực tiếp, hoặc đính kèm file."
)


def fmt_size(n: int) -> str:
    return f"{n / 1048576:.1f} MB" if n >= 1048576 else f"{max(1, n // 1024)} KB"


def upload_limit(guild) -> int:
    return getattr(guild, "filesize_limit", None) or DEFAULT_UPLOAD_LIMIT


async def send_backup_file(game, target, path, guild=None) -> str:
    """Gửi bản sao lưu (nén zip) tới target (interaction → tin nhắn riêng tư; user → DM). Trả về thông báo."""
    packed = game.backups.pack(path)
    try:
        if packed.stat().st_size > upload_limit(guild):
            return (f"File nén {fmt_size(packed.stat().st_size)} vượt giới hạn gửi của Discord. "
                    f"Lấy trực tiếp trên máy chạy bot: `backups/{path.name}`.")
        f = discord.File(packed, filename=packed.name)
        if hasattr(target, "followup"):  # interaction → tin nhắn chỉ người bấm thấy
            await target.followup.send(f"📦 `{packed.name}` ({fmt_size(packed.stat().st_size)}) — chỉ bạn thấy.", file=f, ephemeral=True)
        else:
            await target.send(f"📦 Bản sao lưu `{packed.name}` ({fmt_size(packed.stat().st_size)}). Giữ kín: chứa dữ liệu người chơi.", file=f)
        return f"Đã gửi `{packed.name}`."
    except discord.Forbidden:
        return "Không gửi được tin nhắn riêng (bạn đang chặn DM từ máy chủ?)."
    finally:
        packed.unlink(missing_ok=True)


# ====================================================================== màn hình sao lưu
async def backup_screen(game, user, note: str | None = None, page: int = 0) -> Screen:
    rows = game.backups.list()
    per = 10
    page = max(0, min(page, (len(rows) - 1) // per if rows else 0))
    e = embed(game, "Sao lưu dữ liệu", "ui.settings", desc=note or "")
    shown = rows[page * per:(page + 1) * per]
    e.add_field(name=f"Bản sao lưu ({len(rows)})", value=lines_block(
        [f"`{r['name']}` · {fmt_size(r['size'])} · {KIND_LABEL[r['kind']]} · <t:{r['mtime']}:R>" for r in shown]) or "Chưa có", inline=False)
    cfg = game.config
    add_field(e, "Tự động", f"Mỗi {cfg.backup_interval_min} phút · giữ {cfg.backup_keep} bản · thư mục `{cfg.backup_dir}`")
    e.set_footer(text=f"{FOOTER} · Trang {page + 1}/{max(1, (len(rows) + per - 1) // per)} · Bản sao lưu chứa dữ liệu người chơi — không chia sẻ công khai")

    v = OwnedView(game, user.id, back=False)

    async def make(i: discord.Interaction):
        require_super(game, i.user.id)
        await i.response.defer()
        p = await game.backups.create("manual", i.user.id)
        await show(i, await backup_screen(game, i.user, f"✅ Đã sao lưu `{p.name}` ({fmt_size(p.stat().st_size)})."))

    async def make_send(i: discord.Interaction):
        require_super(game, i.user.id)
        await i.response.defer()
        p = await game.backups.create("manual", i.user.id)
        msg = await send_backup_file(game, i, p, i.guild)
        await show(i, await backup_screen(game, i.user, f"✅ Đã sao lưu `{p.name}`. {msg}"))

    async def install(i: discord.Interaction):
        require_super(game, i.user.id)
        await i.response.send_modal(install_modal(game))

    v.button("Sao lưu ngay", make, emoji="💾", style=discord.ButtonStyle.success)
    v.button("Sao lưu & tải về", make_send, emoji="📥", style=discord.ButtonStyle.primary)
    v.button("Cài file / ghi đè", install, emoji="☁️", style=discord.ButtonStyle.secondary)
    if page > 0:
        v.button("Trang trước", lambda i: _page(i, page - 1), emoji="◀️", row=1)
    if (page + 1) * per < len(rows):
        v.button("Trang sau", lambda i: _page(i, page + 1), emoji="▶️", row=1)

    async def _page(i, p):
        await show(i, await backup_screen(game, i.user, page=p))

    if shown:
        opts = [discord.SelectOption(label=r["name"][:100], value=r["name"], description=f"{fmt_size(r['size'])} · {KIND_LABEL[r['kind']]}")
                for r in shown]

        async def picked(i: discord.Interaction, values):
            await show(i, await backup_detail_screen(game, i.user, values[0]))

        v.select("Chọn bản sao lưu để tải về / khôi phục…", opts, picked, row=2)
    return Screen(e, v)


async def backup_detail_screen(game, user, name: str, note: str | None = None) -> Screen:
    path = game.backups.get(name)
    try:
        info = installer.inspect_db(path)
        desc = lines_block([f"Người chơi: **{info['players']}** · {fmt_size(info['size'])}",
                            f"Migration: {', '.join(map(str, info['migrations']))}",
                            f"Hoạt động gần nhất: <t:{info['last_active']}:f>" if info["last_active"] else "Chưa có hoạt động",
                            "Toàn vẹn: ✅ ok"])
        ok = True
    except GameError as ex:
        desc, ok = f"❌ {ex.message}", False
    e = embed(game, f"Bản sao lưu {name}", "ui.settings", desc=(note + "\n\n" if note else "") + desc)
    v = OwnedView(game, user.id, back=False)

    async def send(i: discord.Interaction):
        require_super(game, i.user.id)
        await i.response.defer()
        msg = await send_backup_file(game, i, path, i.guild)
        await show(i, await backup_detail_screen(game, i.user, name, msg))

    async def restore(i: discord.Interaction):
        require_super(game, i.user.id)
        await show(i, confirm_screen(game, i.user, f"Khôi phục `{name}`?",
                                     "Toàn bộ dữ liệu hiện tại sẽ bị **thay bằng bản này**. Bot tự sao lưu bản hiện tại trước "
                                     "(`thaiso_pre_restore_…`) để có thể quay lại.",
                                     lambda a: game.backups.restore_backup(name, a)))

    async def back(i):
        await show(i, await backup_screen(game, i.user))

    v.button("Tải về", send, emoji="📥", style=discord.ButtonStyle.primary)
    if ok:
        v.button("Khôi phục bản này", restore, emoji="♻️", style=discord.ButtonStyle.danger)
    v.button("Quay lại", back, emoji="◀️")
    return Screen(e, v)


# ====================================================================== cài file
def confirm_screen(game, user, title: str, desc: str, action, *, plan: installer.Plan | None = None) -> Screen:
    e = embed(game, title, "ui.settings", desc=desc)
    e.color = discord.Color.orange()
    v = OwnedView(game, user.id, back=False)

    async def go(i: discord.Interaction):
        require_super(game, i.user.id)
        for item in v.children:
            item.disabled = True
        await i.response.edit_message(view=v)
        try:
            res = await action(i.user.id)
        except GameError as ex:
            await show(i, Screen(error_embed(game, ex), None))
            return
        await show(i, result_screen(game, i.user, res))

    async def cancel(i: discord.Interaction):
        e2 = embed(game, "Đã hủy", "status.failed", desc="Không có gì bị thay đổi.")
        await show(i, Screen(e2, None))

    v.button("Xác nhận ghi đè", go, emoji="✅", style=discord.ButtonStyle.danger)
    v.button("Hủy", cancel, emoji="❌")
    return Screen(e, v)


def result_screen(game, user, res: dict) -> Screen:
    e = embed(game, "Hoàn tất", "status.success")
    e.color = COLOR_OK
    lines = []
    if res["kind"] == "db":
        lines += [f"Database đã thay. Người chơi: **{res['players']}**.", f"Bản cũ đã lưu: `{res['backup']}` (khôi phục lại được trong `?saoluu`)."]
    else:
        lines.append(f"Đã ghi **{res['written']}** file.")
        if res.get("backup"):
            lines.append(f"File cũ đã lưu: `backups/{res['backup']}`.")
        if res["kind"] == "assets":
            lines.append("Emoji mới được đưa lên Discord khi bot khởi động lại (hoặc `/admin emoji sync`).")
        if res.get("requirements_changed"):
            lines.append("⚠️ `requirements.txt` thay đổi: chạy `pip install -r requirements.txt` trước khi khởi động lại.")
    e.description = lines_block(lines)
    v = None
    if res.get("needs_restart") or res["kind"] == "assets":
        v = OwnedView(game, user.id, back=False)

        async def restart(i: discord.Interaction):
            require_super(game, i.user.id)
            await i.response.edit_message(embed=embed(game, "Đang khởi động lại bot…", "btn.refresh"), view=None)
            await i.client.restart()

        v.button("Khởi động lại bot", restart, emoji="🔄", style=discord.ButtonStyle.danger)
    return Screen(e, v)


async def prepare_install(game, user, kind: str, *, url: str | None = None, attachment=None) -> Screen:
    """Tải + kiểm tra, trả về màn hình xem trước kèm nút xác nhận. Chưa ghi gì."""
    if kind not in installer.KINDS:
        raise GameError("Loại phải là: " + ", ".join(f"`{k}`" for k in installer.KINDS), hint=INSTALL_HELP)
    src = await game.backups.fetch(url=url, attachment=attachment)
    plan = await game.backups.prepare(kind, src)
    if kind != "db" and not plan.files:
        e = embed(game, "Không có gì để ghi đè", "status.failed", desc=lines_block(plan.summary()))
        return Screen(e, None)
    warn = {"db": "Toàn bộ dữ liệu người chơi hiện tại sẽ bị thay. Bản hiện tại được sao lưu tự động trước.",
            "assets": "Ảnh cũ được nén vào `backups/` trước khi ghi đè.",
            "data": "File cũ được nén vào `backups/`. Cần khởi động lại bot để áp dụng.",
            "update": "Code cũ được nén vào `backups/`. Cần khởi động lại bot để áp dụng."}[kind]
    return confirm_screen(game, user, f"Xem trước: {installer.KINDS[kind]}", lines_block(plan.summary()) + "\n\n" + warn,
                          lambda a: game.backups.apply(plan, a), plan=plan)


def install_modal(game) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        require_super(game, interaction.user.id)
        await interaction.response.defer(ephemeral=True, thinking=True)
        scr = await prepare_install(game, interaction.user, vals["kind"].strip().lower(), url=vals["url"])
        await interaction.followup.send(embed=scr.embed, view=scr.view or discord.utils.MISSING, ephemeral=True)

    return FormModal(game, "Cài file / ghi đè dữ liệu", [
        ("kind", "Loại: db / assets / data / update", "assets", "assets", True, False),
        ("url", "Link Google Drive / Dropbox / tải trực tiếp", "https://drive.google.com/file/d/…/view?usp=sharing", None, True, False),
    ], submit)
