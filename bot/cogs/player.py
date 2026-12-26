"""Lệnh người chơi: khởi đầu, tu luyện, công pháp/trang bị, thế giới/chiến đấu, xã hội/kinh tế, phúc lợi/giftcode/đền bù.

Mọi lệnh là hybrid: dùng được với tiền tố `?` / `.` (VD `?tuluyen`, `.tuluyen`) và slash `/tuluyen`.
"""
from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from ..core import bignum
from ..core.errors import GameError
from ..services.cultivation import CLOSED_MODES, NGODAO_METHODS
from ..ui import cultivation as uc
from ..ui import gear as ug
from ..ui import odds as uo
from ..ui import rewards as ur
from ..ui import screens as us
from ..ui import social as uso
from ..ui import vandao as uv
from ..ui import world as uw
from ..ui.common import embed, lines_block
from ..core.text import normalize
from .base import GameCog


def _closed_mode(raw: str | None) -> str | None:
    if not raw:
        return None
    n = normalize(raw).replace(" ", "_")
    for k, m in CLOSED_MODES.items():
        if n in (k, normalize(m["name"]).replace(" ", "_")):
            return k
    raise GameError("Chế độ bế quan: " + ", ".join(CLOSED_MODES))


class CoreCog(GameCog, name="Khởi đầu"):
    @commands.hybrid_command(name="menu", aliases=["m"], description="Menu chính Thái Sơ Đạo Giới")
    async def menu(self, ctx):
        await self.show(ctx, us.main_menu)

    @commands.hybrid_command(name="nhapdao", description="Nhập đạo — tạo nhân vật")
    @app_commands.describe(dao_hieu="Đạo hiệu dự kiến (có thể sửa khi xác nhận)")
    async def nhapdao(self, ctx, *, dao_hieu: str | None = None):
        await self.show(ctx, us.nhapdao_screen, dao_hieu)

    @commands.hybrid_command(name="hoso", description="Hồ sơ nhân vật")
    @app_commands.describe(nguoi_choi="Xem hồ sơ người khác")
    async def hoso(self, ctx, nguoi_choi: discord.User | None = None):
        await self.show(ctx, us.hoso_screen, nguoi_choi)

    @commands.hybrid_command(name="profile", description="Hồ sơ nhân vật (alias của hoso)")
    async def profile(self, ctx, nguoi_choi: discord.User | None = None):
        await self.show(ctx, us.hoso_screen, nguoi_choi)

    @commands.hybrid_command(name="danhhieu", description="Chọn danh hiệu hiển thị")
    async def danhhieu(self, ctx):
        await self.show(ctx, lambda g, u, gid: us.title_screen(g, u, gid))

    @commands.hybrid_command(name="caidat", description="Cài đặt giao diện cá nhân")
    async def caidat(self, ctx):
        await self.show(ctx, us.settings_screen)

    @commands.hybrid_command(name="lenh", aliases=["trogiup", "help"], description="Danh sách toàn bộ lệnh")
    async def lenh(self, ctx):
        await self.send_embed(ctx, await us.command_list(self.game))


