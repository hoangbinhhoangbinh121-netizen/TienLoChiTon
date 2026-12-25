"""Sinh docs/TI_LE.md: bảng tỉ lệ rơi mọi vật phẩm + bảng tư chất, tính từ data/odds.json (giống lệnh ?tilerot / ?tuchat).

    python tools/gen_odds_doc.py
"""
from __future__ import annotations

import asyncio
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.core.config import Config  # noqa: E402
from bot.services.game import Game  # noqa: E402
from bot.services.odds import EXPLORE_LABEL, SOURCES, pct  # noqa: E402


async def build() -> str:
    c = Config()
    tmp = tempfile.mkdtemp()
    c.db_path, c.backup_dir = f"{tmp}/odds.db", f"{tmp}/b"
    g = Game(c)
    await g.start()
    try:
        reg, o = g.reg, g.odds
        G = reg.grades
        L = ["# Bảng tỉ lệ — Thái Sơ Đạo Giới", "",
             "Sinh tự động từ `data/odds.json` (cùng số liệu với lệnh `?tilerot`, `?tuchat`). Tỉ lệ là **mỗi lượt**, "
             "chưa tính buff rơi đồ cá nhân và sự kiện thế giới.", ""]
        L += ["## Tư chất linh căn", "", "| Phẩm | Số loại | Tổng tỉ lệ | Thiên Địa Dị Linh / Thượng Cổ Di Mạch | Tốc độ tu luyện |", "|---|---|---|---|---|"]
        boost = {s["grade"]["id"]: s["chance"] for s in o.root_grade_summary("thien_dia_di_linh")}
        for s in o.root_grade_summary():
            m = s["mult"]
            L.append(f"| {s['grade']['name']} | {s['count']} | {pct(s['chance'])} | {pct(boost[s['grade']['id']])} | ×{m[0]}" + (f"–×{m[1]}" if m[0] != m[1] else "") + " |")
        L += ["", "| Linh căn | Phẩm | Độ hiếm | Tỉ lệ | Hệ số | Thuộc tính | Tiến hóa |", "|---|---|---|---|---|---|---|"]
        for r in o.root_table():
            L.append(f"| {r['name']} | {r['grade']['name']} | {r['rarity']} | {pct(r['chance'])} | ×{r['mult']} | {', '.join(r['elements'])} | {r['evolve_to'] or '—'} |")
        oa = reg.odds["aptitude"]
        L += ["", f"Tinh thuần khi khai mở: {oa['purity'][0]}–{oa['purity'][1]}% (Thiên phẩm +{oa['special_purity_bonus']}%). "
              f"Biến dị: thức tỉnh khi phá hạn, {len(reg.mutations)} nhánh ngang nhau.", ""]
        L += ["## Thể chất khi nhập đạo", "", "| Thể chất | Bậc | Tỉ lệ | Cổ Tộc Hậu Duệ | Hệ số |", "|---|---|---|---|---|"]
        ct = {r["id"]: r["chance"] for r in o.body_table("co_toc_hau_due")}
        for r in o.body_table():
            L.append(f"| {r['name']} | {r['tier_name']} | {pct(r['chance'])} | {pct(ct[r['id']])} | ×{r['mult']} |")
        L += ["", "Thể chất bậc cao hơn chỉ đạt được bằng tiến hóa: " + ", ".join(b["name"] for b in o.evolved_bodies()) + ".", ""]
        L += ["## Khám phá (mỗi lần `?khampha`)", "", "| Kết quả | Tỉ lệ |", "|---|---|"]
        L += [f"| {EXPLORE_LABEL[k]} | {pct(p)} |" for k, p in o.explore_outcomes(reg.region_list[0]["id"])]
        ox, oc, osr = reg.odds["explore"], reg.odds["combat"], reg.odds["secret_realm"]
        L += ["", f"Thời tiết Lôi bạo: mảnh đạo lý +{ox['weather_bonus']['Lôi bạo']['fragment']}. "
              f"Thu thập: 1 trong {ox['common_slots']} tài nguyên thường; cơ duyên tài nguyên quý {pct(ox['rare_chance'])}.",
              f"Trận thắng: tài nguyên khu vực {pct(oc['region_item_chance'])}, nguyên liệu yêu thú {pct(oc['material_chance'])} "
              f"(phó bản ×{oc['mult']['dungeon']}, boss ×{oc['mult']['boss']}, bí cảnh ×{osr['drop_mult']}; tối đa 100%). "
              f"Bí cảnh: truyền thừa {pct(osr['legacy_chance'])}.", ""]
        ls = reg.odds["loot_sources"]
        L += ["## Bảng rơi thêm", "", "Mỗi bảng quay độc lập sau mỗi trận thắng (hoặc mỗi lần khám phá); vật phẩm chọn ngẫu nhiên theo phẩm hợp cấp quái.", "",
              "| Bảng | " + " | ".join(ls.values()) + " |", "|---|" + "---|" * len(ls)]
        for t in reg.odds["loot_tables"]:
            L.append(f"| {t['name']} | " + " | ".join(pct(t['chance'][k]) if k in t['chance'] else "—" for k in ls) + " |")
        L += [""]
        L += ["## Boss", "", "| Boss | Yêu cầu | Rơi | Tỉ lệ |", "|---|---|---|---|"]
        for b in sorted(reg.bosses.values(), key=lambda b: b["realm_req"]):
            for row in o.boss_drops(b):
                L.append(f"| {b['name']} | {reg.realm(b['realm_req'])['name']} | {row['label']} | {pct(row['chance'])} |")
        L += ["", "## Mọi vật phẩm rơi ngẫu nhiên", "", "| Vật phẩm | Phẩm | Độ hiếm | Tỉ lệ tốt nhất | Nơi tốt nhất | Số nơi rơi |", "|---|---|---|---|---|---|"]
        for r in o.item_summary():
            L.append(f"| {r['name']} | {G[r['grade']]} | {o.drop_rarity(r['best'])} | {pct(r['best'])} | {SOURCES[r['best_source']]}: {r['best_place']} | {r['places']} |")
        L += ["", "## Vật phẩm không rơi ngẫu nhiên", "", "| Vật phẩm | Phẩm | Nguồn |", "|---|---|---|"]
        other = o.other_sources()
        for it in sorted(o.unobtainable_by_drop(), key=lambda i: (i["grade"], i["name"])):
            L.append(f"| {it['name']} | {G[it['grade']]} | {', '.join(other.get(it['id'], [])) or 'Chưa có nguồn trong game (chỉ giao dịch / chợ)'} |")
        return "\n".join(L) + "\n"
    finally:
        await g.stop()


if __name__ == "__main__":
    out = ROOT / "docs" / "TI_LE.md"
    out.write_text(asyncio.run(build()), encoding="utf-8")
    print(f"→ {out}")
