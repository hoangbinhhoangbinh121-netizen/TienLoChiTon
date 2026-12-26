"""Bảng tỉ lệ rơi vật phẩm (?tilerot) và bảng tư chất linh căn / thể chất (?tuchat). Ai cũng xem được, không cần nhập đạo."""
from __future__ import annotations

import discord

from ..core.text import normalize
from ..services.odds import EXPLORE_LABEL, SOURCES, pct
from .common import FOOTER, FormModal, OwnedView, Screen, add_field, embed, lines_block, show
from .registry import screen

PER_PAGE = 18
DROP_SECTIONS = {
    "tongquan": ("Tổng quan", "📋"), "khampha": ("Khám phá khu vực", "🧭"), "chiendau": ("Chiến đấu & phó bản", "⚔️"),
    "boss": ("Boss", "👹"), "bicanh": ("Bí cảnh", "🌀"), "tatca": ("Tất cả vật phẩm rơi", "📦"), "khac": ("Vật phẩm không rơi", "🏪"),
}
APT_SECTIONS = {"linhcan": ("Linh căn", "🌱"), "thechat": ("Thể chất", "💪"), "khac": ("Tinh thuần & biến dị", "🧬")}


async def _player_defaults(game, uid: int) -> tuple[str | None, str | None]:
    row = await game.db.fetchone("SELECT origin, current_region FROM players WHERE player_id=?", (uid,))
    return (row["origin"], row["current_region"]) if row else (None, None)


def _item(game, iid: str) -> str:
    it = game.reg.items[iid]
    return f"{game.emoji.item(it)} {it['name']} ({game.reg.grades[it['grade']]})"


def _rows_for(game, drops: dict[str, float]) -> list[str]:
    return [f"{_item(game, i)} — **{pct(p)}**" for i, p in sorted(drops.items(), key=lambda kv: (-kv[1], kv[0]))]


def _nav(v: OwnedView, page: int, total: int, go, row: int = 3) -> None:
    if total <= 1:
        return
    b1 = v.button("Trang trước", lambda i: go(i, page - 1), emoji="◀️", style=discord.ButtonStyle.secondary, row=row)
    b2 = v.button("Trang sau", lambda i: go(i, page + 1), emoji="▶️", style=discord.ButtonStyle.secondary, row=row)
    b1.disabled, b2.disabled = page <= 0, page >= total - 1


def _fields(e: discord.Embed, lines: list[str]) -> None:
    """Xếp dòng vào các field ≤1024 ký tự (giới hạn Discord)."""
    buf: list[str] = []
    for ln in lines:
        ln = ln[:1000]
        if buf and len("\n".join(buf + [ln])) > 1024:
            e.add_field(name="\u200b", value="\n".join(buf), inline=False)
            buf = []
        buf.append(ln or "\u200b")
    if buf:
        e.add_field(name="\u200b", value="\n".join(buf), inline=False)