class CultivationCog(GameCog, name="Tu luyện"):
    @commands.hybrid_command(name="tuluyen", aliases=["tl"], description="Tu luyện linh tức tuần hoàn (?tuluyen / .tuluyen)")
    async def tuluyen(self, ctx):
        res = await self.game.cultivation.cultivate(ctx.author.id)
        await self.show(ctx, uc.tuluyen_screen, res)

    @commands.hybrid_command(name="bequan", description="Bế quan (ngoại tuyến theo thời gian thực)")
    @app_commands.describe(che_do="tinh_tam | tinh_luyen | cung_co | nghien_cuu | cam_ngo | dien_hoa | on_duong | ketthuc", gio="1–24 giờ")
    async def bequan(self, ctx, che_do: str | None = None, gio: int = 8):
        note = None
        if che_do and normalize(che_do) in ("ketthuc", "ket thuc", "xuatquan", "xuat quan"):
            res = await self.game.cultivation.closed_finish(ctx.author.id)
            note = [f"Xuất quan: {CLOSED_MODES[res['mode']]['name']} {res['hours']} giờ, tu vi +{bignum.fmt(res['gain'], True)}"] + res["lines"]
        elif che_do:
            mode = _closed_mode(che_do)
            await self.game.cultivation.closed_start(ctx.author.id, mode, gio)
            note = [f"Bắt đầu bế quan **{CLOSED_MODES[mode]['name']}** {gio} giờ."]
        await self.show(ctx, uc.bequan_screen, note)

    @commands.hybrid_command(name="ngodao", description="Ngộ đạo — thu thập & kết hợp mảnh đạo lý")
    @app_commands.describe(phuong_thuc="quan_sat | co_thu")
    async def ngodao(self, ctx, phuong_thuc: str | None = None):
        note = None
        if phuong_thuc:
            key = normalize(phuong_thuc).replace(" ", "_")
            if key not in NGODAO_METHODS:
                raise GameError("Phương thức: quan_sat | co_thu")
            note = await self.game.cultivation.ngodao(ctx.author.id, key)
        await self.show(ctx, uc.ngodao_screen, note)

    @commands.hybrid_command(name="dotpha", description="Xem điều kiện & đột phá cảnh giới")
    @app_commands.describe(hanh_dong="(trống) xem trước | thuc_hien | thuthach | thienkiep")
    async def dotpha(self, ctx, hanh_dong: str | None = None):
        act = normalize(hanh_dong or "").replace(" ", "")
        if act in ("thuchien", "dotpha", "go"):
            await self.show(ctx, uc.dotpha_screen, await self.game.realms.attempt(ctx.author.id))
        elif act in ("thuthach", "hocanhlinh", "thienkiep"):
            from ..ui.battle import battle_screen
            kind = "trib" if act == "thienkiep" else "guard"
            res, ok = await self.game.combat.realm_trial(ctx.author.id, kind)
            scr = battle_screen(self.game, ctx.author.id, "Thử thách: " + ("Thiên Kiếp" if kind == "trib" else "Hộ Cảnh Linh"), ok, res.rounds,
                                ["Thử thách hoàn thành." if ok else "Thất bại: căn cơ −1."], res.summary_hp())
            await self.send_embed(ctx, scr.embed, scr.view)
        else:
            await self.show(ctx, uc.dotpha_screen)

    @commands.hybrid_command(name="phahan", description="Phá hạn — hoàn thiện cảnh giới vượt Đạo Mãn")
    async def phahan(self, ctx):
        await self.show(ctx, uc.phahan_screen)

    @commands.hybrid_command(name="linhcan", description="Linh căn & tiến hóa")
    async def linhcan(self, ctx):
        await self.show(ctx, uc.linhcan_screen)

    @commands.hybrid_command(name="thechat", description="Thể chất & cây tiến hóa")
    async def thechat(self, ctx):
        await self.show(ctx, uc.thechat_screen)

    @commands.hybrid_command(name="daochung", description="Bản mệnh đạo chủng")
    async def daochung(self, ctx):
        await self.show(ctx, uc.daochung_screen)

    @commands.hybrid_command(name="daodao", description="108 đại đạo")
    async def daodao(self, ctx):
        await self.show(ctx, uc.daodao_screen)

    @commands.hybrid_command(name="noicanh", description="Nội cảnh thế giới")
    async def noicanh(self, ctx):
        await self.show(ctx, uc.noicanh_screen)


