"""Lệnh quản trị: /admin code …, /admin compensation …, /admin emoji …, /admin mail, /admin backup, /admin audit, /admin integrity, /admin event.

Phân quyền: thành viên có quyền Administrator của máy chủ hoặc nằm trong ADMIN_IDS được XEM;
mọi thao tác THAY ĐỔI dữ liệu chỉ dành cho ADMIN_IDS và đều ghi admin_audit_logs.
"""
from __future__ import annotations

import io
import json
import time
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands

from ..core.errors import GameError, PermissionDenied
from ..core.text import normalize_code
from ..ui import admin as ua
from ..ui import backup as ub
from ..ui.common import COLOR_OK, OwnedView, Screen, add_field, embed, lines_block, send_screen
from .base import GameCheckFailure, GameCog


def _is_viewer(game, ctx) -> bool:
    if ctx.author.id in game.config.admin_ids:
        return True
    perms = getattr(ctx.author, "guild_permissions", None)
    return bool(perms and perms.administrator)


class AdminCog(GameCog, name="Quản trị"):
    async def cog_check(self, ctx) -> bool:
        if not _is_viewer(self.game, ctx):
            raise GameCheckFailure(PermissionDenied("Lệnh quản trị chỉ dành cho quản trị viên."))
        return True

    async def _modal_or_button(self, ctx, modal_factory, label: str):
        """Slash: mở Modal ngay. Prefix: gửi nút mở Modal (Modal chỉ mở được từ interaction)."""
        ua.require_super(self.game, ctx.author.id)
        if ctx.interaction:
            await ctx.interaction.response.send_modal(modal_factory())
            return
        v = OwnedView(self.game, ctx.author.id, back=False)

        async def open_(interaction):
            await interaction.response.send_modal(modal_factory())

        v.button(label, open_, emoji="📝", style=discord.ButtonStyle.success)
        await send_screen(ctx, Screen(embed(self.game, label, "ui.settings", desc="Bấm nút để mở biểu mẫu.\n" + ua.REWARD_HELP), v))

    # ================================================================== nhóm gốc
    @commands.hybrid_group(name="admin", description="Quản trị Thái Sơ Đạo Giới", invoke_without_command=True)
    @app_commands.default_permissions(administrator=True)
    @app_commands.guild_only()
    async def admin(self, ctx):
        e = embed(self.game, "Quản trị", "ui.settings", desc="Các nhóm lệnh: `code`, `compensation`, `emoji`, `mail`, `backup`, `audit`, `integrity`, `event`.\n"
                  "Sao lưu & cài file: `?backupdb` · `?saoluu` · `?khoiphuc` · `?caifile` · `?khoidonglai`.")
        await self.send_embed(ctx, e)

    # ================================================================== GIFTCODE
    @admin.group(name="code", description="Quản trị giftcode", invoke_without_command=True)
    async def code(self, ctx):
        await self.send_embed(ctx, await ua.code_list_embed(self.game, None))

    @code.command(name="create", description="Tạo giftcode (Modal, mặc định bản nháp)")
    async def code_create(self, ctx, ma: str | None = None):
        await self._modal_or_button(ctx, lambda: ua.code_create_modal(self.game, ma), "Tạo giftcode")

    @code.command(name="edit", description="Sửa thuộc tính giftcode")
    @app_commands.describe(ma="Mã", truong="name|description|start_ts|end_ts|total_limit|per_user_limit|min_realm|status|rewards|guild_id",
                           gia_tri="Giá trị mới (rewards: dòng/JSON; thời gian: unix ts)")
    async def code_edit(self, ctx, ma: str, truong: str, *, gia_tri: str):
        ua.require_super(self.game, ctx.author.id)
        if truong == "rewards":
            val = ua.parse_rewards(self.game, gia_tri)
        elif truong in ("start_ts", "end_ts", "total_limit", "per_user_limit", "min_realm", "guild_id"):
            val = int(gia_tri)
        else:
            val = gia_tri
        await self.game.giftcodes.edit(ctx.author.id, ma, **{truong: val})
        scr = await ua.code_detail_screen(self.game, ctx.author, ma, f"✏️ Đã sửa `{truong}`.")
        await send_screen(ctx, scr, ephemeral=True)

    @code.command(name="disable", description="Vô hiệu hóa giftcode")
    async def code_disable(self, ctx, ma: str):
        ua.require_super(self.game, ctx.author.id)
        await self.game.giftcodes.disable(ctx.author.id, ma)
        await send_screen(ctx, await ua.code_detail_screen(self.game, ctx.author, ma, "⛔ Đã vô hiệu hóa."), ephemeral=True)

    @code.command(name="expire", description="Cho giftcode hết hạn (ngay hoặc sau N giờ)")
    @app_commands.describe(ma="Mã giftcode", gio="Số giờ nữa thì hết hạn (0 = hết hạn ngay)")
    async def code_expire(self, ctx, ma: str, gio: int = 0):
        ua.require_super(self.game, ctx.author.id)
        g = await self.game.giftcodes.expire(ctx.author.id, ma, gio)
        await self.send_embed(ctx, embed(self.game, "Đã đặt hạn giftcode", "status.cooldown", color=COLOR_OK,
                                         desc=f"`{g['code']}` hết hạn <t:{g['end_ts']}:R> (<t:{g['end_ts']}:f>). Lịch sử nhận được giữ nguyên."),
                              ephemeral=True)

    @code.command(name="list", description="Danh sách giftcode")
    @app_commands.describe(trang_thai="draft | active | disabled")
    async def code_list(self, ctx, trang_thai: str | None = None):
        await self.send_embed(ctx, await ua.code_list_embed(self.game, trang_thai), ephemeral=True)

    @code.command(name="stats", description="Thống kê / xem trước giftcode")
    async def code_stats(self, ctx, ma: str):
        await send_screen(ctx, await ua.code_detail_screen(self.game, ctx.author, ma), ephemeral=True)

    @code.command(name="export", description="Xuất báo cáo CSV lượt nhận giftcode")
    async def code_export(self, ctx, ma: str):
        csv = await self.game.giftcodes.export_csv(ma)
        await ctx.send(file=discord.File(io.BytesIO(csv.encode()), filename=f"giftcode_{normalize_code(ma)}.csv"), ephemeral=True)

    # ================================================================== ĐỀN BÙ
    @admin.group(name="compensation", description="Quản trị đền bù", invoke_without_command=True)
    async def comp(self, ctx):
        await self.send_embed(ctx, await ua.comp_list_embed(self.game, None))

    @comp.command(name="create", description="Tạo gói đền bù (bản nháp)")
    async def comp_create(self, ctx):
        await self._modal_or_button(ctx, lambda: ua.comp_create_modal(self.game), "Tạo gói đền bù")

    @comp.command(name="publish", description="Phát hành gói đền bù (sau khi xác nhận sự cố)")
    async def comp_publish(self, ctx, goi: str):
        ua.require_super(self.game, ctx.author.id)
        await self.game.compensation.publish(ctx.author.id, goi)
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi, "✅ Đã phát hành."), ephemeral=True)

    @comp.command(name="archive", description="Lưu trữ gói (chuyển vào kho đền bù cũ, không xóa)")
    async def comp_archive(self, ctx, goi: str):
        ua.require_super(self.game, ctx.author.id)
        await self.game.compensation.archive(ctx.author.id, goi)
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi, "🗄️ Đã lưu trữ."), ephemeral=True)

    @comp.command(name="reopen", description="Mở lại gói đã lưu trữ")
    @app_commands.describe(gio_het_han="Số giờ tới khi hết hạn (0 = không hạn)")
    async def comp_reopen(self, ctx, goi: str, gio_het_han: int = 0):
        ua.require_super(self.game, ctx.author.id)
        await self.game.compensation.reopen(ctx.author.id, goi, int(time.time()) + gio_het_han * 3600 if gio_het_han else 0)
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi, "♻️ Đã mở lại."), ephemeral=True)

    @comp.command(name="expire", description="Cho gói đền bù hết hạn (ngay hoặc sau N giờ)")
    @app_commands.describe(goi="ID gói", gio="Số giờ nữa thì hết hạn (0 = hết hạn ngay)")
    async def comp_expire(self, ctx, goi: str, gio: int = 0):
        ua.require_super(self.game, ctx.author.id)
        ts = await self.game.compensation.expire(ctx.author.id, goi, gio)
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi, f"⏳ Hết hạn <t:{ts}:R>."), ephemeral=True)

    @comp.command(name="history", description="Lịch sử nhận của một gói")
    async def comp_history(self, ctx, goi: str):
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi), ephemeral=True)

    @comp.command(name="preview", description="Xem trước gói đền bù")
    async def comp_preview(self, ctx, goi: str):
        await send_screen(ctx, await ua.comp_detail_screen(self.game, ctx.author, goi), ephemeral=True)

    @comp.command(name="list", description="Danh sách gói đền bù")
    @app_commands.describe(trang_thai="draft | published | archived")
    async def comp_list(self, ctx, trang_thai: str | None = None):
        await self.send_embed(ctx, await ua.comp_list_embed(self.game, trang_thai), ephemeral=True)

    @comp.command(name="import", description="Nhập dữ liệu đền bù từ bot cũ (JSON đã ký HMAC)")
    @app_commands.describe(tep="Tệp JSON do tools/import_legacy.py sign tạo")
    async def comp_import(self, ctx, tep: discord.Attachment):
        ua.require_super(self.game, ctx.author.id)
        if tep.size > 5 * 1024 * 1024:
            raise GameError("Tệp quá lớn (tối đa 5MB).")
        try:
            payload = json.loads((await tep.read()).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as e:
            raise GameError(f"Tệp không phải JSON hợp lệ: {e}") from None
        summary = await self.game.compensation.import_legacy(ctx.author.id, payload, self.game.config.legacy_import_secret)
        e = embed(self.game, "Import đền bù cũ hoàn tất", "status.success", color=COLOR_OK,
                  desc="\n".join(f"• {k}: **{v}**" for k, v in summary.items()) +
                       "\n\nGói thiếu ánh xạ ở trạng thái **nháp** — thêm ánh xạ rồi `publish`. Bản ghi mơ hồ nằm trong danh sách đối soát.")
        await self.send_embed(ctx, e, ephemeral=True)

    @comp.command(name="map", description="Ánh xạ vật phẩm cũ → phần thưởng mới (admin xác nhận)")
    @app_commands.describe(ma_cu="Khóa vật phẩm cũ", phan_thuong="VD: tu_linh_dan 1 · linh_thach 500")
    async def comp_map(self, ctx, ma_cu: str, *, phan_thuong: str):
        ua.require_super(self.game, ctx.author.id)
        rw = ua.parse_rewards(self.game, phan_thuong)
        if len(rw) != 1:
            raise GameError("Mỗi vật phẩm cũ ánh xạ đúng 1 phần thưởng (số lượng nhân theo số lượng cũ).")
        await self.game.compensation.set_mapping(ctx.author.id, ma_cu, rw[0])
        await self.send_embed(ctx, embed(self.game, "Đã lưu ánh xạ", "status.success", color=COLOR_OK,
                                         desc=f"`{ma_cu}` → {self.game.rewards.describe_one(rw[0])}"), ephemeral=True)

    @comp.command(name="reconcile", description="Danh sách cần đối soát / xử lý một bản ghi")
    @app_commands.describe(ban_ghi="ID bản ghi", hanh_dong="dismiss | mark_claimed")
    async def comp_reconcile(self, ctx, ban_ghi: int | None = None, hanh_dong: str | None = None):
        if ban_ghi is not None and hanh_dong:
            ua.require_super(self.game, ctx.author.id)
            msg = await self.game.compensation.resolve_reconciliation(ctx.author.id, ban_ghi, hanh_dong)
            await self.send_embed(ctx, embed(self.game, "Đối soát", "status.success", desc=msg), ephemeral=True)
            return
        await self.send_embed(ctx, await ua.reconcile_embed(self.game), ephemeral=True)

    # ================================================================== EMOJI
    @admin.group(name="emoji", description="Quản lý emoji pixel", invoke_without_command=True)
    async def emoji(self, ctx):
        await self.emoji_report.callback(self, ctx)

    @emoji.command(name="report", description="Báo cáo asset/emoji thiếu")
    async def emoji_report(self, ctx):
        r = self.game.emoji.report()
        e = embed(self.game, "Báo cáo emoji", "ui.settings")
        for k, v in r.items():
            add_field(e, k, (", ".join(v[:15]) + (f" … (+{len(v) - 15})" if len(v) > 15 else "")) if isinstance(v, list) else str(v), True)
        await self.send_embed(ctx, e, ephemeral=True)

    @emoji.command(name="sync", description="Đồng bộ emoji với Discord (application emoji, fallback emoji máy chủ)")
    @app_commands.describe(upload="Upload phần thiếu", gioi_han="Số emoji tối đa upload lần này")
    async def emoji_sync(self, ctx, upload: bool = True, gioi_han: int | None = None):
        ua.require_super(self.game, ctx.author.id)
        await ctx.defer(ephemeral=True)
        guild = self.bot.get_guild(self.game.config.emoji_guild_id) if self.game.config.emoji_guild_id else None
        res = await self.game.emoji.sync(self.bot, self.game.db, upload=upload, guild=None, limit=gioi_han)
        if res["mode"] == "unavailable" and guild:
            res = await self.game.emoji.sync(self.bot, self.game.db, upload=upload, guild=guild, limit=gioi_han)
        async with self.game.db.tx() as tx:
            await self.game.audit.log(tx, ctx.author.id, "emoji.sync", None, res)
        await self.send_embed(ctx, embed(self.game, "Đồng bộ emoji", "status.success", desc="\n".join(f"• {k}: **{v}**" for k, v in res.items())),
                              ephemeral=True)

    # ================================================================== KHÁC
    @admin.command(name="mail", description="Gửi thư cá nhân/toàn máy chủ (có đính kèm)")
    async def mail(self, ctx):
        await self._modal_or_button(ctx, lambda: ua.mail_modal(self.game), "Gửi thư")

    @admin.command(name="backup", description="Sao lưu database ngay")
    async def backup(self, ctx):
        await self.backupdb(ctx)

    # ================================================================== SAO LƯU / CÀI FILE (lệnh gọn)
    async def _private(self, ctx, scr):
        """Slash → chỉ người gọi thấy. Prefix → gửi qua tin nhắn riêng (dữ liệu nhạy cảm không lộ ra kênh)."""
        if ctx.interaction:
            return await send_screen(ctx.interaction, scr, ephemeral=True)
        try:
            msg = await ctx.author.send(embed=scr.embed, view=scr.view or discord.utils.MISSING)
            if scr.view is not None:
                scr.view.message = msg
            if ctx.guild:
                await ctx.reply("📬 Đã gửi vào tin nhắn riêng của bạn.", mention_author=False)
        except discord.Forbidden:
            await ctx.reply("Không gửi được tin nhắn riêng. Hãy bật *Cho phép tin nhắn trực tiếp* hoặc dùng lệnh slash.", mention_author=False)

    @commands.hybrid_command(name="backupdb", aliases=["bkdb"], description="[Admin] Sao lưu database ngay và gửi file cho bạn")
    @app_commands.default_permissions(administrator=True)
    async def backupdb(self, ctx):
        ua.require_super(self.game, ctx.author.id)
        await ctx.defer(ephemeral=True)
        p = await self.game.backups.create("manual", ctx.author.id)
        target = ctx.interaction if ctx.interaction else ctx.author
        msg = await ub.send_backup_file(self.game, target, p, ctx.guild)
        e = embed(self.game, "Sao lưu hoàn tất", "status.success",
                  desc=f"`{p.name}` · {ub.fmt_size(p.stat().st_size)}\n{msg}\nXem / khôi phục: `?saoluu`.\n"
                       "**Dùng lại file này** (máy khác / hosting mới): gõ `?dungbackup` và đính kèm file, hoặc `?dungbackup <link Drive>`.")
        if ctx.interaction:
            await ctx.interaction.followup.send(embed=e, ephemeral=True)
        else:
            await ctx.reply(embed=e, mention_author=False)

    @commands.hybrid_command(name="saoluu", aliases=["backup", "bk"], description="[Admin] Quản lý sao lưu: tạo, tải về, khôi phục")
    @app_commands.default_permissions(administrator=True)
    async def saoluu(self, ctx):
        ua.require_super(self.game, ctx.author.id)
        await self._private(ctx, await ub.backup_screen(self.game, ctx.author))

    @commands.hybrid_command(name="khoiphuc", aliases=["restore"], description="[Admin] Khôi phục database từ một bản sao lưu")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(ten="Tên file sao lưu (bỏ trống để chọn từ danh sách)")
    async def khoiphuc(self, ctx, ten: str | None = None):
        ua.require_super(self.game, ctx.author.id)
        scr = await (ub.backup_detail_screen(self.game, ctx.author, ten) if ten else ub.backup_screen(self.game, ctx.author))
        await self._private(ctx, scr)

    @commands.hybrid_command(name="dungbackup", aliases=["napdb", "nhapdb", "loaddb", "usebackup"],
                             description="[Admin] Dùng file từ ?backupdb: đính kèm file hoặc dán link Drive để nạp lại database")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(tep="File .zip / .db nhận từ ?backupdb", link="Hoặc link Google Drive / Dropbox / link tải trực tiếp")
    async def dungbackup(self, ctx, tep: discord.Attachment | None = None, link: str | None = None):
        await self.caifile(ctx, "db", link, tep)

    @commands.hybrid_command(name="caifile", aliases=["taive", "install"],
                             description="[Admin] Tải file từ Google Drive / link / đính kèm để ghi đè dữ liệu")
    @app_commands.default_permissions(administrator=True)
    @app_commands.describe(loai="db: database · assets: emoji/banner · data: data/*.json · update: code bot",
                           link="Link Google Drive (chia sẻ: bất kỳ ai có liên kết), Dropbox, GitHub hoặc link tải trực tiếp",
                           tep="Hoặc đính kèm file")
    async def caifile(self, ctx, loai: Literal["db", "assets", "data", "update"] | None = None, link: str | None = None,
                      tep: discord.Attachment | None = None):
        ua.require_super(self.game, ctx.author.id)
        if tep is None and not ctx.interaction and getattr(ctx.message, "attachments", None):
            tep = ctx.message.attachments[0]
        if loai is None or (not link and tep is None):
            e = embed(self.game, "Cài file / ghi đè dữ liệu", "ui.settings", desc=ub.INSTALL_HELP + "\n\n**Cú pháp:** `?caifile <loai> <link>` "
                      "hoặc `?caifile <loai>` kèm file đính kèm · `/caifile` · nút bên dưới mở biểu mẫu.")
            v = OwnedView(self.game, ctx.author.id, back=False)

            async def open_(interaction):
                await interaction.response.send_modal(ub.install_modal(self.game))

            v.button("Nhập link", open_, emoji="☁️", style=discord.ButtonStyle.success)
            return await self._private(ctx, Screen(e, v))
        await ctx.defer(ephemeral=True)
        scr = await ub.prepare_install(self.game, ctx.author, loai, url=link, attachment=tep)
        if ctx.interaction is None and ctx.guild and tep is not None and loai == "db":
            try:  # database đính kèm chứa dữ liệu người chơi → gỡ khỏi kênh sau khi đã tải về
                await ctx.message.delete()
            except discord.HTTPException:
                pass
        await self._private(ctx, scr)

    @commands.hybrid_command(name="khoidonglai", aliases=["restart"], description="[Admin] Khởi động lại bot (áp dụng code / dữ liệu mới)")
    @app_commands.default_permissions(administrator=True)
    async def khoidonglai(self, ctx):
        ua.require_super(self.game, ctx.author.id)
        async with self.game.db.tx() as tx:
            await self.game.audit.log(tx, ctx.author.id, "restart", "", {})
        await ctx.send("🔄 Đang khởi động lại bot…", ephemeral=True)
        await ctx.bot.restart()

    @admin.command(name="andaotang", description="Ẩn một ghi chép Đạo Tàng vi phạm")
    @app_commands.describe(so="Số ghi chép (#)")
    async def andaotang(self, ctx, so: int):
        msg = await self.game.library.hide(ctx.author.id, so)
        await self.send_embed(ctx, embed(self.game, "Đạo Tàng", "status.success", desc=msg), ephemeral=True)

    @admin.command(name="audit", description="Nhật ký thao tác quản trị")
    async def audit(self, ctx):
        await self.send_embed(ctx, await ua.audit_embed(self.game), ephemeral=True)

    @admin.command(name="integrity", description="Kiểm tra toàn vẹn dữ liệu")
    async def integrity(self, ctx):
        errs = await self.game.db.integrity_check()
        neg = await self.game.db.fetchval("SELECT COUNT(*) FROM player_currencies WHERE amount LIKE '-%'", (), 0)
        e = embed(self.game, "Kiểm tra toàn vẹn", "status.success" if not errs and not neg else "status.failed",
                  desc=lines_block(errs) if errs else "SQLite integrity_check: ok · foreign keys: ok")
        add_field(e, "Số dư âm", str(neg))
        await self.send_embed(ctx, e, ephemeral=True)

    @admin.command(name="event", description="Khởi phát một sự kiện thế giới ngẫu nhiên")
    async def event(self, ctx):
        ua.require_super(self.game, ctx.author.id)
        res = await self.game.world.maybe_start_event(force=True)
        reg = self.game.reg
        where = reg.regions[res["region"]]["name"] if res["region"] else "toàn thế giới"
        async with self.game.db.tx() as tx:
            await self.game.audit.log(tx, ctx.author.id, "world.event", res["event"]["id"], {"region": res["region"]})
        await self.send_embed(ctx, embed(self.game, "Sự kiện thế giới", "ui.world", desc=f"**{res['event']['name']}** tại {where}"))


async def setup(bot):
    await bot.add_cog(AdminCog(bot))