def _paged(lines: list[str], page: int) -> tuple[list[str], int, int]:
    total = max(1, (len(lines) + PER_PAGE - 1) // PER_PAGE)
    page = max(0, min(page, total - 1))
    return lines[page * PER_PAGE:(page + 1) * PER_PAGE], page, total


# ====================================================================== ?tilerot
@screen("tilerot")
async def drop_screen(game, user, guild_id, section: str = "tongquan", region: str | None = None, page: int = 0,
                      note: str | None = None) -> Screen:
    reg, o = game.reg, game.odds
    _, cur_region = await _player_defaults(game, user.id)
    region = region if region in reg.regions else (cur_region or reg.region_list[0]["id"])
    rg = reg.regions[region]
    title, _ = DROP_SECTIONS.get(section, DROP_SECTIONS["tongquan"])
    e = embed(game, f"Tỉ lệ rơi · {title}", "ui.explore", desc=note or "")
    regional = section in ("khampha", "chiendau", "bicanh")
    lines: list[str] = []

    if section == "tongquan":
        ox, oc, osr = reg.odds["explore"], reg.odds["combat"], reg.odds["secret_realm"]
        add_field(e, "🧭 Mỗi lần ?khampha", lines_block([f"{EXPLORE_LABEL[k]}: **{pct(p)}**" for k, p in o.explore_outcomes(region)]))
        add_field(e, "Khi thu thập tài nguyên", f"1 trong {ox['common_slots']} tài nguyên thường ×{ox['resource_qty'][0]}–{ox['resource_qty'][1]}"
                  f" · thêm **{pct(ox['rare_chance'])}** cơ duyên 1 tài nguyên quý")
        add_field(e, "⚔️ Mỗi trận thắng", lines_block([
            f"Tài nguyên khu vực: **{pct(min(1, oc['region_item_chance']))}** (phó bản ×{oc['mult']['dungeon']}, boss ×{oc['mult']['boss']})",
            f"Nguyên liệu yêu thú: **{pct(min(1, oc['material_chance']))}** (phẩm theo cấp quái)",
            f"Linh thạch: {oc['stone_base']} × {oc['stone_growth']}^cấp quái (±20%)"]))
        add_field(e, "🌀 Bí cảnh (vượt đủ 3 tầng)", f"Rơi chiến đấu ×{osr['drop_mult']} · truyền thừa **{pct(osr['legacy_chance'])}** · 1 mảnh đạo lý")
        ls = reg.odds["loot_sources"]
        add_field(e, "🎁 Bảng rơi thêm (mỗi trận thắng / lần khám phá)", lines_block([
            f"**{t['name']}**: " + " · ".join(f"{ls[k]} {pct(v)}" for k, v in t["chance"].items()) for t in reg.odds["loot_tables"]])
            + "\nPhẩm vật phẩm theo cấp quái (cấp càng cao, phẩm càng cao).")
        n_drop = len(o.item_sources())
        add_field(e, "Thống kê", f"**{n_drop}** vật phẩm rơi ngẫu nhiên · **{len(reg.items) - n_drop}** vật phẩm lấy từ cửa hàng / chế tạo / nhiệm vụ / quà")
        add_field(e, "Ghi chú", f"Thiên Đạo đang chỉnh rơi đồ ×{game.heaven.law('roi_do'):.2f}, mảnh đạo ×{game.heaven.law('dao_ngo'):.2f}. " +
                  "Tỉ lệ là **mỗi lượt**, chưa tính buff rơi đồ (công pháp, linh thú đồng hành) và sự kiện thế giới. "
                  "Chọn mục bên dưới để xem chi tiết từng khu vực, boss, hoặc tra một vật phẩm.")
    elif section == "khampha":
        add_field(e, f"Kết quả khám phá · {rg['name']}", lines_block([f"{EXPLORE_LABEL[k]}: **{pct(p)}**" for k, p in o.explore_outcomes(region)]))
        lines = _rows_for(game, o.explore_drops(rg))
        e.description = (e.description + "\n" if e.description else "") + f"**Vật phẩm mỗi lần ?khampha tại {rg['name']}** (gồm trận gặp yêu thú, nếu thắng):"
    elif section == "chiendau":
        lines = [f"__**Đánh quái tại {rg['name']} (?thach dau / gặp khi khám phá)**__"] + _rows_for(game, o.region_fight_drops(rg))
        for d in reg.dungeons.values():
            if d["region"] == region:
                lines += ["", f"__**{d['name']}** (mỗi người, khi vượt phó bản)__"] + _rows_for(game, o.dungeon_drops(d))
    elif section == "bicanh":
        drops, lc, pool = o.secret_drops(rg)
        sr = rg["secret_realm"]
        lines = [f"__**{sr['name']}** · yêu cầu {reg.realm(sr['realm_req'])['name']}__"] + _rows_for(game, drops)
        lines += ["", f"__Truyền thừa: **{pct(lc)}** — 1 trong {len(pool)} cuốn__"] + [f"{_item(game, i['id'])} — **{pct(lc / len(pool))}**" for i in pool]
    elif section == "boss":
        for b in sorted(reg.bosses.values(), key=lambda b: b["realm_req"]):
            lines.append(f"__**{b['name']}** · yêu cầu {reg.realm(b['realm_req'])['name']}__")
            for row in o.boss_drops(b):
                lines.append(f"• {row['label']}: **{pct(row['chance'])}**")
            lines.append("")
    elif section == "tatca":
        for r in o.item_summary():
            lines.append(f"{_item(game, r['id'])} — **{pct(r['best'])}** · {o.drop_rarity(r['best'])} · "
                         f"{SOURCES[r['best_source']]}: {r['best_place']} (+{r['places'] - 1} nơi)")
        e.description = (e.description + "\n" if e.description else "") + "Mỗi vật phẩm: tỉ lệ cao nhất mỗi lượt và nơi rơi tốt nhất. Bấm **Tra vật phẩm** để xem mọi nơi rơi."
    elif section == "khac":
        other = o.other_sources()
        for it in sorted(o.unobtainable_by_drop(), key=lambda i: (i["grade"], i["name"])):
            src = ", ".join(other.get(it["id"], [])) or "Chưa có nguồn trong game (chỉ giao dịch / chợ)"
            lines.append(f"{_item(game, it['id'])} — {src}")

    shown, page, total = _paged(lines, page)
    _fields(e, shown)
    e.set_footer(text=f"{FOOTER} · Trang {page + 1}/{total}" if total > 1 else FOOTER)

    v = OwnedView(game, user.id, back=False)

    async def go(i, p, s=section, r=region):
        await show(i, await drop_screen(game, i.user, i.guild_id, s, r, p))

    opts = [discord.SelectOption(label=t, value=k, emoji=em, default=k == section) for k, (t, em) in DROP_SECTIONS.items()]
    v.select("Chọn bảng…", opts, lambda i, vals: go(i, 0, vals[0], region), row=0)
    if regional:
        layers = sorted({r["layer"] for r in reg.region_list})
        v.select("Tầng thế giới…", [discord.SelectOption(
            label=next(r["layer_name"] for r in reg.region_list if r["layer"] == L), value=str(L), default=L == rg["layer"]) for L in layers],
            lambda i, vals: go(i, 0, section, next(r["id"] for r in reg.region_list if r["layer"] == int(vals[0]))), row=1)
        v.select("Khu vực…", [discord.SelectOption(label=r["name"][:100], value=r["id"], default=r["id"] == region)
                              for r in reg.region_list if r["layer"] == rg["layer"]][:25],
                 lambda i, vals: go(i, 0, section, vals[0]), row=2)
    _nav(v, page, total, go)

    async def search(i):
        await i.response.send_modal(item_search_modal(game))

    v.button("Tra vật phẩm", search, emoji="🔍", style=discord.ButtonStyle.success, row=4)
    v.button("Bảng tư chất", lambda i: show_apt(i), emoji="🌱", style=discord.ButtonStyle.secondary, row=4)

    async def show_apt(i):
        await show(i, await aptitude_screen(game, i.user, i.guild_id))
    return Screen(e, v)


def find_items(game, query: str) -> list[dict]:
    """Khớp đúng tên/ID, hoặc chứa chuỗi tìm (bỏ dấu, không phân biệt hoa thường)."""
    q = normalize(query)
    items = list(game.reg.items.values())
    exact = [i for i in items if normalize(i["name"]) == q or i["id"] == query.strip()]
    return exact or [i for i in items if q and q in normalize(i["name"])]


def suggest_items(game, query: str, limit: int = 25) -> list[dict]:
    """Gợi ý gần đúng khi không khớp: ưu tiên tên chứa nhiều từ của chuỗi tìm, rồi độ giống ký tự."""
    import difflib
    q = normalize(query)
    words = [w for w in q.split() if len(w) > 1]
    scored = []
    for it in game.reg.items.values():
        n = normalize(it["name"])
        hit = sum(1 for w in words if w in n.split())
        ratio = difflib.SequenceMatcher(None, q, n).ratio()
        if hit >= max(1, len(words) - 1) or ratio >= 0.62:
            scored.append((hit, ratio, it))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2]["grade"]))
    return [x[2] for x in scored[:limit]]