class GearCog(GameCog, name="Công pháp & trang bị"):
    @commands.hybrid_command(name="congphap", description="Công pháp: chủ tu, khắc phục, sáng tạo, truyền thụ")
    async def congphap(self, ctx):
        await self.show(ctx, ug.congphap_screen)

    @commands.hybrid_command(name="thanthong", description="Thần thông & ô trang bị")
    async def thanthong(self, ctx):
        await self.show(ctx, ug.thanthong_screen)

    @commands.hybrid_command(name="tuido", aliases=["inv"], description="Túi đồ")
    async def tuido(self, ctx):
        await self.show(ctx, ug.tuido_screen)

    @commands.hybrid_command(name="dung", description="Sử dụng vật phẩm")
    @app_commands.describe(vat_pham="Tên hoặc ID vật phẩm", so_luong="1–99")
    async def dung(self, ctx, vat_pham: str, so_luong: int = 1):
        it = self.game.reg.find_item(vat_pham)
        if not it:
            raise GameError("Không tìm thấy vật phẩm.")
        if it.get("use", {}).get("type") in ("choice", "choice_realm_artifact"):
            await self.show(ctx, lambda g, u, gid: ug.choice_screen(g, u, gid, it))
            return
        lines = await self.game.items.use(ctx.author.id, it["id"], so_luong)
        await self.send_embed(ctx, embed(self.game, f"Sử dụng {it['name']}", "ui.inventory", desc=lines_block(lines)))

    @commands.hybrid_command(name="khoa", description="Khóa/mở khóa vật phẩm hoặc pháp bảo (chống bán/phân giải nhầm)")
    async def khoa(self, ctx, *, muc_tieu: str):
        inst = await self.game.inventory.get_instance(self.game.db, muc_tieu.strip())
        target = inst["instance_id"] if inst else (self.game.reg.find_item(muc_tieu) or {}).get("id")
        if not target:
            raise GameError("Không tìm thấy vật phẩm.")
        await self.send_embed(ctx, embed(self.game, "Khóa vật phẩm", "ui.inventory", desc=await self.game.items.toggle_lock(ctx.author.id, target)))

    @commands.hybrid_command(name="phapbao", description="Pháp bảo: trang bị, cường hóa, khảm đạo văn, phân giải")
    async def phapbao(self, ctx):
        await self.show(ctx, ug.phapbao_screen)

    @commands.hybrid_command(name="trangbi", description="Trang bị pháp bảo theo mã instance (hoặc mở giao diện)")
    async def trangbi(self, ctx, ma: str | None = None):
        note = await self.game.items.equip(ctx.author.id, ma.strip()) if ma else None
        await self.show(ctx, ug.phapbao_screen, note)

    @commands.hybrid_command(name="linhthu", description="Linh thú")
    async def linhthu(self, ctx):
        await self.show(ctx, ug.linhthu_screen)

    @commands.hybrid_command(name="nghenghiep", description="20 nghề nghiệp & chế tạo")
    async def nghenghiep(self, ctx):
        await self.show(ctx, ug.nghenghiep_screen)


class WorldCog(GameCog, name="Thế giới"):
    @commands.hybrid_command(name="thegioi", description="Thế giới, thời tiết, sự kiện")
    async def thegioi(self, ctx):
        await self.show(ctx, uw.thegioi_screen)

    @commands.hybrid_command(name="bando", description="Bản đồ 72 khu vực")
    async def bando(self, ctx):
        await self.show(ctx, uw.bando_screen)

    @commands.hybrid_command(name="didi", description="Di chuyển đến khu vực")
    async def didi(self, ctx, *, khu_vuc: str):
        note = await self.game.world.travel(ctx.author.id, khu_vuc)
        await self.show(ctx, uw.bando_screen, None, note)

    @commands.hybrid_command(name="khampha", description="Khám phá khu vực hiện tại")
    async def khampha(self, ctx):
        await self.show(ctx, uw.khampha_screen)

    @commands.hybrid_command(name="bicanh", description="Vào bí cảnh khu vực (miễn phí 1 lần/ngày)")
    async def bicanh(self, ctx):
        await self.show(ctx, uw.bicanh_screen)

    @commands.hybrid_command(name="npc", description="NPC tại khu vực")
    async def npc(self, ctx, *, ten: str | None = None):
        nid = None
        if ten:
            nid = (await self.game.npcs.get(ten))["def"]["id"]
        await self.show(ctx, uw.npc_screen, nid)

    @commands.hybrid_command(name="daohuu", description="Quan hệ đạo hữu với NPC")
    async def daohuu(self, ctx):
        await self.show(ctx, uw.daohuu_screen)

    @commands.hybrid_group(name="thach", description="Thách đấu", invoke_without_command=True, fallback="khu_vuc")
    async def thach(self, ctx):
        await self.show(ctx, lambda g, u, gid: uw.fight_region_screen(g, u, gid))

    @thach.command(name="dau", description="Thách đấu: khu vực (không chỉ định) hoặc mời luận võ (PvP tự nguyện)")
    @app_commands.describe(doi_thu="Người được mời — họ phải chấp nhận")
    async def thach_dau(self, ctx, doi_thu: discord.Member | None = None):
        if doi_thu is None:
            await self.show(ctx, lambda g, u, gid: uw.fight_region_screen(g, u, gid))
            return
        e, view = await uw.duel_invite(self.game, ctx.author, doi_thu)
        await self.send_embed(ctx, e, view, content=doi_thu.mention)

    @commands.command(name="thachdau", hidden=True)
    async def thachdau(self, ctx, doi_thu: discord.Member | None = None):
        await self.thach_dau(ctx, doi_thu)

    @commands.hybrid_command(name="phoban", description="Phó bản tổ đội")
    async def phoban(self, ctx):
        await self.show(ctx, uw.phoban_screen)

    @commands.hybrid_command(name="boss", description="Boss nhiều giai đoạn")
    async def boss(self, ctx):
        await self.show(ctx, uw.boss_screen)


