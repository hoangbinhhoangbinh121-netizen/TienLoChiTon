"""Màn hình thế giới: thegioi, bando, khampha, bí cảnh, NPC, đạo hữu, chiến đấu (khu vực, boss, phó bản, PvP tự nguyện)."""
from __future__ import annotations

import asyncio
import logging

import discord

from ..core import bignum
from ..core.errors import GameError
from .battle import battle_screen
from .common import (OwnedView, Screen, add_field, attach_banner, embed, lines_block, reply_error, show)
from .registry import screen
from .screens import settings_of

log = logging.getLogger("thaiso.ui.world")


# ====================================================================== THẾ GIỚI
@screen("thegioi")
async def thegioi_screen(game, user, guild_id, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    w = game.world
    r = reg.regions[ctx.player["current_region"]]
    e = embed(game, f"Thế Giới · {r['name']}", "ui.world",
              desc=f"Tầng **{r['layer_name']}** · địa hình {r['terrain']} · thời tiết **{w.weather(r['id'])}**\n"
                   f"Linh khí {r['spirit_qi']} × {w.qi_modifier(r['id']):.2f} · nguy hiểm {r['danger']} · "
                   f"khai phá cộng đồng cấp {w.development.get(r['id'], 0)}")
    if note:
        add_field(e, "Diễn biến", lines_block(note if isinstance(note, list) else [note], 1000))
    add_field(e, "Tài nguyên", ", ".join(reg.items[i]["name"] for i in r["resources"][:6]))
    add_field(e, "Linh thú", ", ".join(reg.beasts[b]["name"] for b in r["beasts"]), True)
    add_field(e, "Bí cảnh", f"{r['secret_realm']['name']} (cần {reg.realm(r['secret_realm']['realm_req'])['name']})", True)
    evs = []
    for ev in w.active_events:
        d = reg.world_events[ev["event_key"]]
        where = reg.regions[ev["region_id"]]["name"] if ev["region_id"] else "toàn thế giới"
        evs.append(f"• **{d['name']}** tại {where} — kết thúc <t:{ev['end_ts']}:R>")
    add_field(e, "Sự kiện thế giới", "\n".join(evs) or "Thiên hạ thái bình")
    v = OwnedView(game, user.id, refresh=lambda: thegioi_screen(game, user, guild_id))

    async def explore(interaction):
        await show(interaction, await khampha_result(game, user, guild_id))

    async def fight(interaction):
        await show(interaction, await fight_region_screen(game, user, guild_id))

    async def secret(interaction):
        await show(interaction, await bicanh_screen(game, user, guild_id))

    async def mapv(interaction):
        await show(interaction, await bando_screen(game, user, guild_id))

    async def npcs(interaction):
        await show(interaction, await npc_screen(game, user, guild_id))

    async def join(interaction):
        await show(interaction, await thegioi_screen(game, user, guild_id, await game.world.join_event(user.id)))

    v.button("Khám phá", explore, emoji="🧭", style=discord.ButtonStyle.success, row=0)
    v.button("Chiến đấu", fight, emoji="⚔️", row=0)
    v.button("Bí cảnh", secret, emoji="🌀", row=0)
    v.button("Bản đồ", mapv, emoji="🗺️", row=1)
    v.button("NPC", npcs, emoji="🧙", row=1)
    v.button("Tham gia sự kiện", join, emoji="🎆", row=1)
    return Screen(e, v)


# ====================================================================== BẢN ĐỒ
@screen("bando")
async def bando_screen(game, user, guild_id, layer: int | None = None, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    cur = reg.regions[ctx.player["current_region"]]
    layer = cur["layer"] if layer is None else layer
    found = {r[0] for r in await game.db.fetchall("SELECT region_id FROM player_regions WHERE player_id=?", (user.id,))}
    regs = [r for r in reg.region_list if r["layer"] == layer]
    e = embed(game, f"Bản Đồ · {regs[0]['layer_name']}", "ui.map", desc=f"Đang ở **{cur['name']}** · đã khám phá {len(found)}/{len(reg.region_list)} khu vực")
    if note:
        add_field(e, "Hành trình", lines_block(note if isinstance(note, list) else [note], 1000))
    rows = []
    for r in regs:
        ok = game.world.can_enter(ctx.realm_idx, r)
        rows.append(f"{'📍' if r['id'] == cur['id'] else ('🟢' if r['id'] in found else ('⚪' if ok else '🔒'))} **{r['name']}** · "
                    f"linh khí {r['spirit_qi']} · {r['terrain']}" + ("" if ok else f" · cần {reg.realm(r['unlock']['realm'])['name']}"))
    add_field(e, "Khu vực", lines_block(rows, 1020))
    v = OwnedView(game, user.id, refresh=lambda: bando_screen(game, user, guild_id, layer))
    layers = sorted({(r["layer"], r["layer_name"]) for r in reg.region_list})

    async def pick_layer(interaction, values):
        await show(interaction, await bando_screen(game, user, guild_id, int(values[0])))

    v.select("Tầng thế giới…", [discord.SelectOption(label=n, value=str(i), default=i == layer) for i, n in layers], pick_layer, row=0)

    async def travel(interaction, values):
        await show(interaction, await bando_screen(game, user, guild_id, layer, await game.world.travel(user.id, values[0])))

    v.select("Di chuyển đến…", [discord.SelectOption(label=r["name"], value=r["id"], description=f"linh khí {r['spirit_qi']}")
                                for r in regs if game.world.can_enter(ctx.realm_idx, r) and r["id"] != cur["id"]][:25], travel, row=1)
    return Screen(e, v)


# ====================================================================== KHÁM PHÁ
async def khampha_result(game, user, guild_id) -> Screen:
    out = await game.world.explore(user.id)
    reg = game.reg
    r = out["region"]
    e = embed(game, f"Khám phá · {r['name']}", "ui.explore", desc=lines_block(out["lines"], 3000))
    v = OwnedView(game, user.id)

    async def again(interaction):
        await show(interaction, await khampha_result(game, user, guild_id))

    v.button("Khám phá tiếp", again, emoji="🧭", style=discord.ButtonStyle.success, row=0)
    enc = out.get("encounter")
    if enc:
        sp = reg.beasts[enc["species"]]

        async def bond(interaction):
            res = await game.beasts.bond(user.id, enc["species"], encounter_token=enc["token"])
            msg = (f"🐾 Kết duyên thành công với **{sp['name']}** (tính cách {res['personality']})!" if res["ok"]
                   else f"{sp['name']} bỏ chạy (tỉ lệ {res['rate']}%).")
            await show(interaction, await thegioi_screen(game, user, guild_id, msg))

        v.button(f"Kết duyên {sp['name']}"[:80], bond, emoji="🐾", row=0)
    if out.get("battle"):
        res = out["battle"]

        async def log_btn(interaction):
            await show(interaction, battle_screen(game, user.id, "Trận chiến khi khám phá", res.winner == 0, res.rounds, out["lines"], res.summary_hp()))
        v.button("Xem diễn biến", log_btn, emoji="📜", row=0)

    async def world(interaction):
        await show(interaction, await thegioi_screen(game, user, guild_id))
    v.button("Thế giới", world, emoji="🌏", row=1)
    return Screen(e, v)


@screen("khampha")
async def khampha_screen(game, user, guild_id) -> Screen:
    return await khampha_result(game, user, guild_id)


# ====================================================================== BÍ CẢNH
@screen("bicanh")
async def bicanh_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    out = await game.world.secret_realm(user.id)
    sr = out["secret"]
    scr = battle_screen(game, user.id, sr["name"], out["won"], out["rounds"],
                        out["lines"] + (["Tiêu hao 1 Chìa Khóa Bí Cảnh"] if out["used_key"] else ["Lượt miễn phí hôm nay"]),
                        compact=settings_of(ctx).get("compact", False))
    return attach_banner(game, scr, sr.get("banner"), settings_of(ctx))


async def fight_region_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    res, lines, enemy = await game.combat.fight_region(user.id)
    return battle_screen(game, user.id, f"Giao chiến · {enemy['name']}", res.winner == 0, res.rounds, lines, res.summary_hp(),
                         settings_of(ctx).get("compact", False))


# ====================================================================== BOSS
@screen("boss")
async def boss_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    e = embed(game, "Boss Thế Giới", "ui.boss", desc="Boss nhiều giai đoạn (cuồng bạo, pháp tướng). Hồi chiêu 10 phút mỗi boss.")
    for b in reg.bosses.values():
        add_field(e, f"{'🔓' if ctx.realm_idx >= b['realm_req'] else '🔒'} {b['name']}",
                  f"Cần {reg.realm(b['realm_req'])['name']} · {len(b['phases'])} giai đoạn · {reg.elements[b['element']]['name']}", True)
    v = OwnedView(game, user.id, refresh=lambda: boss_screen(game, user, guild_id))

    async def fight(interaction, values):
        res, lines, boss = await game.combat.fight_boss(user.id, values[0])
        scr = battle_screen(game, user.id, f"Boss · {boss['name']}", res.winner == 0, res.rounds, lines, res.summary_hp(),
                            settings_of(ctx).get("compact", False))
        await show(interaction, attach_banner(game, scr, boss.get("banner"), settings_of(ctx)))

    v.select("Khiêu chiến boss…", [discord.SelectOption(label=b["name"], value=b["id"], description=f"Cần {reg.realm(b['realm_req'])['name']}")
                                   for b in reg.bosses.values() if ctx.realm_idx >= b["realm_req"]], fight, row=0)
    return Screen(e, v)


# ====================================================================== PHÓ BẢN TỔ ĐỘI
class DungeonLobby(discord.ui.View):
    """Phòng chờ phó bản: ai cũng có thể bấm Tham gia (tự nguyện), chỉ trưởng nhóm được bắt đầu/giải tán."""

    def __init__(self, game, leader: discord.abc.User, dungeon: dict):
        super().__init__(timeout=300)
        self.game = game
        self.leader = leader
        self.d = dungeon
        self.members: dict[int, str] = {leader.id: leader.display_name}
        self.message: discord.Message | None = None
        self.started = False
        self.lock = asyncio.Lock()

    def render(self) -> discord.Embed:
        reg = self.game.reg
        e = embed(self.game, f"Phó Bản · {self.d['name']}", "ui.dungeon",
                  desc=f"Cần {reg.realm(self.d['realm_req'])['name']} · {self.d['waves']} đợt · boss {reg.bosses[self.d['boss']]['name']}\n"
                       f"Tổ đội {len(self.members)}/{self.d['max_party']} — bấm **Tham gia** để vào đội.")
        add_field(e, "Thành viên", "\n".join(f"{'👑' if k == self.leader.id else '•'} {n}" for k, n in self.members.items()))
        return e

    async def _safe(self, interaction, coro):
        try:
            await coro
        except GameError as err:
            await reply_error(interaction, self.game, err)
        except Exception:
            log.exception("dungeon lobby")
            await reply_error(interaction, self.game, GameError("Lỗi hệ thống, phó bản đã hủy an toàn."))

    @discord.ui.button(label="Tham gia", emoji="➕", style=discord.ButtonStyle.success)
    async def join(self, interaction: discord.Interaction, _b):
        async def run():
            if self.started:
                raise GameError("Phó bản đã bắt đầu.")
            if interaction.user.id in self.members:
                raise GameError("Đạo hữu đã ở trong đội.")
            if len(self.members) >= self.d["max_party"]:
                raise GameError("Tổ đội đã đủ người.")
            ctx = await self.game.players.load(interaction.user.id)
            if ctx.realm_idx < self.d["realm_req"]:
                raise GameError(f"Cần {self.game.reg.realm(self.d['realm_req'])['name']}.")
            self.members[interaction.user.id] = interaction.user.display_name
            await interaction.response.edit_message(embed=self.render(), view=self)
        await self._safe(interaction, run())

    @discord.ui.button(label="Rời đội", emoji="➖", style=discord.ButtonStyle.secondary)
    async def leave(self, interaction: discord.Interaction, _b):
        async def run():
            if interaction.user.id == self.leader.id:
                raise GameError("Trưởng nhóm hãy dùng Giải tán.")
            if self.members.pop(interaction.user.id, None) is None:
                raise GameError("Đạo hữu không ở trong đội.")
            await interaction.response.edit_message(embed=self.render(), view=self)
        await self._safe(interaction, run())

    @discord.ui.button(label="Bắt đầu", emoji="⚔️", style=discord.ButtonStyle.danger)
    async def start(self, interaction: discord.Interaction, _b):
        async def run():
            if interaction.user.id != self.leader.id:
                raise GameError("Chỉ trưởng nhóm được bắt đầu.")
            async with self.lock:
                if self.started:
                    raise GameError("Phó bản đã bắt đầu.")
                self.started = True
                try:
                    won, rounds, drops = await self.game.combat.dungeon(list(self.members), self.d["id"])
                except GameError:
                    self.started = False
                    raise
            self.stop()
            names = self.members
            lines = [f"**{names[pid]}**: " + (", ".join(ls) if ls else "—") for pid, ls in drops.items()]
            scr = battle_screen(self.game, self.leader.id, f"Phó Bản · {self.d['name']}", won, rounds, lines)
            await interaction.response.edit_message(embed=scr.embed, view=scr.view)
            scr.view.message = interaction.message
        await self._safe(interaction, run())

    @discord.ui.button(label="Giải tán", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def disband(self, interaction: discord.Interaction, _b):
        async def run():
            if interaction.user.id != self.leader.id:
                raise GameError("Chỉ trưởng nhóm được giải tán.")
            self.stop()
            await interaction.response.edit_message(content="Tổ đội đã giải tán.", embed=None, view=None)
        await self._safe(interaction, run())

    async def on_timeout(self):
        if self.message and not self.started:
            try:
                await self.message.edit(content="Phòng chờ hết hạn.", view=None)
            except discord.HTTPException:
                pass


@screen("phoban")
async def phoban_screen(game, user, guild_id) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    e = embed(game, "Phó Bản Tổ Đội", "ui.dungeon", desc="Chọn phó bản để mở phòng chờ. Người chơi khác tự nguyện bấm Tham gia.")
    ok = [d for d in reg.dungeons.values() if ctx.realm_idx >= d["realm_req"]]
    add_field(e, "Phó bản khả dụng", lines_block([f"• **{d['name']}** — {d['waves']} đợt, tối đa {d['max_party']} người" for d in ok], 1000) if ok else
              "Chưa đủ cảnh giới cho phó bản nào.")
    v = OwnedView(game, user.id)

    async def open_lobby(interaction, values):
        lobby = DungeonLobby(game, interaction.user, reg.dungeons[values[0]])
        await interaction.response.edit_message(embed=lobby.render(), view=lobby, attachments=[])
        lobby.message = interaction.message

    v.select("Mở phòng chờ…", [discord.SelectOption(label=d["name"], value=d["id"], description=f"Cần {reg.realm(d['realm_req'])['name']}")
                               for d in ok][:25], open_lobby, row=0)
    return Screen(e, v)


# ====================================================================== PVP TỰ NGUYỆN
class DuelInvite(discord.ui.View):
    """Lời mời luận võ: chỉ người được mời có thể chấp nhận/từ chối — không PvP cưỡng ép."""

    def __init__(self, game, challenger: discord.abc.User, target: discord.abc.User):
        super().__init__(timeout=120)
        self.game, self.a, self.b = game, challenger, target
        self.message: discord.Message | None = None
        self.done = False

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.b.id:
            await interaction.response.send_message("Chỉ người được mời mới có thể trả lời.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="Chấp nhận", emoji="⚔️", style=discord.ButtonStyle.success)
    async def accept(self, interaction: discord.Interaction, _b):
        if self.done:
            return
        self.done = True
        self.stop()
        try:
            res = await self.game.combat.pvp(self.a.id, self.b.id)
        except GameError as e:
            await reply_error(interaction, self.game, e)
            return
        winner = self.a if res.winner == 0 else self.b
        scr = battle_screen(self.game, self.a.id, f"Luận võ · {self.a.display_name} vs {self.b.display_name}", True, res.rounds,
                            [f"🏆 **{winner.display_name}** thắng (+2 Danh Vọng)"], res.summary_hp())
        await interaction.response.edit_message(content=None, embed=scr.embed, view=scr.view)
        scr.view.message = interaction.message

    @discord.ui.button(label="Từ chối", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def decline(self, interaction: discord.Interaction, _b):
        self.done = True
        self.stop()
        await interaction.response.edit_message(content=f"{self.b.display_name} đã từ chối lời mời luận võ.", embed=None, view=None)

    async def on_timeout(self):
        if self.message and not self.done:
            try:
                await self.message.edit(content="Lời mời luận võ đã hết hạn.", embed=None, view=None)
            except discord.HTTPException:
                pass


async def duel_invite(game, challenger, target) -> tuple[discord.Embed, DuelInvite]:
    if target.bot or target.id == challenger.id:
        raise GameError("Hãy mời một đạo hữu khác.")
    await game.players.require(challenger.id)
    if not await game.players.exists(target.id):
        raise GameError("Người được mời chưa nhập đạo.")
    e = embed(game, "Lời mời luận võ", "ui.battle", desc=f"{target.mention}, **{challenger.display_name}** mời đạo hữu luận võ.\n"
                                                         "Không mất tài nguyên, người thắng +2 Danh Vọng. Có thể từ chối.")
    return e, DuelInvite(game, challenger, target)


# ====================================================================== NPC
@screen("npc")
async def npc_screen(game, user, guild_id, npc_id: str | None = None, note=None) -> Screen:
    ctx = await game.players.load(user.id)
    reg = game.reg
    region = ctx.player["current_region"]
    here = await game.npcs.in_region(region)
    e = embed(game, f"NPC tại {reg.regions[region]['name']}", "ui.npc", desc="NPC tự tu luyện, giao dịch, di chuyển và kết giao theo thời gian.")
    if note:
        add_field(e, "Diễn biến", lines_block(note if isinstance(note, list) else [note], 1000))
    add_field(e, "Có mặt", lines_block([f"• **{reg.npcs[n['npc_id']]['name']}** · {reg.realm(n['realm_idx'])['name']} · đang {n['state']}"
                                         for n in here], 1000) if here else "Không có ai.")
    v = OwnedView(game, user.id, refresh=lambda: npc_screen(game, user, guild_id, npc_id))
    if npc_id:
        info = await game.npcs.get(npc_id)
        d, st = info["def"], info["state"]
        fav = await game.npcs.favor(game.db, npc_id, user.id)
        mem = await game.npcs.memories(npc_id, user.id, 3)
        req = game.npcs.npc_request(npc_id)
        add_field(e, f"{d['name']} · {d['personality']}",
                  f"Cảnh giới {reg.realm(st['realm_idx'])['name']} · nghề {reg.professions[d['profession']]['name'] if d['profession'] else '—'} · "
                  f"xuất thân {reg.origins[d['origin']]['name']}\nMục tiêu: {d['goal']} · tâm trạng {st['mood']} · danh vọng {st['reputation']}\n"
                  f"Hảo cảm với đạo hữu: **{fav}**\nNhờ vả hôm nay: {reg.items[req['item']]['name']} ×{req['qty']} → {bignum.fmt(req['reward'])} Linh Thạch\n"
                  f"Ký ức: " + (" · ".join(m["content"] for m in mem) or "chưa quen biết"))

        def mk(fn):
            async def cb(interaction):
                await show(interaction, await npc_screen(game, user, guild_id, npc_id, await fn()))
            return cb

        v.button("Trò chuyện", mk(lambda: game.npcs.talk(user.id, npc_id)), emoji="💬", row=1)
        v.button("Luận đạo", mk(lambda: game.npcs.debate(user.id, npc_id)), emoji="☯️", row=1)
        v.button("Giao nhờ vả", mk(lambda: game.npcs.deliver(user.id, npc_id)), emoji="📦", row=1)

        async def buy(interaction, values):
            await show(interaction, await npc_screen(game, user, guild_id, npc_id, await game.npcs.buy(user.id, npc_id, values[0], 1)))

        v.select("Mua của NPC…", [discord.SelectOption(label=reg.items[s["item"]]["name"], value=s["item"], description=f"{bignum.fmt(s['price'])} Linh Thạch")
                                  for s in {s["item"]: s for s in game.npcs.npc_stock(npc_id)}.values()], buy, row=2)
        inv = [r for r in await game.inventory.list(game.db, user.id) if not r["locked"] and reg.items.get(r["item_id"], {}).get("tradeable")]

        async def gift(interaction, values):
            await show(interaction, await npc_screen(game, user, guild_id, npc_id, await game.npcs.gift(user.id, npc_id, values[0], 1)))

        v.select("Tặng quà…", [discord.SelectOption(label=f"{reg.items[r['item_id']]['name']} ×{r['qty']}"[:100], value=r["item_id"]) for r in inv[:25]],
                 gift, row=3)

    async def pick(interaction, values):
        await show(interaction, await npc_screen(game, user, guild_id, values[0]))

    v.select("Chọn NPC…", [discord.SelectOption(label=reg.npcs[n["npc_id"]]["name"], value=n["npc_id"], default=n["npc_id"] == npc_id)
                           for n in here[:25]], pick, row=0)
    return Screen(e, v)


@screen("daohuu")
async def daohuu_screen(game, user, guild_id) -> Screen:
    await game.players.require(user.id)
    reg = game.reg
    fr = await game.npcs.friends(user.id)
    rows = []
    for f in fr:
        st = await game.db.fetchone("SELECT region_id, realm_idx FROM npcs WHERE npc_id=?", (f["npc_id"],))
        rows.append(f"• **{reg.npcs[f['npc_id']]['name']}** — hảo cảm {f['favor']} · {reg.realm(st['realm_idx'])['name']} · "
                    f"đang ở {reg.regions[st['region_id']]['name']}")
    e = embed(game, "Đạo Hữu (quan hệ NPC)", "ui.npc", desc=lines_block(rows, 3800) if rows else "Chưa kết giao ai. Hãy trò chuyện với NPC (`?npc`).")
    return Screen(e, OwnedView(game, user.id, refresh=lambda: daohuu_screen(game, user, guild_id)))