def find_currencies(game, query: str) -> list[dict]:
    q = normalize(query)
    return [c for c in game.reg.currencies.values() if q and (normalize(c["name"]) in q or q in normalize(c["name"]))]


def currency_screen(game, user, cid: str) -> Screen:
    reg, o = game.reg, game.odds
    c = reg.currencies[cid]
    e = embed(game, f"Nguồn: {c['name']}", c.get("emoji") or "ui.inventory",
              desc=f"{game.emoji.get(c.get('emoji'))} **{c['name']}** là **tiền tệ** (không phải vật phẩm) — xem số dư trong `?hoso` / `?tuido`.")
    rows = []
    if cid == "linh_thach":
        oc = reg.odds["combat"]
        stones = dict(o.explore_outcomes(reg.region_list[0]["id"])).get("stones", 0)
        rows += [f"Khám phá: túi linh thạch **{pct(stones)}** mỗi lần (nhiều hơn ở tầng thế giới cao)",
                 f"Mọi trận thắng: **100%** — {oc['stone_base']} × {oc['stone_growth']}^cấp quái (phó bản ×{oc['mult']['dungeon']}, "
                 f"boss ×{oc['mult']['boss']}, bí cảnh ×{reg.odds['secret_realm']['drop_mult']})",
                 "Bán vật phẩm trên chợ / giao dịch, sự kiện thế giới"]
    src = set()
    for q in reg.quests.values():
        src |= {"Nhiệm vụ" for rw in q["rewards"] if rw.get("type") == "currency" and rw.get("key") == cid}
    for a in reg.achievements.values():
        src |= {"Thành tựu" for rw in a["rewards"] if rw.get("type") == "currency" and rw.get("key") == cid}
    for g in reg.rewards_config["giftcodes"]:
        src |= {"Giftcode" for rw in g["rewards"] if rw.get("type") == "currency" and rw.get("key") == cid}
    for t in reg.rewards_config["compensation_templates"]:
        src |= {"Đền bù" for rw in t["rewards"] if rw.get("type") == "currency" and rw.get("key") == cid}
    if src:
        rows.append("Phần thưởng: " + ", ".join(sorted(src)))
    bags = [i for i in reg.items.values() if (i.get("use") or {}).get("currency") == cid]
    if bags:
        rows.append("Mở vật phẩm: " + ", ".join(i["name"] for i in bags))
    add_field(e, "Cách có", lines_block(rows) or "Phần thưởng nhiệm vụ, phúc lợi, sự kiện")
    v = OwnedView(game, user.id, back=False)

    async def again(i):
        await i.response.send_modal(item_search_modal(game))

    v.button("Tra cái khác", again, emoji="🔍", style=discord.ButtonStyle.success)
    return Screen(e, v)