class SocialCog(GameCog, name="Xã hội & kinh tế"):
    @commands.hybrid_command(name="tongmon", description="Tông môn")
    async def tongmon(self, ctx):
        await self.show(ctx, uso.tongmon_screen)

    @commands.hybrid_command(name="cuahang", aliases=["shop"], description="Cửa hàng NPC")
    async def cuahang(self, ctx):
        await self.show(ctx, uso.cuahang_screen)

    @commands.hybrid_command(name="cho", description="Chợ người chơi")
    async def cho(self, ctx, *, tim: str | None = None):
        await self.show(ctx, uso.cho_screen, None, tim)

    @commands.hybrid_command(name="giaodich", description="Giao dịch trực tiếp (người nhận phải xác nhận)")
    @app_commands.describe(nguoi_nhan="Đối tác", vat_pham="Tên vật phẩm hoặc mã pháp bảo", so_luong="Số lượng", gia="Giá người nhận trả (0 = tặng)",
                           tien_te="linh_thach | linh_tinh")
    async def giaodich(self, ctx, nguoi_nhan: discord.Member, vat_pham: str, so_luong: int = 1, gia: int = 0, tien_te: str = "linh_thach"):
        if nguoi_nhan.bot:
            raise GameError("Không thể giao dịch với bot.")
        e, view = await uso.trade_offer(self.game, ctx.author, nguoi_nhan, vat_pham, so_luong, gia, tien_te)
        await self.send_embed(ctx, e, view, content=nguoi_nhan.mention)

    @commands.hybrid_command(name="nhiemvu", description="Nhiệm vụ")
    async def nhiemvu(self, ctx):
        await self.show(ctx, uso.nhiemvu_screen)

    @commands.hybrid_command(name="thanhtuu", description="Thành tựu")
    async def thanhtuu(self, ctx):
        await self.show(ctx, uso.thanhtuu_screen)

    @commands.hybrid_command(name="phucloi", description="Phúc lợi")
    async def phucloi(self, ctx):
        await self.show(ctx, uso.phucloi_screen)

    @commands.hybrid_command(name="diemdanh", description="Điểm danh hằng ngày")
    async def diemdanh(self, ctx):
        r = await self.game.welfare.checkin(ctx.author.id)
        await self.show(ctx, uso.phucloi_screen, [f"Điểm danh thành công — chuỗi {r['streak']} ngày"] + r["lines"])

    @commands.hybrid_command(name="thu", description="Thư tín")
    async def thu(self, ctx):
        await self.show(ctx, uso.thu_screen)

    @commands.hybrid_command(name="luanhoi", description="Luân hồi chuyển thế (có xác nhận)")
    async def luanhoi(self, ctx):
        await self.show(ctx, uso.luanhoi_screen)

    @commands.hybrid_command(name="chuyenthe", description="Luân hồi chuyển thế (alias)")
    async def chuyenthe(self, ctx):
        await self.show(ctx, uso.luanhoi_screen)


