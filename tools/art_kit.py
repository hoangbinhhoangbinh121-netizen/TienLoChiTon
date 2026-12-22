"""Xuất bộ tài liệu cho họa sĩ: danh sách từng emoji/banner (tên, ý nghĩa, gợi ý vẽ, file cần ghi đè),
bảng ảnh đánh số theo nhóm, khung lưới mẫu và ảnh hiện tại để vẽ đè.

    python tools/art_kit.py            → tạo thư mục art_kit/ và dist/thaiso_art_kit.zip
"""
from __future__ import annotations

import csv
import json
import shutil
import sys
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
OUT = ROOT / "art_kit"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"

CAT_VN = {
    "realm": "Đại cảnh giới", "gif": "GIF động cảnh giới", "substage": "Tiểu cảnh giới & phá hạn", "resource": "Tài nguyên",
    "technique": "Bí kíp công pháp", "artifact": "Pháp bảo", "herb": "Linh dược & đan dược", "beast": "Linh thú",
    "dao": "Đại đạo", "ui": "Giao diện", "btn": "Icon nút", "status": "Trạng thái",
}
CAT_ORDER = list(CAT_VN)
SLOT_VN = {"vu_khi": "vũ khí (kiếm/thương/đao)", "ho_than": "hộ thân (khiên/đạo bào)", "bao_vat": "bảo vật (hồ lô/bảo châu/chuông)",
           "phu_tro": "phụ trợ (phù lục/nhẫn/ngọc tỷ)"}
SUBSTAGE_VN = ["Sơ Khuyết", "Linh Thành", "Huyền Biến", "Đạo Mãn", "Cực Cảnh", "Phá Hạn"]
UI_VN = {
    "menu": "Menu chính / nhập đạo", "profile": "Hồ sơ", "stats": "Chỉ số", "title": "Danh hiệu", "cultivate": "Tu luyện",
    "closed_door": "Bế quan", "breakthrough": "Đột phá", "limit_break": "Phá hạn", "enlighten": "Ngộ đạo", "dao": "Đại đạo",
    "dao_seed": "Đạo chủng", "inner_world": "Nội cảnh", "technique": "Công pháp", "skill": "Thần thông", "artifact": "Pháp bảo",
    "beast": "Linh thú", "profession": "Nghề nghiệp", "world": "Thế giới", "map": "Bản đồ", "explore": "Khám phá", "sect": "Tông môn",
    "inventory": "Túi đồ", "quest": "Nhiệm vụ", "achievement": "Thành tựu", "welfare": "Phúc lợi", "mail": "Thư tín",
    "giftcode": "Nhập giftcode", "compensation": "Đền bù", "legacy_reward": "Đền bù cũ", "shop": "Cửa hàng", "market": "Chợ",
    "trade": "Giao dịch", "battle": "Chiến đấu", "boss": "Boss", "dungeon": "Phó bản", "npc": "NPC / đạo hữu",
    "reincarnation": "Luân hồi", "settings": "Cài đặt", "spirit_root": "Linh căn", "body": "Thể chất",
}
BTN_VN = {
    "prev": "Trang trước", "next": "Trang sau", "close": "Đóng / hủy", "refresh": "Làm mới", "home": "Về menu", "search": "Tìm kiếm",
    "plus": "Thêm / tăng", "minus": "Bớt / giảm", "check": "Xác nhận", "star": "Ưu tiên / nổi bật", "edit": "Sửa", "ban": "Cấm / chặn",
    "stop": "Dừng / vô hiệu", "lock": "Khóa", "hourglass": "Hết hạn / thời gian", "infinity": "Vĩnh viễn", "dna": "Huyết mạch / biến dị",
    "martial": "Võ đạo / luyện thể", "graduate": "Truyền thừa / đệ tử", "books": "Tàng kinh các", "scroll": "Lịch sử / cuộn ghi chép",
    "note": "Ghi chú / đơn", "calendar": "Điểm danh", "chat": "Luận đạo / trò chuyện", "horn": "Thông báo", "cabinet": "Lưu trữ",
    "shield": "Phòng thủ", "blood": "Huyết tế", "storm": "Thiên kiếp", "inbox": "Nhận tất cả", "save": "Sao lưu", "cloud": "Tải về / cài từ Drive", "gem": "Linh tinh / bảo vật",
    "medal": "Huân chương", "bank": "Bảo khố", "landscape": "Địa hình", "tree": "Linh mạch / cây", "grain": "Thu hoạch",
    "vortex": "Không gian / truyền tống", "event": "Sự kiện", "spark": "Linh quang",
}
STATUS_VN = {
    "success": "Thành công", "failed": "Thất bại", "buff": "Tăng ích", "debuff": "Suy yếu", "meridian": "Kinh mạch", "burn": "Thiêu đốt",
    "poison": "Trúng độc", "bleed": "Chảy máu", "freeze": "Đóng băng", "stun": "Choáng", "slow": "Làm chậm", "armor_break": "Phá giáp",
    "blind": "Mù", "silence": "Câm lặng", "regen": "Hồi phục", "shield": "Hộ thuẫn", "domain": "Đạo vực", "phap_tuong": "Pháp tướng",
    "fatigue": "Mệt mỏi (tu luyện quá mức)", "impurity": "Tạp chất", "locked": "Đã khóa", "unlocked": "Mở khóa", "sentient": "Pháp bảo có linh trí",
    "new": "Mới", "hot": "Nổi bật", "cooldown": "Hồi chiêu", "ready": "Sẵn sàng / làm mới", "warning": "Cảnh báo", "info": "Thông tin",
    "event": "Sự kiện",
}