async def item_odds_screen(game, user, iid: str) -> Screen:
    o = game.odds
    it = game.reg.items[iid]
    e = embed(game, f"Nguồn: {it['name']}", "ui.inventory")
    e.color = game.reg.grade_colors[it["grade"]]
    e.description = f"{_item(game, iid)} · loại `{it['category']}`"
    src = o.item_sources().get(iid, [])
    if src:
        by: dict[str, list[str]] = {}
        for s, place, p in src:
            by.setdefault(s, []).append(f"{place}: **{pct(p)}**")
        for s, rows in by.items():
            add_field(e, f"{SOURCES[s]} ({len(rows)} nơi)", lines_block(rows[:12]) + (f"\n… và {len(rows) - 12} nơi khác" if len(rows) > 12 else ""))
        add_field(e, "Độ hiếm", f"{o.drop_rarity(src[0][2])} (tốt nhất {pct(src[0][2])} mỗi lượt)")
    other = o.other_sources().get(iid)
    if other:
        add_field(e, "Nguồn cố định", ", ".join(other))
    if not src and not other:
        add_field(e, "Nguồn", "Chưa có nguồn trong game (chỉ giao dịch / chợ).")
    v = OwnedView(game, user.id, back=False)

    async def back(i):
        await show(i, await drop_screen(game, i.user, i.guild_id, "tatca"))

    async def again(i):
        await i.response.send_modal(item_search_modal(game))

    v.button("Tra vật phẩm khác", again, emoji="🔍", style=discord.ButtonStyle.success)
    v.button("Bảng tỉ lệ", back, emoji="◀️")
    return Screen(e, v)