class VanDaoCog(GameCog, name="Vạn Vật Khai Đạo"):
    @commands.hybrid_command(name="linhvat", aliases=["lv"], description="Linh vật — vạn vật hữu linh")
    async def linhvat(self, ctx):
        await self.show(ctx, uv.linhvat_screen)

    @commands.hybrid_command(name="thiendao", aliases=["td"], description="Thiên Đạo: thiên luật, thiên mệnh, công đức")
    async def thiendao(self, ctx):
        await self.show(ctx, uv.thiendao_screen)

    @commands.hybrid_command(name="sangdao", description="Sáng đạo: cảnh giới tự sáng")
    async def sangdao(self, ctx):
        await self.show(ctx, uv.sangdao_screen)

    @commands.hybrid_command(name="sangtaocanhgioi", aliases=["stcg"], description="Tự sáng tạo cảnh giới")
    async def sangtaocanhgioi(self, ctx):
        await self.show(ctx, uv.sangtaocanhgioi_screen)

    @commands.hybrid_command(name="daothong", aliases=["dt"], description="Đạo thống: lập trường phái, học thuyết")
    async def daothong(self, ctx):
        await self.show(ctx, uv.daothong_screen)

    @commands.hybrid_command(name="thoikhong", aliases=["dongthoigian", "tk"], description="Dòng thời gian song song")
    async def thoikhong(self, ctx):
        await self.show(ctx, uv.thoikhong_screen)

    @commands.hybrid_command(name="nhanqua", aliases=["nq"], description="Nhân quả: Nhân Quả Ấn, lời hứa")
    async def nhanqua(self, ctx):
        await self.show(ctx, uv.nhanqua_screen)

    @commands.hybrid_command(name="catnhanqua", aliases=["cnq"], description="Cắt đứt nhân quả")
    async def catnhanqua(self, ctx):
        await self.show(ctx, uv.catnhanqua_screen)

    @commands.hybrid_command(name="daotang", description="Đạo Tàng: thư viện tri thức")
    async def daotang(self, ctx):
        await self.show(ctx, uv.daotang_screen)

    @commands.hybrid_command(name="bienniensu", aliases=["bns"], description="Đạo Giới Biên Niên Sử")
    async def bienniensu(self, ctx):
        await self.show(ctx, uv.bienniensu_screen)

    @commands.hybrid_command(name="luandao", aliases=["daotranh"], description="Mời người khác đạo thống luận đạo (cần đồng ý)")
    @app_commands.describe(doi_thu="Người được mời")
    async def luandao(self, ctx, doi_thu: discord.User):
        e, v = await uv.debate_invite(self.game, ctx.author, doi_thu)
        await self.send_embed(ctx, e, v)


class RewardCog(GameCog, name="Quà & đền bù"):
    @commands.hybrid_command(name="giftcode", aliases=["code"], description="Nhập giftcode")
    @app_commands.describe(ma="Mã quà tặng (để trống để mở hộp nhập)")
    async def giftcode(self, ctx, *, ma: str | None = None):
        if not ma:
            if ctx.interaction:
                await self.game.players.require(ctx.author.id)
                await ctx.interaction.response.send_modal(ur.code_modal(self.game, ctx.guild.id if ctx.guild else None))
                return
            await self.show(ctx, ur.code_screen)
            return
        res = await self.game.giftcodes.redeem(ctx.author.id, ma, ctx.guild.id if ctx.guild else None)
        await self.send_embed(ctx, ur.giftcode_result_embed(self.game, res))

    @commands.hybrid_command(name="denbu", description="Gói đền bù hiện hành")
    async def denbu(self, ctx):
        await self.show(ctx, ur.denbu_screen)

    @commands.hybrid_command(name="denbucu", description="Kho đền bù cũ")
    async def denbucu(self, ctx):
        await self.show(ctx, ur.denbucu_screen)

    @commands.hybrid_command(name="tilerot", aliases=["tlr", "droprate", "bangroi"],
                             description="Bảng tỉ lệ rơi vật phẩm: khám phá, chiến đấu, phó bản, boss, bí cảnh, tra từng vật phẩm")
    async def tilerot(self, ctx):
        await self.show(ctx, uo.drop_screen)

    @commands.hybrid_command(name="tuchat", aliases=["bangtuchat", "tc"],
                             description="Bảng tư chất: tỉ lệ linh căn (hạ → thiên phẩm), thể chất, tinh thuần, biến dị")
    async def tuchat(self, ctx):
        await self.show(ctx, uo.aptitude_screen)

    @commands.hybrid_command(name="hethan", aliases=["hh"], description="Gói đền bù, thư, hiệu ứng đã/sắp hết hạn")
    async def hethan(self, ctx):
        await self.show(ctx, ur.hethan_screen)

    @commands.hybrid_command(name="lichsudenbu", description="Lịch sử nhận đền bù")
    async def lichsudenbu(self, ctx):
        await self.show(ctx, ur.lichsudenbu_screen)


COGS = [CoreCog, CultivationCog, GearCog, WorldCog, SocialCog, VanDaoCog, RewardCog]


async def setup(bot):
    for c in COGS:
        await bot.add_cog(c(bot))