def hexc(rgb) -> str:
    return "#%02X%02X%02X" % tuple(rgb[:3])


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from emoji_art import ELEMENT_COL, ERA_COL, GRADE_COL

    J = lambda n: json.loads((DATA / f"{n}.json").read_text(encoding="utf-8"))  # noqa: E731
    manifest = json.loads((ASSETS / "emoji_manifest.json").read_text(encoding="utf-8"))
    meta, realms, daos, items, beasts = J("meta"), J("realms"), J("daos"), J("items"), J("beasts")
    currencies, regions, inner, enemies = J("currencies"), J("regions"), J("inner_world"), J("enemies")
    grades = meta["grades"]
    el_vn = {e["id"]: e["name"] for e in meta["elements"]}
    items_by = {i["id"]: i for i in items}
    beasts_by = {b["id"]: b for b in beasts}
    realm_by_emoji = {r["emoji"]: r for r in realms}
    dao_by_emoji = {d["emoji"]: d for d in daos}
    cur_by = {c["id"]: c for c in currencies}
    # các khóa khác đang dùng chung hình này (alias) → cho họa sĩ biết icon đại diện cho những gì
    users: dict[str, list[str]] = {}
    for alias, target in manifest["aliases"].items():
        users.setdefault(target, []).append(alias)
    item_name = {i.get("emoji") or f"item.{i['id']}": i["name"] for i in items}
    beast_name = {b["emoji"]: b["name"] for b in beasts}

    rows = []
    elements = list(ELEMENT_COL)
    for order, (key, ic) in enumerate(manifest["icons"].items()):
        cat = ic["category"]
        stem = key.split(".", 1)[1]
        name, hint, col = stem, "", (200, 200, 200)
        if cat in ("realm", "gif"):
            r = realm_by_emoji[key] if cat == "realm" else realms[int(stem.split("_")[1])]
            name = r["name"] + (" (động)" if cat == "gif" else "")
            col = ERA_COL[r["era"]]
            hint = (f"Kỷ nguyên {r['era'] + 1} – {r['era_name']}, cảnh giới thứ {r['idx'] + 1}/36. Năng lực: {r['ability']}. "
                    "Gợi ý: pháp châu/pháp tướng trên đài sen, vòng phù văn; kỷ nguyên càng cao càng huyền ảo (mây → kiếm quang → linh hỏa → hư vô).")
            if cat == "gif":
                hint += " GIF lặp 8 khung, ~90ms/khung, ≤256KB, vòng phù văn xoay / hào quang nhấp nháy."
        elif cat == "substage":
            kind, i = stem.rsplit("_", 1)
            i = int(i)
            name = {"stage": f"Tiểu cảnh {SUBSTAGE_VN[i]}", "limit": f"Phá hạn mốc {i + 1}", "progress": f"Thanh tiến trình {i + 1}/6"}[kind]
            hint = {"stage": f"Huy hiệu tiểu cảnh giới bậc {i + 1}/6 ({SUBSTAGE_VN[i]}); số cánh/vạch tăng dần theo bậc.",
                    "limit": f"Ấn phá hạn bậc {i + 1}; tông đỏ rực, cảm giác vượt giới hạn.",
                    "progress": f"Vòng tiến trình đầy {i + 1}/6; dùng hiển thị tiến độ."}[kind]
            col = GRADE_COL[i * 2]
        elif cat == "resource":
            if stem in cur_by:
                name = cur_by[stem]["name"] + " (tiền tệ)"
                hint = "Đơn vị tài nguyên chính, hiện rất thường xuyên trong mọi embed – cần nhận diện rõ ở cỡ 22px."
            else:
                it = items_by[stem]
                name = it["name"]
                hint = f"{it['desc']} Phẩm {grades[it['grade']]}" + (f", hệ {el_vn.get(it.get('element'), '')}" if it.get("element") else "") + "."
                col = ELEMENT_COL.get(it.get("element", ""), GRADE_COL[it["grade"] % 12])
        elif cat == "technique":
            k = int(stem[1:])
            el = elements[k % 15]
            col = ELEMENT_COL[el]
            name = f"Bí kíp hệ {el_vn[el]} – mẫu {k // 15 + 1}"
            hint = "Biểu tượng công pháp/truyền thừa dùng chung (cuộn trục ngọc hoặc cổ thư). Mỗi mẫu cần khác nhau về bìa/ấn."
        elif cat == "artifact":
            it = items_by[stem]
            name = it["name"]
            col = ELEMENT_COL.get(it.get("element", "kim"), (200, 200, 200))
            kind = it["desc"].split("loại", 1)[-1].strip(" .") if "loại" in it["desc"] else ""
            hint = ((f"Vẽ đúng hình **{kind}** (hình hiện tại chỉ là mẫu chung theo ô trang bị). " if kind else "")
                    + f"Pháp bảo ô {SLOT_VN.get(it.get('slot'), it.get('slot'))}, phẩm {grades[it['grade']]}, hệ {el_vn.get(it.get('element'), '')}."
                    + (" Có linh trí – nên có mắt/hồn khí." if it.get("sentient") else "") + " Phẩm càng cao hào quang càng mạnh.")
        elif cat == "herb":
            it = items_by[stem]
            name = it["name"]
            pill = it["category"] == "dan_duoc"
            col = GRADE_COL[it["grade"] % 12] if pill else ELEMENT_COL.get(it.get("element", ""), GRADE_COL[it["grade"] % 12])
            hint = (f"{'Đan dược' if pill else 'Linh dược'} phẩm {grades[it['grade']]}. {it['desc']}"
                    + (" Gợi ý: viên đan bóng, đan văn, đan hỏa/mây." if pill else " Gợi ý: linh hoa/linh chi/nhân sâm/linh thảo có sương linh khí."))
        elif cat == "beast":
            b = beasts_by[stem]
            name = b["name"]
            col = ELEMENT_COL[b["element"]]
            hint = (f"Linh thú hệ {el_vn[b['element']]}, bậc {b['tier']}, dòng '{b['line']}' giai đoạn {b['stage']}"
                    + (f", sinh cảnh {', '.join(b['habitat'][:2])}" if isinstance(b.get("habitat"), list) else f", sinh cảnh {b.get('habitat', '')}")
                    + f". Huyết mạch: {b.get('bloodline', '')}. Vẽ chân dung đầu/thân, mắt phát sáng.")
        elif cat == "dao":
            d = dao_by_emoji[key]
            name = d["name"]
            col = ELEMENT_COL.get(d["element"], (200, 200, 200))
            hint = f"Nhóm {d['group_name']}, hệ {el_vn.get(d['element'], d['element'])}. Đạo ý: {d.get('intent', '')}. Dạng ấn tròn/đạo văn (thái cực, bát quái, tinh trận)."
        elif cat == "ui":
            name = UI_VN.get(stem, stem)
            hint = f"Nút/biểu tượng menu '{name}'. Phải đọc được ở cỡ nhỏ trên nút Discord (~20px)."
        elif cat == "btn":
            name = BTN_VN.get(stem, stem)
            hint = (f"Icon nút '{name}' dạng huy hiệu tròn (vành vàng, nền màu theo nhóm, ký hiệu sáng ở giữa). "
                    "Hiện trên nút Discord cỡ ~20px: ký hiệu phải to, đậm, ít chi tiết.")
        elif cat == "status":
            name = STATUS_VN.get(stem, stem)
            hint = f"Biểu tượng trạng thái '{name}', hình khối đơn giản, màu nổi bật."
        shared = [item_name.get(a) or beast_name.get(a) or a for a in users.get(key, [])]
        shared = [s for s in shared if s != name and not s.startswith(("realm.", "currency.", "substage.", "ui.", "status."))]
        rows.append({
            "cat": cat, "key": key, "file": "assets/" + ic["file"], "name": name, "hint": hint, "color": hexc(col),
            "format": "GIF 128×128 động" if ic["animated"] else "PNG 128×128 nền trong suốt",
            "shared": f"{len(shared)} mục: " + ", ".join(shared[:6]) + (" …" if len(shared) > 6 else "") if shared else "",
            "discord": ic["name"], "order": order,
        })
    rows.sort(key=lambda r: (CAT_ORDER.index(r["cat"]), r["order"]))
    for i, r in enumerate(rows, 1):
        r["stt"] = i

    # banners
    banners = []
    for r in realms:
        banners.append(("Cảnh giới", r["banner"], r["name"], f"Kỷ nguyên {r['era_name']}. {r['description'][:160]}", hexc(ERA_COL[r["era"]])))
    for s in inner["stages"]:
        banners.append(("Nội cảnh", s["banner"], s["name"], "Giai đoạn nội cảnh thế giới: không gian bên trong cơ thể tu sĩ, linh mạch, đạo thụ, tinh tú.", "#78A0E6"))
    for b in enemies["bosses"]:
        banners.append(("Boss", b["banner"], b["name"], f"Boss hệ {el_vn[b['element']]}, {len(b['phases'])} giai đoạn: "
                        + " → ".join(p["name"] for p in b["phases"]) + ".", hexc(ELEMENT_COL[b["element"]])))
    for reg in regions:
        sr = reg["secret_realm"]
        banners.append(("Bí cảnh", sr["banner"], sr["name"], f"Bí cảnh ở {reg['name']} ({reg['layer_name']}), địa hình {reg['terrain']}, "
                        f"hệ {', '.join(el_vn[e] for e in reg['elements'])}.", hexc(ELEMENT_COL[reg["elements"][0]])))

    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "bang_anh").mkdir(parents=True)

    # ---- CSV (mở bằng Excel/Google Sheets)
    with open(OUT / "danh_sach_emoji.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["STT", "Nhóm", "Tên", "File cần ghi đè", "Định dạng", "Màu chủ đạo", "Gợi ý vẽ", "Dùng chung cho", "Khóa emoji", "Tên emoji Discord"])
        for r in rows:
            w.writerow([r["stt"], CAT_VN[r["cat"]], r["name"], r["file"], r["format"], r["color"], r["hint"], r["shared"], r["key"], r["discord"]])
    with open(OUT / "danh_sach_banner.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["STT", "Loại", "Tên", "File cần ghi đè", "Định dạng", "Màu chủ đạo", "Nội dung"])
        for i, b in enumerate(banners, 1):
            w.writerow([f"B{i}", b[0], b[2], "assets/" + b[1], "PNG 16:9 (khuyên 1280×720)", b[4], b[3]])

    # ---- Markdown
    md = ["# DANH SÁCH ASSET CẦN VẼ — THÁI SƠ ĐẠO GIỚI", "",
          f"Tổng: **{len(rows)} emoji** + **{len(banners)} banner**. Số STT khớp với số in trên các bảng ảnh trong `bang_anh/`.", "",
          "| Nhóm | Số lượng | Bảng ảnh |", "|---|---|---|"]
    for cat in CAT_ORDER:
        n = sum(1 for r in rows if r["cat"] == cat)
        md.append(f"| {CAT_VN[cat]} | {n} | `bang_anh/{CAT_ORDER.index(cat) + 1:02d}_{cat}.png` |")
    md.append(f"| Banner 16:9 | {len(banners)} | `bang_anh/12_banner_*.png` |")
    for cat in CAT_ORDER:
        md += ["", f"## {CAT_VN[cat]}", "", "| STT | Tên | File cần ghi đè | Màu | Gợi ý vẽ | Dùng chung cho |", "|---|---|---|---|---|---|"]
        for r in rows:
            if r["cat"] == cat:
                md.append(f"| {r['stt']} | **{r['name']}** | `{r['file']}` | {r['color']} | {r['hint'].replace('|', '/')} | {r['shared'].replace('|', '/')} |")
    md += ["", "## Banner 16:9", "", "| STT | Loại | Tên | File cần ghi đè | Màu | Nội dung |", "|---|---|---|---|---|---|"]
    for i, b in enumerate(banners, 1):
        md.append(f"| B{i} | {b[0]} | **{b[2]}** | `assets/{b[1]}` | {b[4]} | {b[3].replace('|', '/')} |")
    (OUT / "DANH_SACH.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    # ---- bảng ảnh đánh số
    f_num, f_name, f_head = ImageFont.truetype(FONT_B, 15), ImageFont.truetype(FONT, 12), ImageFont.truetype(FONT_B, 26)
    cell_w, cell_h, cols = 168, 196, 8

    def wrap(text, width_px, font):
        words, lines, cur = text.split(), [], ""
        for w_ in words:
            t = (cur + " " + w_).strip()
            if font.getlength(t) <= width_px:
                cur = t
            else:
                lines.append(cur)
                cur = w_
        lines.append(cur)
        return lines[:2]

    for ci, cat in enumerate(CAT_ORDER):
        sel = [r for r in rows if r["cat"] == cat]
        nrows = (len(sel) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * cell_w, 60 + nrows * cell_h), (43, 45, 49, 255))
        d = ImageDraw.Draw(sheet)
        d.text((16, 14), f"{CAT_VN[cat]} — {len(sel)} emoji (STT {sel[0]['stt']}–{sel[-1]['stt']})", font=f_head, fill=(255, 236, 190))
        for i, r in enumerate(sel):
            x, y = (i % cols) * cell_w, 60 + (i // cols) * cell_h
            d.rectangle([x + 4, y + 4, x + cell_w - 4, y + cell_h - 4], outline=(70, 72, 80))
            im = Image.open(ROOT / r["file"])
            im.seek(0)
            sheet.alpha_composite(im.convert("RGBA"), (x + 20, y + 22))
            d.text((x + 10, y + 6), f"#{r['stt']}", font=f_num, fill=(255, 210, 120))
            for li, line in enumerate(wrap(r["name"], cell_w - 16, f_name)):
                d.text((x + 9, y + 154 + li * 15), line, font=f_name, fill=(235, 235, 240))
        sheet.convert("RGB").save(OUT / "bang_anh" / f"{ci + 1:02d}_{cat}.png", optimize=True)
    # banner: 4 cột × thumbnail 320×180
    bw, bh, bcols = 330, 214, 4
    for part in range(0, len(banners), 32):
        chunk = banners[part:part + 32]
        nrows = (len(chunk) + bcols - 1) // bcols
        sheet = Image.new("RGB", (bcols * bw, 60 + nrows * bh), (43, 45, 49))
        d = ImageDraw.Draw(sheet)
        d.text((16, 14), f"Banner 16:9 — B{part + 1}–B{part + len(chunk)}", font=f_head, fill=(255, 236, 190))
        for i, b in enumerate(chunk):
            x, y = (i % bcols) * bw, 60 + (i // bcols) * bh
            im = Image.open(ASSETS / b[1]).convert("RGB").resize((320, 180), Image.LANCZOS)
            sheet.paste(im, (x + 5, y + 5))
            d.text((x + 8, y + 188), f"B{part + i + 1} · {b[2]}"[:44], font=f_name, fill=(235, 235, 240))
        sheet.save(OUT / "bang_anh" / f"12_banner_{part // 32 + 1}.png", optimize=True)

    # ---- khung lưới mẫu để vẽ
    tpl = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    d = ImageDraw.Draw(tpl)
    for k in range(0, 128, 2):
        c = (255, 255, 255, 40) if k % 16 else (255, 255, 255, 90)
        d.line([(k, 0), (k, 127)], fill=c)
        d.line([(0, k), (127, k)], fill=c)
    d.rectangle([8, 8, 119, 119], outline=(255, 120, 120, 200))
    tpl.save(OUT / "khung_luoi_128.png")
    big = tpl.resize((1024, 1024), Image.NEAREST)
    big.save(OUT / "khung_luoi_128_phong_to_x8.png")
    bt = Image.new("RGBA", (1280, 720), (0, 0, 0, 0))
    d = ImageDraw.Draw(bt)
    d.rectangle([0, 720 - 150, 1279, 719], fill=(0, 0, 0, 90))
    d.rectangle([40, 40, 1239, 679], outline=(255, 120, 120, 200), width=2)
    d.text((48, 720 - 140), "Vùng chữ: bot không tự chèn chữ — tên có thể vẽ sẵn ở đây hoặc để trống", font=ImageFont.truetype(FONT, 22), fill=(255, 255, 255, 200))
    bt.save(OUT / "khung_banner_1280x720.png")

    # ---- hướng dẫn
    (OUT / "HUONG_DAN_VE.md").write_text(f"""# HƯỚNG DẪN VẼ ASSET — THÁI SƠ ĐẠO GIỚI

## Có gì trong bộ này
- `DANH_SACH.md` — danh sách từng emoji và banner: STT, tên, file cần ghi đè, màu chủ đạo, gợi ý vẽ, các vật phẩm dùng chung hình.
- `danh_sach_emoji.csv`, `danh_sach_banner.csv` — cùng nội dung, mở bằng Excel/Google Sheets để đánh dấu tiến độ.
- `bang_anh/` — bảng ảnh hiện tại theo nhóm, mỗi ô có số `#STT` khớp danh sách.
- `assets/emoji/...`, `assets/banners/...` — ảnh hiện tại đúng tên file. Vẽ đè lên các file này (giữ nguyên tên và thư mục).
- `khung_luoi_128.png` (và bản phóng ×8) — lưới 2px (64×64 ô) + vùng an toàn viền đỏ 8px. `khung_banner_1280x720.png` — khung banner.

## Quy cách bắt buộc (bot kiểm tra tự động)
| Loại | Kích thước | Định dạng | Ghi chú |
|---|---|---|---|
| Emoji tĩnh ({sum(1 for r in rows if r['cat'] != 'gif')}) | **128×128** | PNG, nền **trong suốt** | ≥3 màu, phải có cả điểm trong suốt hoàn toàn và điểm đặc hoàn toàn |
| Emoji GIF (36) | **128×128** | GIF động, ≥2 khung | **≤ 256 KB** (giới hạn Discord), nên ≤ 8–12 khung |
| Banner ({len(banners)}) | tỷ lệ **16:9** | PNG | khuyên 1280×720 (hiện tại 640×360, bot chấp nhận cả hai) |

## Phong cách
- Pixel art tiên hiệp phương Đông (Donghua): vẽ ở 64×64 rồi phóng ×2 NEAREST lên 128 (giữ cạnh pixel sắc), hoặc vẽ thẳng 128×128.
- Đổ bóng nhiều tông có lệch sắc: tối ngả tím lam, sáng ngả vàng ngọc; viền tối theo màu vật thể (không đen tuyền).
- Hiệu ứng đặc trưng: hào quang linh khí, tinh quang 4 cánh, tường vân, đài sen, phù văn, đan hỏa, kiếm khí.
- Dùng **màu chủ đạo** trong danh sách để nhóm cùng hệ/phẩm đồng bộ. Phẩm càng cao, hào quang càng mạnh.
- Nhìn rõ ở cỡ 22px (cỡ emoji trong tin nhắn Discord) — thu nhỏ để kiểm tra trước khi nộp.
- Không watermark, không sao chép nhân vật/logo Donghua có bản quyền, không dùng emoji Unicode làm hình.

## Ưu tiên vẽ (hiện nhiều nhất trong bot)
1. Tài nguyên tiền tệ (STT {next(r['stt'] for r in rows if r['cat'] == 'resource')}–{next(r['stt'] for r in rows if r['cat'] == 'resource') + 6}) và Giao diện (nhóm `ui`) — xuất hiện trên mọi embed/nút.
2. Trạng thái (`status`) và 36 Đại cảnh giới.
3. Đan dược, linh dược, pháp bảo, đại đạo, linh thú, bí kíp.
4. GIF và banner.

Có thể nộp dần từng phần: file nào chưa vẽ thì bot vẫn dùng hình hiện tại.

## Đưa hình vào bot
1. Chép thư mục `assets/` đã vẽ đè vào thư mục bot (ghi đè file cùng tên).
2. Kiểm tra quy cách: `python -m pytest tests/test_assets.py -q`
3. Đồng bộ lên Discord: `python -m tools.sync_emoji` (tự cập nhật emoji đã đổi, không upload trùng).
4. **Lưu ý:** không chạy lại `python tools/gen_assets.py` sau khi đã thay hình — lệnh đó vẽ lại bằng code và sẽ ghi đè tranh của bạn.
""", encoding="utf-8")

    # ---- ảnh hiện tại để vẽ đè
    shutil.copytree(ASSETS / "emoji", OUT / "assets" / "emoji")
    shutil.copytree(ASSETS / "banners", OUT / "assets" / "banners")

    dist = ROOT / "dist"
    dist.mkdir(exist_ok=True)
    zpath = dist / "thaiso_art_kit.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(OUT.rglob("*")):
            if p.is_file():
                z.write(p, Path("thaiso_art_kit") / p.relative_to(OUT))
    print(f"emoji: {len(rows)} banner: {len(banners)} → {zpath} ({zpath.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