def item_search_modal(game) -> FormModal:
    async def submit(interaction: discord.Interaction, vals):
        q = vals["q"]
        nq = normalize(q)
        found, curs = find_items(game, q), find_currencies(game, q)
        exact_cur = [c for c in curs if normalize(c["name"]) == nq]
        exact_item = [i for i in found if normalize(i["name"]) == nq or i["id"] == q.strip()]
        if exact_cur and not exact_item:
            scr = currency_screen(game, interaction.user, exact_cur[0]["id"])
            return await interaction.response.send_message(embed=scr.embed, view=scr.view, ephemeral=True)
        if len(found) == 1 and not curs:
            scr = await item_odds_screen(game, interaction.user, found[0]["id"])
            return await interaction.response.send_message(embed=scr.embed, view=scr.view, ephemeral=True)
        fuzzy = not found
        if fuzzy:
            found = suggest_items(game, q, 25 - len(curs))
        if not found and not curs:
            from ..core.errors import GameError
            raise GameError(f"Không tìm thấy “{q}” — trong game không có vật phẩm hay tiền tệ nào tên như vậy.",
                            hint="Gõ một phần tên, ví dụ: `Tụ Linh`, `Yêu Đan`, `Linh Thạch`.")
        v = OwnedView(game, interaction.user.id, back=False)

        async def picked(i, values):
            val = values[0]
            if val.startswith("cur:"):
                return await show(i, currency_screen(game, i.user, val[4:]))
            await show(i, await item_odds_screen(game, i.user, val))

        opts = [discord.SelectOption(label=c["name"][:100], value=f"cur:{c['id']}", description="Tiền tệ") for c in curs]
        opts += [discord.SelectOption(label=i["name"][:100], value=i["id"], description=game.reg.grades[i["grade"]]) for i in found]
        v.select("Chọn…", opts[:25], picked)
        n = len(found) + len(curs)
        head = (f"Không có “{q}” trong game. **Có phải bạn tìm:**" if fuzzy else f"Có **{n}** kết quả khớp “{q}”"
                + (" (hiện 25 đầu tiên)." if n > 25 else "."))
        e = embed(game, "Kết quả tìm", "ui.inventory", desc=head + "\n" + "\n".join(f"• {o.label}" for o in opts[:10]))
        await interaction.response.send_message(embed=e, view=v, ephemeral=True)

    return FormModal(game, "Tra tỉ lệ rơi vật phẩm", [("q", "Tên vật phẩm / tiền tệ (gần đúng cũng được)", "Tụ Linh Đan", None, True, False)], submit)


# ====================================================================== ?tuchat
@screen("tuchat")
async def aptitude_screen(game, user, guild_id, section: str = "linhcan", origin: str | None = None, page: int = 0) -> Screen:
    reg, o = game.reg, game.odds
    oa = reg.odds["aptitude"]
    my_origin, _ = await _player_defaults(game, user.id)
    origin = origin if origin in reg.origins else my_origin
    oname = reg.origins[origin]["name"] if origin else "Mọi xuất thân (mặc định)"
    title, _ = APT_SECTIONS.get(section, APT_SECTIONS["linhcan"])
    e = embed(game, f"Bảng tư chất · {title}", "ui.spirit_root", desc=f"Xuất thân: **{oname}**")
    lines: list[str] = []
    if section == "linhcan":
        summ = o.root_grade_summary(origin)
        add_field(e, "Theo phẩm", lines_block([
            f"**{s['grade']['name']}** · {s['count']} loại · tổng **{pct(s['chance'])}** · tốc độ tu luyện ×{s['mult'][0]}"
            + (f"–×{s['mult'][1]}" if s['mult'][0] != s['mult'][1] else "") for s in summ]))
        if summ:
            e.color = summ[0]["grade"]["color"]
        cur = None
        for r in o.root_table(origin):
            if r["grade"]["id"] != cur:
                cur = r["grade"]["id"]
                lines.append(f"__**{r['grade']['name']}**__")
            evo = f" · tiến hóa → {r['evolve_to']}" if r["evolve_to"] else ""
            lines.append(f"{r['name']} — **{pct(r['chance'])}** · {r['rarity']} · ×{r['mult']} · {', '.join(r['elements'])}{evo}")
    elif section == "thechat":
        rows = o.body_table(origin)
        add_field(e, "Khi nhập đạo", lines_block([f"**{t}**: {pct(sum(r['chance'] for r in rows if r['tier_name'] == t))}"
                                                  for t in dict.fromkeys(r["tier_name"] for r in rows)]))
        lines = [f"{r['name']} ({r['tier_name']}) — **{pct(r['chance'])}** · ×{r['mult']} tu luyện"
                 + (f" · +{r['stat_pct']}% {r['stat']}" if r["stat_pct"] else "") for r in rows]
        lines += ["", "__**Chỉ đạt được bằng tiến hóa** (?thechat)__"] + [f"{b['name']} ({b['tier_name']}) · ×{b['mult']}" for b in o.evolved_bodies()]
    else:
        p = oa["purity"]
        add_field(e, "Tinh thuần khi khai mở", f"Ngẫu nhiên đều **{p[0]}–{p[1]}%**; linh căn đặc thù (Thiên phẩm) +{oa['special_purity_bonus']}% (tối đa 100%).")
        boosted = ", ".join(reg.origins[x]["name"] for x in oa["special_origins"])
        add_field(e, "Ưu thế xuất thân", f"{boosted}: tỉ lệ linh căn Thiên phẩm ×{oa['special_origin_mult']}.\n" +
                  "\n".join(f"{reg.origins[k]['name']}: tỉ lệ {oa['body_tier_names'][v['tier']]} ×{v['mult']}"
                            for k, v in oa["body_origin_bonus"].items()))
        n = len(reg.mutations)
        add_field(e, f"Biến dị ({n} nhánh)", f"Thức tỉnh khi **phá hạn** (?phahan) chọn được nhánh biến dị; mỗi nhánh 1/{n} ({pct(1 / n)}). "
                  "Mỗi nhân vật chỉ một biến dị.")
        lines = [f"{m['name']} — +{m['pct']}% {m['stat']}" + (f", +{m['cultivation_pct']}% tu luyện" if m.get("cultivation_pct") else "")
                 + f", −{m['drawback_pct']}% {m['drawback']}" for m in reg.mutations.values()]
        add_field(e, "Phân phẩm linh căn", "Theo hệ số tu luyện: " + " · ".join(f"{g['name']} ≥×{g['min_mult']}" for g in oa["grades"][1:]))

    shown, page, total = _paged(lines, page)
    _fields(e, shown)
    e.set_footer(text=f"{FOOTER} · Trang {page + 1}/{total}" if total > 1 else FOOTER)

    v = OwnedView(game, user.id, back=False)

    async def go(i, p, s=section, og=origin):
        await show(i, await aptitude_screen(game, i.user, i.guild_id, s, og, p))

    v.select("Chọn bảng…", [discord.SelectOption(label=t, value=k, emoji=em, default=k == section) for k, (t, em) in APT_SECTIONS.items()],
             lambda i, vals: go(i, 0, vals[0], origin), row=0)
    v.select("Xem theo xuất thân…", [discord.SelectOption(label=x["name"][:100], value=x["id"], default=x["id"] == origin)
                                      for x in reg.origins.values()][:25], lambda i, vals: go(i, 0, section, vals[0]), row=1)
    _nav(v, page, total, go, row=2)

    async def drops(i):
        await show(i, await drop_screen(game, i.user, i.guild_id))

    v.button("Bảng tỉ lệ rơi", drops, emoji="📦", style=discord.ButtonStyle.secondary, row=3)
    return Screen(e, v)
