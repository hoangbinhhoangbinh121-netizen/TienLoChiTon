"""Sinh toàn bộ data registry (JSON) cho Thái Sơ Đạo Giới.

Chạy: python -m tools.gen_data
Dữ liệu được sinh tất định (seed cố định) nên chạy lại cho kết quả giống hệt.
Các module game chỉ đọc JSON qua bot.core.registry, không hardcode dữ liệu.
"""
from __future__ import annotations

import json
import random
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_data_v11 as V11  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data"
RNG = random.Random(20261221)


def slug(text: str) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    norm = unicodedata.normalize("NFD", text)
    out = "".join(c for c in norm if unicodedata.category(c) != "Mn").lower()
    res = []
    for ch in out:
        res.append(ch if ch.isalnum() else "_")
    s = "".join(res)
    while "__" in s:
        s = s.replace("__", "_")
    return s.strip("_")


def dump(name: str, obj) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.json").write_text(json.dumps(obj, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- nền tảng
GRADES = ["Phàm", "Linh", "Huyền", "Địa", "Thiên", "Thánh", "Tiên", "Thần", "Đạo", "Hỗn Nguyên", "Thái Sơ", "Đạo Ngoại"]
GRADE_COLORS = [0x9E9E9E, 0x66BB6A, 0x42A5F5, 0xAB47BC, 0xFFA726, 0xEF5350, 0x26C6DA, 0xFFD54F,
                0xE0E0E0, 0x7E57C2, 0xFF7043, 0x212121]

ELEMENTS = [
    ("kim", "Kim", "⚔️"), ("moc", "Mộc", "🌿"), ("thuy", "Thủy", "💧"), ("hoa", "Hỏa", "🔥"),
    ("tho", "Thổ", "⛰️"), ("phong", "Phong", "🌪️"), ("loi", "Lôi", "⚡"), ("bang", "Băng", "❄️"),
    ("quang", "Quang", "☀️"), ("am", "Ám", "🌑"), ("khong_gian", "Không Gian", "🌀"),
    ("thoi_gian", "Thời Gian", "⏳"), ("sinh_menh", "Sinh Mệnh", "💚"), ("hu_vo", "Hư Vô", "🕳️"),
    ("hon_don", "Hỗn Độn", "🌌"),
]
EL_IDS = [e[0] for e in ELEMENTS]
EL_NAME = {e[0]: e[1] for e in ELEMENTS}
COUNTERS = {
    "kim": ["moc"], "moc": ["tho"], "tho": ["thuy"], "thuy": ["hoa"], "hoa": ["kim", "bang"],
    "phong": ["tho"], "loi": ["thuy", "phong"], "bang": ["phong", "moc"], "quang": ["am"],
    "am": ["quang", "sinh_menh"], "khong_gian": ["thoi_gian"], "thoi_gian": ["sinh_menh"],
    "sinh_menh": ["hu_vo"], "hu_vo": ["khong_gian"], "hon_don": ["hu_vo", "quang", "am"],
}
GENERATES = {
    "kim": "thuy", "thuy": "moc", "moc": "hoa", "hoa": "tho", "tho": "kim", "phong": "loi",
    "loi": "hoa", "bang": "thuy", "quang": "sinh_menh", "am": "hu_vo", "khong_gian": "thoi_gian",
    "thoi_gian": "khong_gian", "sinh_menh": "moc", "hu_vo": "hon_don", "hon_don": "khong_gian",
}

CURRENCIES = [
    {"id": "linh_thach", "name": "Linh Thạch", "emoji": "currency.spirit_stone", "tradeable": True},
    {"id": "linh_tinh", "name": "Linh Tinh", "emoji": "currency.spirit_crystal", "tradeable": True},
    {"id": "dao_tinh", "name": "Đạo Tinh", "emoji": "currency.dao_crystal", "tradeable": False},
    {"id": "thien_co", "name": "Thiên Cơ Điểm", "emoji": "currency.heaven_point", "tradeable": False},
    {"id": "cong_hien", "name": "Cống Hiến", "emoji": "currency.contribution", "tradeable": False},
    {"id": "danh_vong", "name": "Danh Vọng", "emoji": "currency.reputation", "tradeable": False},
    {"id": "ky_nguyen_an", "name": "Kỷ Nguyên Ấn", "emoji": "currency.era_seal", "tradeable": False},
]

# ---------------------------------------------------------------- cảnh giới
ERAS = [
    ("Khai Linh", "Thức tỉnh linh tính, khai mở thân thể phàm trần."),
    ("Thoát Phàm", "Thoát khỏi xiềng xích phàm thai, thần hồn chiếu rọi."),
    ("Chấp Đạo", "Nắm giữ quy luật, lấy đạo làm thân."),
    ("Sáng Thế", "Khai thiên lập địa, diễn hóa thế giới."),
    ("Siêu Nhiên", "Vượt ngoài nhân quả và thời không."),
    ("Đạo Ngoại", "Đứng ngoài đại đạo, một niệm thành vĩnh hằng."),
]
REALMS_RAW = [
    ("Khai Mệnh Cảnh", "Mở mệnh môn, dẫn linh khí đầu tiên nhập thể.", "Cảm ứng linh khí"),
    ("Tụ Linh Hải", "Linh khí hội tụ thành biển nhỏ nơi đan điền.", "Linh hải trữ lực"),
    ("Huyền Mạch Cảnh", "Kinh mạch hóa huyền, linh lực vận chuyển như sông.", "Huyền mạch tuần hoàn"),
    ("Chú Đạo Thai", "Đúc đạo thai, gieo nền móng cho đại đạo.", "Đạo thai hộ thể"),
    ("Linh Tướng Cảnh", "Linh lực ngưng thành tướng, hiển hóa ngoại tượng.", "Linh tướng hiển hóa"),
    ("Vạn Tượng Cảnh", "Dung nạp vạn tượng thiên địa vào bản thân.", "Vạn tượng quy tâm"),
    ("Chiếu Thần Cảnh", "Thần hồn soi chiếu, nhìn thấu hư thực.", "Thần chiếu bát phương"),
    ("Vô Cấu Cảnh", "Gột sạch cấu uế, thân tâm thuần tịnh.", "Vô cấu bất nhiễm"),
    ("Hư Mệnh Cảnh", "Mệnh số hóa hư, vận mệnh bắt đầu lay động.", "Hư mệnh nghịch vận"),
    ("Thiên Tâm Cảnh", "Lấy tâm hợp thiên, tâm động thiên động.", "Thiên tâm cộng hưởng"),
    ("Hóa Giới Cảnh", "Hóa thân thành giới, nội cảnh thành hình.", "Thân hóa tiểu giới"),
    ("Bất Hủ Linh Cảnh", "Linh thể bất hủ, vạn kiếp khó diệt.", "Bất hủ linh thân"),
    ("Kiến Đạo Cảnh", "Tận mắt thấy đạo, quy luật hiện hình.", "Kiến đạo chân hình"),
    ("Khắc Luật Cảnh", "Khắc quy luật lên thân, tay nắm thiên luật.", "Khắc luật thành văn"),
    ("Ngự Tắc Cảnh", "Ngự sử pháp tắc như tay chân.", "Ngự tắc tùy tâm"),
    ("Đạo Vực Cảnh", "Đạo vực triển khai, trong vực ta là chủ.", "Đạo vực giáng lâm"),
    ("Vạn Pháp Quy Nhất", "Vạn pháp quy về một, đạo thể viên dung.", "Vạn pháp hợp nhất"),
    ("Vô Tướng Đạo Chủ", "Đạo không còn tướng, ta tức là đạo.", "Vô tướng vô cực"),
    ("Khai Thiên Cảnh", "Một niệm khai thiên, tách hỗn độn.", "Khai thiên nhất kích"),
    ("Diễn Giới Cảnh", "Diễn hóa thế giới, sinh linh nảy nở.", "Diễn giới sinh linh"),
    ("Chưởng Mệnh Cảnh", "Chưởng khống mệnh vận chúng sinh.", "Chưởng mệnh thiên hạ"),
    ("Vạn Giới Chi Chủ", "Làm chủ vạn giới, quy tắc tuân lệnh.", "Vạn giới triều bái"),
    ("Kỷ Nguyên Cảnh", "Một thân gánh một kỷ nguyên.", "Kỷ nguyên trấn áp"),
    ("Thái Sơ Đạo Tổ", "Trở về thái sơ, làm tổ của đạo.", "Thái sơ đạo quang"),
    ("Ly Nhân Quả", "Cắt đứt nhân quả, không còn bị ràng buộc.", "Đoạn nhân quả tuyến"),
    ("Tuyệt Thời Không", "Thời không đoạn tuyệt, đứng ngoài dòng chảy.", "Thời không tĩnh chỉ"),
    ("Vô Danh Cảnh", "Không thể gọi tên, không thể ghi nhớ.", "Vô danh vô tích"),
    ("Bỉ Ngạn Cảnh", "Đặt chân bờ bên kia của đại đạo.", "Đăng lâm bỉ ngạn"),
    ("Siêu Kỷ Nguyên", "Vượt trên mọi kỷ nguyên tuần hoàn.", "Siêu việt luân hồi"),
    ("Bất Khả Định Cảnh", "Không thể định nghĩa, không thể đo lường.", "Bất khả định tướng"),
    ("Ngoại Đạo Cảnh", "Bước ra ngoài đại đạo.", "Ngoại đạo hành tẩu"),
    ("Vô Chung Cảnh", "Không có điểm kết thúc.", "Vô chung bất tận"),
    ("Nguyên Sơ Chi Ngoại", "Ngoài cả điểm khởi nguyên.", "Siêu nguyên sơ"),
    ("Vạn Hữu Quy Tịch", "Vạn hữu đều quy về tịch diệt.", "Quy tịch vạn hữu"),
    ("Đạo Bất Khả Danh", "Đạo khả đạo phi thường đạo.", "Bất khả danh trạng"),
    ("Nhất Niệm Vĩnh Hằng", "Một niệm tức vĩnh hằng.", "Nhất niệm vĩnh hằng"),
]
MECHANICS = [
    ("khai_mach", "Mỗi kinh mạch khai mở tăng mạnh hiệu suất."),
    ("tu_linh", "Hiệu suất phụ thuộc mạnh vào linh khí khu vực."),
    ("huyen_mach", "Cấp kinh mạch nhân đôi giá trị."),
    ("dao_thai", "Giai đoạn đạo chủng khuếch đại tu luyện."),
    ("linh_tuong", "Thuần thục công pháp khuếch đại tu luyện."),
    ("van_tuong", "Số đại đạo lĩnh ngộ càng nhiều càng nhanh."),
    ("chieu_than", "Thần hồn quyết định hiệu suất."),
    ("vo_cau", "Tạp chất càng ít, tu luyện càng nhanh."),
    ("hu_menh", "Khí vận tạo dao động lớn."),
    ("thien_tam", "Đạo tâm quyết định hiệu suất."),
    ("hoa_gioi", "Nội cảnh quyết định hiệu suất."),
    ("bat_hu", "Thể chất quyết định hiệu suất."),
]
SUBSTAGES_DEFAULT = ["Sơ Khuyết", "Linh Thành", "Huyền Biến", "Đạo Mãn", "Cực Cảnh", "Phá Hạn"]
SUBSTAGES_ERA = {
    4: ["Đoạn Tuyến I", "Đoạn Tuyến II", "Đoạn Tuyến III", "Đoạn Tuyến Viên Mãn", "Cực Cảnh", "Phá Hạn"],
    5: ["Hư Ảnh", "Thực Tướng", "Vô Tướng", "Quy Nhất", "Cực Cảnh", "Phá Hạn"],
}

# (yêu cầu đặc thù đột phá theo cảnh giới) — mỗi cảnh giới một tổ hợp riêng
REALM_TRIALS = [
    [("meridians_open", 2)],
    [("meridians_open", 4), ("combat_guardian", 1)],
    [("meridians_open", 6), ("technique_mastery", 2)],
    [("dao_seed_stage", 2), ("main_dao_level", 1)],
    [("technique_mastery", 3), ("combat_guardian", 1)],
    [("daos_count", 3), ("regions_discovered", 6)],
    [("tribulation", 1), ("stat_than_hon", 60)],
    [("impurity_max", 20), ("dao_seed_stage", 3)],
    [("stat_khi_van", 30), ("npc_favor", 30)],
    [("stat_dao_tam", 70), ("fragments_combined", 8)],
    [("inner_world_stage", 2), ("combat_guardian", 1)],
    [("tribulation", 1), ("stat_the_chat", 90)],
    [("main_dao_level", 3), ("regions_discovered", 14)],
    [("dao_inscriptions", 2), ("profession_level", 8)],
    [("main_dao_level", 4), ("combat_guardian", 1)],
    [("inner_world_stage", 3), ("dao_seed_stage", 4)],
    [("daos_count", 6), ("technique_mastery", 4)],
    [("tribulation", 1), ("main_dao_level", 5)],
    [("inner_world_stage", 4), ("combat_guardian", 1)],
    [("profession_level", 15), ("beast_level", 30)],
    [("stat_khi_van", 80), ("npc_favor", 60)],
    [("regions_discovered", 30), ("daos_count", 9)],
    [("tribulation", 1), ("inner_world_stage", 5)],
    [("dao_seed_stage", 6), ("main_dao_level", 6)],
    [("karma_abs_max", 50), ("fragments_combined", 40)],
    [("combat_guardian", 1), ("stat_than_hon", 400)],
    [("dao_inscriptions", 6), ("main_dao_level", 7)],
    [("inner_world_stage", 6), ("tribulation", 1)],
    [("dao_seed_stage", 7), ("daos_count", 12)],
    [("profession_level", 25), ("combat_guardian", 1)],
    [("main_dao_level", 8), ("tribulation", 1)],
    [("inner_world_stage", 7), ("regions_discovered", 60)],
    [("dao_seed_stage", 8), ("combat_guardian", 1)],
    [("daos_count", 18), ("stat_dao_tam", 900)],
    [("main_dao_level", 9), ("tribulation", 1)],
    [("inner_world_stage", 8), ("combat_guardian", 1)],
]
REALM_COLORS = [0x8D6E63, 0x4FC3F7, 0xFFB74D, 0xBA68C8, 0xEF5350, 0x37474F]


def realm_tu_vi_base(idx: int) -> str:
    # 600 * 3.5^idx, số nguyên chính xác (vượt int64 ở cảnh giới cao)
    return str(600 * (35 ** idx) // (10 ** idx))


def gen_realms(items_realm_mat: list[str]):
    realms = []
    for i, (name, desc, ability) in enumerate(REALMS_RAW):
        era = i // 6
        mech = MECHANICS[(i + era) % len(MECHANICS)][0]
        reqs = [{"type": t, "value": v} for t, v in REALM_TRIALS[i]]
        resources = [
            {"item": items_realm_mat[i], "qty": 1 + i // 6},
            {"currency": "linh_thach", "amount": str(500 * (3 ** min(i, 30)) // (2 ** min(i, 30)) * (i + 1))},
        ]
        if i >= 6:
            resources.append({"currency": "linh_tinh", "amount": str(20 * (i - 5) ** 2)})
        if i >= 18:
            resources.append({"currency": "dao_tinh", "amount": str(2 * (i - 17))})
        if i >= 24:
            resources.append({"currency": "ky_nguyen_an", "amount": str(i - 23)})
        realms.append({
            "id": slug(name), "idx": i, "name": name, "era": era, "era_name": ERAS[era][0],
            "emoji": f"realm.{slug(name)}", "banner": f"banners/realm_{i:02d}.png",
            "color": REALM_COLORS[era], "description": desc, "ability": ability,
            "mechanic": mech, "progress_mode": ["standard", "standard", "standard", "standard", "nhan_qua_tuyen", "vo_tuong"][era],
            "substages": SUBSTAGES_ERA.get(era, SUBSTAGES_DEFAULT),
            "tu_vi_base": realm_tu_vi_base(i),
            "foundation_req": 10 + i * 8 + (i // 6) * 15,
            "dao_tam_req": 5 + i * 6,
            "cam_ngo_req": 3 * i * i // 2 + 2 * i,
            "requirements": reqs,
            "resources": resources,
            "base_success": max(35, 92 - i * 2),
            "power_cap": round(1.0 + i * 0.55 + (i // 6) * 1.5, 2),
            "stat_gain": {"linh_luc": 10 + 6 * i, "than_hon": 3 + 3 * i, "the_chat": 3 + 3 * i,
                          "ngo_tinh": 1 + i // 3, "dao_tam": 2 + i // 2, "khi_van": 1 + i // 4},
            "unlocks": {"layer": min(5, i // 6), "max_techniques": 2 + i // 4, "skill_slots": min(6, 2 + i // 6),
                        "features": [f for f, need in [("bequan", 0), ("ngodao", 0), ("phahan", 2), ("noicanh", 3),
                                                      ("tongmon_create", 6), ("phap_tuong", 9), ("dao_vuc", 15),
                                                      ("sang_tao_cong_phap", 12)] if need == i]},
            "compatible_grades": [max(0, i // 3 - 1), min(11, i // 3 + 1)],
            "ascend_effect": f"Thiên địa chấn động, {ability.lower()} hiển hiện.",
            "special_resource": items_realm_mat[i],
            "guardian": f"guardian_{i:02d}",
        })
    return realms


# ---------------------------------------------------------------- đại đạo (108)
DAO_GROUPS = [
    ("nguyen_to", "Nguyên tố", ["Kim Phong", "Mộc Sinh", "Thủy Nhu", "Hỏa Diễm", "Thổ Hậu", "Phong Hành", "Lôi Đình", "Băng Phách", "Ngũ Hành"]),
    ("thien_tuong", "Thiên tượng", ["Nhật Diệu", "Nguyệt Hoa", "Tinh Thần", "Vân Vũ", "Sương Tuyết", "Cực Quang", "Lưu Tinh", "Thiên Lôi", "Tứ Quý"]),
    ("sinh_menh", "Sinh mệnh", ["Sinh Cơ", "Huyết Mạch", "Tái Sinh", "Thảo Mộc", "Thú Linh", "Trường Thọ", "Hóa Sinh", "Cốt Nhục", "Vạn Linh"]),
    ("than_hon", "Thần hồn", ["Thần Niệm", "Mộng Cảnh", "Ảo Thuật", "Tâm Kính", "Hồn Lực", "Ý Chí", "Tịch Tĩnh", "Thất Tình", "Thần Thức"]),
    ("khong_gian", "Không gian", ["Không Gian", "Thuấn Di", "Phong Ấn", "Trận Đạo", "Hư Không", "Giới Bích", "Thứ Nguyên", "Na Di", "Tụ Lý Càn Khôn"]),
    ("thoi_gian", "Thời gian", ["Thời Gian", "Quá Khứ", "Hiện Tại", "Tương Lai", "Tuế Nguyệt", "Luân Chuyển", "Đình Trệ", "Gia Tốc", "Vĩnh Hằng"]),
    ("nhan_qua", "Nhân quả", ["Nhân Quả", "Báo Ứng", "Nghiệp Lực", "Duyên Phận", "Thệ Ước", "Khế Ước", "Đoạn Tuyến", "Luân Hồi", "Công Đức"]),
    ("van_menh", "Vận mệnh", ["Vận Mệnh", "Khí Vận", "Thiên Cơ", "Bói Toán", "May Rủi", "Thiên Mệnh", "Nghịch Mệnh", "Số Kiếp", "Chiêm Tinh"]),
    ("tao_hoa", "Tạo hóa", ["Tạo Hóa", "Luyện Khí", "Đan Đạo", "Phù Văn", "Khôi Lỗi", "Diễn Hóa", "Sáng Tạo", "Vạn Pháp", "Đạo Văn"]),
    ("huy_diet", "Hủy diệt", ["Hủy Diệt", "Sát Lục", "Kiếm Đạo", "Đao Đạo", "Phá Diệt", "Tịch Diệt", "Băng Hoại", "Tử Vong", "Chiến Ý"]),
    ("hon_don", "Hỗn độn", ["Hỗn Độn", "Hư Vô", "Âm Dương", "Thái Cực", "Nguyên Sơ", "Hồng Mông", "Vô Cực", "Hỗn Nguyên", "Thái Sơ"]),
    ("sieu_nhien", "Siêu nhiên", ["Siêu Thoát", "Bỉ Ngạn", "Vô Danh", "Bất Khả Tri", "Ngoại Đạo", "Vô Chung", "Quy Tịch", "Nhất Niệm", "Vô Thượng"]),
]
DAO_LEVELS = ["Sơ Khuy", "Nhập Môn", "Tiểu Thành", "Đại Thành", "Viên Mãn", "Đạo Văn", "Đạo Ý", "Đạo Vực", "Đạo Tâm", "Hợp Đạo"]
GROUP_ELEMENT = {"nguyen_to": None, "thien_tuong": "quang", "sinh_menh": "sinh_menh", "than_hon": "am",
                 "khong_gian": "khong_gian", "thoi_gian": "thoi_gian", "nhan_qua": "hu_vo", "van_menh": "quang",
                 "tao_hoa": "hoa", "huy_diet": "kim", "hon_don": "hon_don", "sieu_nhien": "hu_vo"}
GROUP_RELATIONS = {  # tương sinh / tương khắc giữa nhóm
    "nguyen_to": ("thien_tuong", "hon_don"), "thien_tuong": ("sinh_menh", "huy_diet"),
    "sinh_menh": ("tao_hoa", "huy_diet"), "than_hon": ("van_menh", "hon_don"),
    "khong_gian": ("thoi_gian", "huy_diet"), "thoi_gian": ("nhan_qua", "khong_gian"),
    "nhan_qua": ("van_menh", "sieu_nhien"), "van_menh": ("than_hon", "nhan_qua"),
    "tao_hoa": ("nguyen_to", "huy_diet"), "huy_diet": ("hon_don", "sinh_menh"),
    "hon_don": ("sieu_nhien", "tao_hoa"), "sieu_nhien": ("hon_don", "thoi_gian"),
}
NGUYEN_TO_EL = ["kim", "moc", "thuy", "hoa", "tho", "phong", "loi", "bang", "hon_don"]
STAT_KEYS = ["atk", "def", "hp", "spd", "res", "dao_luc"]


def gen_daos():
    daos = []
    for gi, (gid, gname, names) in enumerate(DAO_GROUPS):
        for j, n in enumerate(names):
            did = slug(n) + "_dao"
            el = NGUYEN_TO_EL[j] if gid == "nguyen_to" else (GROUP_ELEMENT[gid] or "hon_don")
            stat = STAT_KEYS[(gi + j) % len(STAT_KEYS)]
            daos.append({
                "id": did, "name": f"{n} Đại Đạo", "group": gid, "group_name": gname, "element": el,
                "emoji": f"dao.{did}", "tier": 1 + (gi // 3) + (1 if j >= 6 else 0),
                "passive": {"stat": stat, "pct_per_level": round(1.0 + 0.25 * (gi % 4), 2)},
                "active": {"skill_name": f"{n} Đạo Ấn", "power": 120 + 15 * gi + 5 * j, "element": el,
                           "cooldown": 3 + (j % 3)},
                "inscription": f"Đạo văn {n}", "intent": f"Đạo ý {n}", "domain": f"{n} Đạo Vực",
                "evolve": {"level_req_fragments": [3, 4, 5, 6, 8, 10, 12, 15, 20],
                           "level_realm_req": [0, 2, 4, 6, 9, 12, 15, 18, 24]},
                "generates": GROUP_RELATIONS[gid][0], "counters": GROUP_RELATIONS[gid][1],
                "compatible_elements": [el, GENERATES.get(el, el)],
            })
    return daos


# ---------------------------------------------------------------- linh căn, thể chất, biến dị
def gen_talents():
    roots = []
    for el, name, _ in ELEMENTS:
        roots.append({"id": f"{el}_linh_can", "name": f"{name} Linh Căn", "elements": [el], "tier": 2,
                      "mult": 1.15, "weight": 60 if el in NGUYEN_TO_EL[:5] else 25, "special": False})
    duals = [("kim", "thuy"), ("thuy", "moc"), ("moc", "hoa"), ("hoa", "tho"), ("tho", "kim"),
             ("phong", "loi"), ("bang", "thuy"), ("quang", "hoa"), ("am", "bang")]
    for a, b in duals:
        roots.append({"id": f"{a}_{b}_song_linh_can", "name": f"{EL_NAME[a]} {EL_NAME[b]} Song Linh Căn",
                      "elements": [a, b], "tier": 2, "mult": 1.05, "weight": 40, "special": False})
    multi = [("Tam Hành Linh Căn", ["kim", "moc", "thuy"], 0.95), ("Tứ Hành Linh Căn", ["kim", "moc", "thuy", "hoa"], 0.9),
             ("Ngũ Hành Tạp Linh Căn", ["kim", "moc", "thuy", "hoa", "tho"], 0.8),
             ("Phong Lôi Băng Tam Biến Căn", ["phong", "loi", "bang"], 0.97),
             ("Quang Ám Song Sinh Căn", ["quang", "am"], 1.0), ("Phàm Linh Căn", ["tho"], 0.7)]
    for name, els, mult in multi:
        roots.append({"id": slug(name), "name": name, "elements": els, "tier": 1, "mult": mult,
                      "weight": 80 if "Phàm" in name else 45, "special": False})
    assert len(roots) == 30, len(roots)
    specials = [("Thiên Kim Linh Căn", ["kim"]), ("Thiên Mộc Linh Căn", ["moc"]), ("Thiên Thủy Linh Căn", ["thuy"]),
                ("Thiên Hỏa Linh Căn", ["hoa"]), ("Thiên Thổ Linh Căn", ["tho"]), ("Thiên Lôi Linh Căn", ["loi"]),
                ("Hỗn Độn Thiên Căn", ["hon_don"]), ("Thời Không Đạo Căn", ["thoi_gian", "khong_gian"]),
                ("Vô Tướng Linh Căn", ["hu_vo"]), ("Sinh Tử Luân Căn", ["sinh_menh", "am"]),
                ("Cửu U Ám Căn", ["am"]), ("Thái Dương Thánh Căn", ["quang"])]
    for name, els in specials:
        roots.append({"id": slug(name), "name": name, "elements": els, "tier": 3, "mult": 1.35,
                      "weight": 3, "special": True})
    # tiến hóa
    for r in roots:
        if not r["special"] and len(r["elements"]) == 1:
            tgt = next((s for s in roots if s["special"] and s["elements"] == r["elements"]), None)
            if tgt:
                r["evolve"] = {"to": tgt["id"], "purity": 95, "dao_element_level": 4,
                               "desc": f"Tinh thuần ≥95% và đại đạo hệ {EL_NAME[r['elements'][0]]} ≥ cấp 4"}
    mutations = []
    mut_names = ["Huyết Sát", "Băng Tâm", "Lôi Cốt", "Âm Dương", "Tinh Thần", "Hư Không", "Thôn Phệ", "Bất Diệt",
                 "Thiên Nhãn", "Cửu Chuyển", "Linh Lung", "Hỗn Nguyên", "Tà Tâm", "Thánh Quang", "Vạn Độc",
                 "Phong Bạo", "Kim Cương", "Mộng Huyễn", "Thời Lưu", "Ngũ Sắc"]
    for i, n in enumerate(mut_names):
        stat = STAT_KEYS[i % len(STAT_KEYS)]
        mutations.append({"id": slug(n) + "_bien_di", "name": f"{n} Biến Dị", "stat": stat, "pct": 6 + (i % 5) * 2,
                          "cultivation_pct": (i % 4) * 3, "drawback": STAT_KEYS[(i + 2) % len(STAT_KEYS)],
                          "drawback_pct": 3 + (i % 3)})
    # thể chất: Phàm Thể + 13 nhánh × 3 tầng
    bodies = [{"id": "pham_the", "name": "Phàm Thể", "tier": 0, "mult": 1.0, "stat_pct": 0, "stat": "hp",
               "weight": 100, "evolve": None, "line": "pham"}]
    lines = [("Kim Cương", "def"), ("Thanh Mộc", "hp"), ("Huyền Thủy", "res"), ("Liệt Hỏa", "atk"), ("Hậu Thổ", "def"),
             ("Tật Phong", "spd"), ("Lôi Linh", "atk"), ("Hàn Băng", "res"), ("Thánh Quang", "dao_luc"),
             ("U Minh", "atk"), ("Hư Không", "spd"), ("Trường Sinh", "hp"), ("Hỗn Độn", "dao_luc")]
    tiers = [("Linh Thể", 1, 1.05, 6, 30), ("Thánh Thể", 2, 1.12, 14, 6), ("Đạo Thể", 3, 1.22, 25, 0)]
    for ln, stat in lines:
        prev = None
        for tname, t, mult, pct, w in tiers:
            bid = slug(f"{ln} {tname}")
            b = {"id": bid, "name": f"{ln} {tname}", "tier": t, "mult": mult, "stat": stat, "stat_pct": pct,
                 "weight": w, "evolve": None, "line": slug(ln)}
            if prev:
                prev["evolve"] = {"to": bid, "realm": 6 * (t - 1) + 3, "stat_the_chat": 60 * t * t,
                                  "item": f"{slug(ln)}_tinh_huyet", "qty": t * 2}
            bodies.append(b)
            prev = b
    assert len(bodies) == 40
    return roots, bodies, mutations


# ---------------------------------------------------------------- đạo chủng
def gen_dao_seed():
    stages = ["Đạo Chủng", "Đạo Nha", "Đạo Liên", "Đạo Thụ", "Đạo Hoa", "Đạo Quả", "Đạo Giới", "Đạo Nguyên"]
    branches = [
        ("khong_gian", "Không Gian Đạo", ["explore", "travel"]),
        ("sinh_menh", "Sinh Mệnh Đạo", ["plant", "harvest", "beast_feed"]),
        ("tao_hoa", "Tạo Hóa Đạo", ["craft"]),
        ("van_phap", "Vạn Pháp Đạo", ["study", "technique"]),
        ("sat_phat", "Sát Phạt Đạo", ["combat"]),
        ("tam_linh", "Tâm Linh Đạo", ["ngodao", "npc_talk"]),
        ("tu_luyen", "Tu Luyện Đạo", ["cultivate", "closed"]),
        ("van_menh", "Vận Mệnh Đạo", ["trade", "giftcode"]),
    ]
    fusion = [
        {"a": "khong_gian", "b": "tu_luyen", "result": "Hư Không Tu Đạo Chủng", "bonus": {"cultivation_pct": 12}},
        {"a": "sinh_menh", "b": "tao_hoa", "result": "Tạo Hóa Sinh Linh Chủng", "bonus": {"craft_pct": 15, "hp": 8}},
        {"a": "sat_phat", "b": "tam_linh", "result": "Sát Tâm Ma Chủng", "bonus": {"atk": 12}},
        {"a": "van_phap", "b": "tam_linh", "result": "Vạn Pháp Tâm Chủng", "bonus": {"technique_pct": 15}},
        {"a": "van_menh", "b": "khong_gian", "result": "Thiên Cơ Du Chủng", "bonus": {"drop_pct": 12}},
        {"a": "sinh_menh", "b": "tu_luyen", "result": "Trường Sinh Đạo Chủng", "bonus": {"hp": 12, "cultivation_pct": 6}},
        {"a": "sat_phat", "b": "tao_hoa", "result": "Binh Phong Đạo Chủng", "bonus": {"atk": 8, "craft_pct": 8}},
        {"a": "van_phap", "b": "van_menh", "result": "Thiên Thư Đạo Chủng", "bonus": {"cam_ngo_pct": 15}},
    ]
    growth = [0, 100, 350, 900, 2200, 5000, 11000, 24000]
    skills = ["Đạo Chủng Hộ Mệnh", "Đạo Nha Sinh Cơ", "Liên Hoa Tịnh Thể", "Đạo Thụ Che Trời",
              "Đạo Hoa Khai Ngộ", "Đạo Quả Quy Nguyên", "Đạo Giới Trấn Áp", "Đạo Nguyên Vĩnh Hằng"]
    return {"stages": [{"idx": i, "name": s, "growth_req": growth[i], "skill": skills[i],
                        "realm_req": [0, 1, 3, 6, 10, 15, 21, 28][i]} for i, s in enumerate(stages)],
            "branches": [{"id": b, "name": n, "actions": a} for b, n, a in branches],
            "fusion_rules": fusion}


# ---------------------------------------------------------------- nội cảnh
def gen_inner_world():
    stages = ["Linh Hải", "Đạo Thụ", "Mệnh Tinh", "Thần Hồn Cung", "Nội Cảnh Thiên Địa", "Tiểu Thế Giới", "Nội Vũ Trụ", "Độc Lập Kỷ Nguyên"]
    out_stages = []
    for i, s in enumerate(stages):
        out_stages.append({"idx": i, "name": s, "banner": f"banners/inner_{i}.png", "realm_req": [0, 3, 6, 9, 12, 16, 22, 30][i],
                           "area_req": [0, 10, 30, 80, 200, 500, 1200, 3000][i],
                           "cost": {"linh_thach": str(2000 * (4 ** i)), "linh_tinh": str(30 * (3 ** i))},
                           "cultivation_pct": 5 + i * 6, "max_buildings": 3 + i * 2, "civilization": i >= 5})
    terrains = [("son_mach", "Sơn Mạch", "the_chat"), ("thuy_vuc", "Thủy Vực", "linh_luc"), ("thao_nguyen", "Thảo Nguyên", "herb"),
                ("hoa_son", "Hỏa Sơn", "ore"), ("tinh_khong", "Tinh Không", "than_hon"), ("rung_co", "Rừng Cổ", "beast")]
    buildings = [
        {"id": "linh_mach", "name": "Linh Mạch", "effect": "cultivation_pct", "per_level": 3, "yield": None, "max": 20, "balance": -1},
        {"id": "duoc_vien", "name": "Dược Viên", "effect": "yield", "per_level": 1, "yield": "herb", "max": 20, "balance": 1},
        {"id": "thu_lan", "name": "Thú Lan", "effect": "beast_exp_pct", "per_level": 4, "yield": "beast_food", "max": 15, "balance": 1},
        {"id": "khoang_mach", "name": "Khoáng Mạch", "effect": "yield", "per_level": 1, "yield": "ore", "max": 20, "balance": -2},
        {"id": "tu_luyen_thap", "name": "Tu Luyện Tháp", "effect": "cultivation_pct", "per_level": 4, "yield": None, "max": 15, "balance": -1},
        {"id": "dao_dai", "name": "Đạo Đài", "effect": "fragment_chance", "per_level": 2, "yield": "fragment", "max": 10, "balance": 0},
        {"id": "luyen_dan_phong", "name": "Luyện Đan Phòng", "effect": "craft_pct", "per_level": 3, "yield": None, "max": 10, "balance": 0},
        {"id": "tang_kinh_cac", "name": "Tàng Kinh Các", "effect": "technique_pct", "per_level": 3, "yield": None, "max": 10, "balance": 0},
        {"id": "linh_tuyen", "name": "Linh Tuyền", "effect": "fatigue_recovery", "per_level": 5, "yield": None, "max": 10, "balance": 2},
        {"id": "van_minh_thanh", "name": "Văn Minh Thành", "effect": "yield", "per_level": 1, "yield": "linh_thach", "max": 30, "balance": -1, "civilization": True},
    ]
    laws = [{"id": "luat_sinh_truong", "name": "Luật Sinh Trưởng", "effect": "yield_pct", "value": 20, "stage": 4},
            {"id": "luat_thoi_gian", "name": "Luật Thời Gian", "effect": "closed_pct", "value": 15, "stage": 5},
            {"id": "luat_linh_khi", "name": "Luật Linh Khí", "effect": "cultivation_pct", "value": 10, "stage": 4},
            {"id": "luat_can_bang", "name": "Luật Cân Bằng", "effect": "balance_auto", "value": 1, "stage": 6}]
    return {"stages": out_stages, "terrains": [{"id": a, "name": b, "boost": c} for a, b, c in terrains],
            "buildings": buildings, "laws": laws}


# ---------------------------------------------------------------- vật phẩm
HERB_PREFIX = ["Thanh", "Huyết", "Ngọc", "Kim", "Tử", "Bạch", "Hắc", "Hỏa", "Băng", "Tinh", "Nguyệt", "Nhật",
               "Long", "Phượng", "Linh", "Vân", "Cửu", "Thiên", "U", "Hư"]
HERB_BASE = ["Linh Thảo", "Chi", "Sâm", "Liên", "Quả", "Diệp", "Hoa", "Căn", "Đằng", "Lan", "Trúc", "Cúc"]
ORE_PREFIX = ["Hắc", "Xích", "Thanh", "Tử", "Bạch", "Kim", "Huyền", "Lưu", "Tinh", "Ngân"]
ORE_BASE = ["Thiết", "Đồng", "Tinh Kim", "Ngọc Thạch", "Thủy Tinh"]
ART_TYPES = [("Kiếm", "vu_khi", "atk"), ("Đao", "vu_khi", "atk"), ("Thương", "vu_khi", "atk"), ("Phiến", "vu_khi", "atk"),
             ("Giáp", "ho_than", "def"), ("Bào", "ho_than", "def"), ("Thuẫn", "ho_than", "def"),
             ("Chung", "bao_vat", "hp"), ("Kính", "bao_vat", "res"), ("Ấn", "bao_vat", "dao_luc"), ("Tháp", "bao_vat", "hp"),
             ("Hồ Lô", "bao_vat", "res"), ("Hoàn", "phu_tro", "spd"), ("Châu", "phu_tro", "dao_luc"), ("Bội", "phu_tro", "spd"),
             ("Trâm", "phu_tro", "spd")]
ART_PREFIX = ["Thanh Phong", "Xích Diễm", "Huyền Băng", "Lôi Đình", "Thái Hư", "Cửu U", "Tinh Hà", "Vạn Tượng",
              "Hỗn Nguyên", "Tử Điện", "Long Lân", "Phượng Vũ", "Thái Cực", "Phá Quân", "Trấn Hải", "Liệt Dương",
              "Hàn Nguyệt", "Bích Lạc", "Thiên Cơ", "Vô Lượng"]
PILL_EFFECTS = [
    ("Tụ Linh Đan", {"type": "tu_vi_pct", "pct": 4}),
    ("Cố Cơ Đan", {"type": "foundation", "value": 3}),
    ("Tẩy Tủy Đan", {"type": "impurity", "value": -10}),
    ("Thanh Tâm Đan", {"type": "fatigue", "value": -40}),
    ("Định Tâm Đan", {"type": "dao_tam", "value": 3}),
    ("Hồi Xuân Đan", {"type": "stat", "stat": "the_chat", "value": 2}),
    ("Dưỡng Hồn Đan", {"type": "stat", "stat": "than_hon", "value": 2}),
    ("Khai Trí Đan", {"type": "cam_ngo", "value": 4}),
    ("Phá Cảnh Đan", {"type": "breakthrough_bonus", "pct": 8}),
    ("Tụ Khí Đan", {"type": "buff", "key": "cultivation_speed", "pct": 15, "hours": 2}),
]
PILL_TIERS = ["", "Thượng Phẩm ", "Huyền Phẩm ", "Địa Phẩm ", "Thiên Phẩm ", "Thánh Phẩm ", "Tiên Phẩm ", "Thần Phẩm "]
TOOLS = {
    "luyen_dan_su": "Đan Lô", "luyen_khi_su": "Luyện Khí Chùy", "tran_phap_su": "Trận Bàn", "phu_luc_su": "Phù Bút",
    "linh_thuc_su": "Linh Sừ", "ngu_linh_su": "Ngự Linh Tiêu", "thien_co_su": "Thiên Cơ Bàn", "khoi_loi_su": "Khôi Lỗi Đao",
    "giam_bao_su": "Giám Bảo Kính", "tao_gioi_su": "Tạo Giới Thạch Bút", "dao_van_su": "Đạo Văn Khắc Đao",
    "cong_phap_dien_hoa_su": "Diễn Hóa Ngọc Giản",
}


def gen_items(techniques, skills, beasts_food_names):
    items: dict[str, dict] = {}

    def add(name, category, grade, desc, value, use=None, **kw):
        iid = kw.pop("iid", None) or slug(name)
        base = iid
        n = 2
        while iid in items:
            iid = f"{base}_{n}"
            n += 1
        it = {"id": iid, "name": name, "category": category, "grade": grade, "desc": desc,
              "value": value, "stackable": kw.pop("stackable", True), "tradeable": kw.pop("tradeable", True),
              "emoji": kw.pop("emoji", None) or f"item.{iid}"}
        if use:
            it["use"] = use
        it.update(kw)
        items[iid] = it
        return iid

    # linh thạch
    for i, (n, amt) in enumerate([("Tiểu Linh Thạch Túi", 1000), ("Trung Linh Thạch Túi", 10000), ("Đại Linh Thạch Túi", 100000),
                                  ("Linh Tinh Hạp", 0), ("Đạo Tinh Hạp", 0), ("Thiên Cơ Lệnh", 0)]):
        if amt:
            use = {"type": "currency", "currency": "linh_thach", "amount": str(amt)}
        else:
            cur = ["linh_tinh", "dao_tinh", "thien_co"][i - 3]
            use = {"type": "currency", "currency": cur, "amount": str([50, 2, 10][i - 3])}
        add(n, "linh_thach", min(i, 4), "Mở ra nhận tiền tệ.", amt // 2 if amt else 500 * (i - 2), use)
    # linh dược 80 (+ tinh huyết cho thể chất)
    combos = [(p, b) for p in HERB_PREFIX for b in HERB_BASE]
    RNG.shuffle(combos)
    herbs = []
    for k in range(80):
        p, b = combos[k]
        grade = min(11, k // 7)
        herbs.append(add(f"{p} {b}", "linh_duoc", grade, "Linh dược dùng luyện đan hoặc dùng trực tiếp.",
                         40 * (3 ** grade), {"type": "tu_vi_pct", "pct": 1 + grade // 3}, element=EL_IDS[k % 15]))
    add("Linh Dược Tinh Hoa", "linh_duoc", 4, "Tinh hoa linh dược, nguyên liệu cao cấp.", 5000,
        {"type": "cam_ngo", "value": 2})
    # đan dược 80
    pills = []
    for t, tier in enumerate(PILL_TIERS):
        for name, eff in PILL_EFFECTS:
            e = dict(eff)
            mult = 1 + t
            for key in ("pct", "value"):
                if key in e and e["type"] not in ("buff",):
                    e[key] = e[key] * mult if e[key] > 0 else e[key] * mult
            if e["type"] == "buff":
                e["pct"] = eff["pct"] + 5 * t
                e["hours"] = eff["hours"] + t
            iid = add(f"{tier}{name}".strip(), "dan_duoc", min(11, t), f"Đan dược phẩm {GRADES[min(11, t)]}.", 120 * (4 ** t), e)
            pills.append(iid)
    # khoáng thạch 50
    ores = []
    for k, (p, b) in enumerate([(p, b) for b in ORE_BASE for p in ORE_PREFIX]):
        g = min(11, k // 5)
        ores.append(add(f"{p} {b}", "khoang_thach", g, "Khoáng thạch dùng luyện khí, khắc trận.", 60 * (3 ** g),
                        element=EL_IDS[k % 15]))
    add("Ngộ Đạo Thạch", "khoang_thach", 2, "Đá chứa đạo vận. Sử dụng nhận mảnh đạo lý ngẫu nhiên theo đại đạo chủ tu.",
        3000, {"type": "dao_fragment", "count": 1})
    # nguyên liệu
    mats = []
    beast_parts = ["Yêu Đan", "Linh Cốt", "Thú Bì", "Linh Vũ", "Tinh Huyết Thú", "Long Lân", "Phượng Vũ", "Quy Giáp"]
    for k, bp in enumerate(beast_parts):
        for g in range(3):
            gg = min(11, k // 2 + g * 3)
            mats.append(add(f"{GRADES[gg]} Phẩm {bp}", "nguyen_lieu", gg, "Nguyên liệu từ linh thú.", 80 * (3 ** gg)))
    misc = ["Linh Mộc", "Huyền Ti", "Vân Mẫu", "Tinh Sa", "Linh Dịch", "Hư Không Thạch", "Thời Gian Sa", "Hỗn Độn Khí",
            "Đạo Vận Tinh", "Phù Chỉ", "Linh Mặc", "Trận Kỳ", "Khôi Lỗi Hạch", "Thiên Cơ Ti", "Giới Thạch", "Mệnh Ti"]
    for k, m in enumerate(misc):
        mats.append(add(m, "nguyen_lieu", min(11, k // 2), "Nguyên liệu chế tạo nghề nghiệp.", 100 * (2 ** k)))
    for ln, _ in [("Kim Cương", 0), ("Thanh Mộc", 0), ("Huyền Thủy", 0), ("Liệt Hỏa", 0), ("Hậu Thổ", 0), ("Tật Phong", 0),
                  ("Lôi Linh", 0), ("Hàn Băng", 0), ("Thánh Quang", 0), ("U Minh", 0), ("Hư Không", 0), ("Trường Sinh", 0),
                  ("Hỗn Độn", 0)]:
        add(f"{ln} Tinh Huyết", "nguyen_lieu", 5, f"Tinh huyết dùng tiến hóa thể chất {ln}.", 20000, iid=f"{slug(ln)}_tinh_huyet")
    realm_mats = []
    for i, (rn, _, _) in enumerate(REALMS_RAW):
        realm_mats.append(add(f"{rn.replace(' Cảnh', '')} Đạo Tinh Thạch", "nguyen_lieu", min(11, i // 3),
                              f"Tài nguyên đặc thù đột phá {rn}.", 500 * (2 ** min(i, 20)), iid=f"realm_mat_{i:02d}"))
    # beast food
    foods = []
    for k, f in enumerate(beasts_food_names):
        foods.append(add(f, "nguyen_lieu", min(11, k * 2), "Thức ăn linh thú, tăng kinh nghiệm và gắn kết.", 50 * (4 ** k),
                         {"type": "beast_food", "exp": 50 * (3 ** k), "bond": 2 + k}))
    # công pháp scroll
    for t in techniques:
        t["scroll"] = add(f"{t['name']} Bí Kíp", "cong_phap", t["grade"], f"Học công pháp {t['name']}.",
                          300 * (3 ** t["grade"]), {"type": "learn_technique", "technique": t["id"]},
                          iid=f"scroll_{t['id']}")
    for s in skills:
        s["scroll"] = add(f"{s['name']} Ngọc Giản", "cong_phap", s["grade"], f"Lĩnh ngộ thần thông {s['name']}.",
                          250 * (3 ** s["grade"]), {"type": "learn_skill", "skill": s["id"]}, iid=f"jade_{s['id']}")
    # pháp bảo 100
    artifacts = []
    combos = [(p, t) for p in ART_PREFIX for t in ART_TYPES]
    RNG.shuffle(combos)
    for k in range(99):
        p, (tn, slot, stat) = combos[k]
        g = min(11, k * 12 // 99)
        base = int(12 * (2.6 ** g))
        stats = {stat: base, "hp": base * 3 if stat != "hp" else base * 6}
        artifacts.append(add(f"{p} {tn}", "phap_bao", g, f"Pháp bảo {GRADES[g]} phẩm, loại {tn}.", 800 * (3 ** g),
                             stackable=False, slot=slot, stats=stats, sentient=g >= 4, element=EL_IDS[k % 15]))
    artifacts.append(add("Pháp Bảo Khởi Nguyên", "phap_bao", 1, "Pháp bảo kỷ niệm ra mắt, có linh trí, trưởng thành cùng chủ nhân qua ôn dưỡng.",
                         20000, stackable=False, slot="bao_vat", stats={"hp": 160, "dao_luc": 24, "res": 16},
                         sentient=True, element="hon_don", tradeable=False))
    # đạo văn 40
    inscriptions = []
    for k in range(40):
        el = EL_IDS[k % 15]
        g = min(11, k // 4)
        stat = STAT_KEYS[k % 6]
        inscriptions.append(add(f"{EL_NAME[el]} {['Sơ', 'Trung', 'Cao'][k // 15 % 3]} Đạo Văn" + (f" {GRADES[g]}" if k >= 15 else ""),
                                "dao_van", g, "Đạo văn khảm vào pháp bảo.", 400 * (3 ** g),
                                inscription={"stat": stat, "pct": 4 + g * 2}))
    # truyền thừa 30
    legacies = []
    for k in range(30):
        tech = techniques[(k * 4 + 3) % len(techniques)]
        sk = skills[(k * 3 + 1) % len(skills)]
        g = min(11, 3 + k // 4)
        legacies.append(add(f"Truyền Thừa {ART_PREFIX[k % 20]} {['Tông', 'Môn', 'Phái'][k % 3]}", "truyen_thua", g,
                            "Ngọc giản truyền thừa: một công pháp, một thần thông và cảm ngộ.", 5000 * (2 ** g),
                            {"type": "legacy", "technique": tech["id"], "skill": sk["id"], "cam_ngo": 5 + k}, tradeable=False))
    # nhiệm vụ & sự kiện
    for n in ["Thư Tiến Cử", "Lệnh Bài Tông Môn", "Bản Đồ Cổ", "Mảnh Bia Đá", "Thư Nhà", "Hương Án Cổ", "Chìa Khóa Bí Cảnh",
              "Ấn Tín Trưởng Lão", "Ngọc Bội Thất Lạc", "Cổ Thư Rách", "Linh Đăng", "Hồn Thạch", "Lệnh Truy Nã",
              "Huyết Thư", "Tín Vật Kết Giao"]:
        add(n, "nhiem_vu", 0, "Vật phẩm nhiệm vụ.", 0, tradeable=False)
    events = []
    for n in ["Pháo Hoa Khai Giới", "Lồng Đèn Trung Thu", "Bánh Chưng Tiên", "Hồng Bao Kỷ Nguyên", "Hoa Đào Linh",
              "Nguyệt Bính", "Tuyết Linh Châu", "Huy Chương Luận Đạo", "Đèn Hoa Đăng", "Kỷ Niệm Bài"]:
        events.append(add(n, "su_kien", 2, "Vật phẩm sự kiện, đổi quà tại Phúc Lợi.", 0,
                          {"type": "currency", "currency": "thien_co", "amount": "5"}, tradeable=False))
    # rương tự chọn
    add("Rương Tự Chọn Linh Dược", "su_kien", 4, "Chọn 1 trong các linh dược cao cấp.", 0,
        {"type": "choice", "pool": herbs[35:50], "qty": 5}, tradeable=False)
    add("Rương Tự Chọn Nguyên Liệu", "su_kien", 4, "Chọn 1 nguyên liệu.", 0,
        {"type": "choice", "pool": ores[20:35] + mats[:6], "qty": 5}, tradeable=False)
    add("Rương Tự Chọn Pháp Bảo", "su_kien", 5, "Chọn 1 pháp bảo phù hợp cảnh giới hiện tại.", 0,
        {"type": "choice_realm_artifact", "qty": 1}, tradeable=False)
    # công cụ nghề
    for pid, tn in TOOLS.items():
        for g, q in enumerate(["Sơ Cấp", "Trung Cấp", "Cao Cấp"]):
            add(f"{q} {tn}", "cong_cu", g * 3, "Công cụ nghề nghiệp. Tăng tỷ lệ thành công chế tạo.",
                1000 * (8 ** g), stackable=False, tool_for=pid, tool_bonus=5 + 10 * g, iid=f"tool_{pid}_{g}")
    # trận kỳ dùng tăng tốc tu luyện
    for g, n in enumerate(["Tụ Linh Trận Kỳ", "Huyền Linh Trận Kỳ", "Thiên Linh Trận Kỳ"]):
        add(n, "nguyen_lieu", g * 3, "Bày trận tụ linh, tăng hiệu suất tu luyện.", 2000 * (6 ** g),
            {"type": "buff", "key": "array", "pct": 10 + 10 * g, "hours": 6})
    for g, n in enumerate(["Khai Mạch Đan", "Thông Mạch Đan", "Huyền Mạch Đan"]):
        add(n, "dan_duoc", g * 3, "Khai thông và nâng cấp kinh mạch.", 1500 * (6 ** g), {"type": "meridian", "levels": 1 + g})
    add("Tẩy Căn Lệnh", "su_kien", 6, "Tẩy luyện lại linh căn (hạn chế 30 ngày một lần).", 0,
        {"type": "reroll_root"}, tradeable=False)
    return items, {"herbs": herbs, "pills": pills, "ores": ores, "mats": mats, "realm_mats": realm_mats,
                   "artifacts": artifacts, "inscriptions": inscriptions, "legacies": legacies, "foods": foods}


# ---------------------------------------------------------------- công pháp & thần thông
TECH_STYLE = ["Quyết", "Kinh", "Công", "Điển", "Chân Giải", "Bí Lục", "Tâm Pháp", "Thiên Thư"]
TECH_EL_WORD = {"kim": "Canh Kim", "moc": "Thanh Mộc", "thuy": "Huyền Thủy", "hoa": "Liệt Hỏa", "tho": "Hậu Thổ",
                "phong": "Tật Phong", "loi": "Cửu Lôi", "bang": "Hàn Băng", "quang": "Đại Nhật", "am": "U Minh",
                "khong_gian": "Hư Không", "thoi_gian": "Tuế Nguyệt", "sinh_menh": "Trường Sinh", "hu_vo": "Thái Hư",
                "hon_don": "Hỗn Độn"}
MASTERY = ["Nhập Môn", "Tiểu Thành", "Đại Thành", "Viên Mãn", "Hóa Cảnh", "Đăng Phong Tạo Cực"]
FLAWS = [None, None, None, {"id": "tap_chat", "desc": "Tu luyện sinh thêm tạp chất", "impurity": 2},
         None, {"id": "hao_tam", "desc": "Tiêu hao đạo tâm khi bế quan", "dao_tam": -1},
         None, {"id": "met_moi", "desc": "Tăng mệt mỏi khi tu luyện", "fatigue": 5}]


def gen_techniques():
    techs = []
    for ei, (el, eln, _) in enumerate(ELEMENTS):
        for si, st in enumerate(TECH_STYLE):
            g = min(11, (si * 3 + ei // 3) // 2)
            name = f"{TECH_EL_WORD[el]} {st}"
            techs.append({
                "id": slug(name), "name": name, "grade": g, "element": el, "special": False,
                "req": {"realm": max(0, g * 3 - 2), "element_affinity": g >= 4},
                "efficiency": round(1.0 + 0.18 * g, 2),
                "stats": {STAT_KEYS[(ei + si) % 6]: 3 + g * 2, STAT_KEYS[(ei + si + 3) % 6]: 2 + g},
                "max_realm": min(35, g * 3 + 8), "flaw": FLAWS[(ei + si) % len(FLAWS)],
                "upgrade": [{"stage": i, "name": m, "mastery_req": 100 * (i + 1) * (i + 1) * (1 + g // 3), "eff_bonus": 0.08 * i}
                            for i, m in enumerate(MASTERY)],
            })
    special_names = ["Khởi Nguyên Đạo Kinh", "Thái Sơ Hỗn Nguyên Công", "Vạn Đạo Quy Tông Quyết", "Cửu Chuyển Huyền Công",
                     "Bất Diệt Kim Thân Quyết", "Thiên Diễn Vô Cực Kinh", "Luân Hồi Đạo Điển", "Nhân Quả Thiên Thư",
                     "Tinh Thần Biến", "Vô Tướng Thần Công", "Đại Diễn Thiên Cơ Quyết", "Tạo Hóa Ngọc Điệp",
                     "Thời Không Đạo Kinh", "Hồng Mông Tử Khí Quyết", "Thôn Thiên Ma Công", "Vạn Linh Sinh Tử Quyết",
                     "Thái Thượng Vong Tình Lục", "Ngoại Đạo Chân Giải", "Nhất Niệm Vĩnh Hằng Kinh", "Bỉ Ngạn Độ Thế Kinh"]
    for k, name in enumerate(special_names):
        g = 1 if k == 0 else min(11, 3 + k // 2)
        el = EL_IDS[(k * 7) % 15]
        techs.append({
            "id": slug(name), "name": name, "grade": g, "element": el, "special": True,
            "req": {"realm": 0 if k == 0 else max(0, g * 3 - 4), "element_affinity": False},
            "efficiency": round(1.25 + 0.2 * g, 2),
            "stats": {s: 2 + g * 2 for s in STAT_KEYS[k % 3: k % 3 + 3]},
            "max_realm": 35, "flaw": None, "universal": True,
            "upgrade": [{"stage": i, "name": m, "mastery_req": 120 * (i + 1) * (i + 1) * (1 + g // 3), "eff_bonus": 0.1 * i}
                        for i, m in enumerate(MASTERY)],
        })
    skills = []
    forms = [("Chưởng", "damage", 1.3), ("Kiếm", "damage", 1.5), ("Ấn", "stun", 1.0), ("Thuẫn", "shield", 0.0),
             ("Vực", "debuff", 0.8), ("Hồi Xuân", "heal", 0.0), ("Diệt", "damage", 2.0)]
    status_by_el = {"hoa": "burn", "bang": "freeze", "loi": "stun", "am": "poison", "moc": "poison", "thuy": "slow",
                    "kim": "bleed", "tho": "armor_break", "phong": "slow", "quang": "blind", "khong_gian": "stun",
                    "thoi_gian": "slow", "sinh_menh": "regen", "hu_vo": "silence", "hon_don": "burn"}
    k = 0
    for ei, (el, eln, _) in enumerate(ELEMENTS):
        for fi, (fn, kind, mult) in enumerate(forms):
            if len(skills) >= 100:
                break
            g = min(11, (fi * 2 + ei // 4) // 1 // 2 + ei // 5)
            name = f"{TECH_EL_WORD[el]} {fn}"
            skills.append({"id": slug(name), "name": name, "element": el, "grade": g, "kind": kind,
                           "power": round(mult * (1 + 0.1 * g), 2), "mp": 10 + 6 * g + fi * 2,
                           "cooldown": [2, 3, 4, 4, 5, 4, 6][fi], "status": status_by_el[el] if kind in ("damage", "debuff", "stun") else None,
                           "status_chance": 25 + 5 * fi, "realm_req": max(0, g * 3 - 2)})
            k += 1
    return techs, skills


# ---------------------------------------------------------------- linh thú (80)
BEAST_BASE = [("Hồ", "phong"), ("Lang", "kim"), ("Hạc", "quang"), ("Long", "thuy"), ("Quy", "tho"), ("Xà", "am"),
              ("Hổ", "kim"), ("Ưng", "phong"), ("Kỳ Lân", "hoa"), ("Phượng", "hoa"), ("Báo", "loi"), ("Hùng", "tho"),
              ("Điêu", "loi"), ("Thiềm", "bang"), ("Hươu", "sinh_menh"), ("Ngư", "thuy"), ("Điệp", "khong_gian"),
              ("Mãng", "moc"), ("Viên", "thoi_gian"), ("Bằng", "hu_vo"), ("Tê", "hon_don"), ("Thử", "am"),
              ("Lộc", "moc"), ("Tước", "quang"), ("Tri Chu", "am"), ("Giao", "thuy"), ("Ngạc", "bang")]
PERSONALITIES = ["Hiền hòa", "Kiêu ngạo", "Tinh nghịch", "Trầm tĩnh", "Hung hãn", "Trung thành", "Tham ăn", "Nhút nhát"]


def gen_beasts(regions):
    beasts = []
    for bi, (base, el) in enumerate(BEAST_BASE):
        chain = [f"Ấu {EL_NAME[el]} {base}", f"{EL_NAME[el]} {base}", f"{EL_NAME[el]} {base} Vương"]
        if bi == 26:
            chain = chain[:2]  # một số dòng chỉ 2 bậc
        ids = [slug(c) for c in chain]
        for si, name in enumerate(chain):
            tier = bi // 5 + si * 2
            habitat = [r["id"] for r in regions if r["layer"] == min(5, bi // 5) and el in r["elements"]][:3] or \
                      [r["id"] for r in regions if r["layer"] == min(5, bi // 5)][:2]
            beasts.append({"id": ids[si], "name": name, "element": el, "tier": min(11, tier), "line": slug(base) + "_" + el,
                           "stage": si, "evolve_to": ids[si + 1] if si + 1 < len(chain) else None,
                           "evolve_level": [20, 50, 0][si] + bi, "habitat": habitat,
                           "base_stats": {"atk": 8 + 4 * tier, "def": 6 + 3 * tier, "hp": 60 + 30 * tier, "spd": 5 + 2 * tier},
                           "skill": f"{EL_NAME[el]} {base} Kích", "bloodline": f"{EL_NAME[el]} Huyết Mạch",
                           "support": ["combat", "explore", "craft", "inner_world"][bi % 4],
                           "catch_rate": max(8, 45 - tier * 3), "emoji": f"beast.{ids[si]}"})
    return beasts


# ---------------------------------------------------------------- thế giới (72 khu vực)
LAYERS = [
    ("Phàm Vực", ["Thanh Vân Trấn", "Lạc Hà Thôn", "Mê Vụ Lâm", "Thanh Thạch Cốc", "Bạch Thủy Hồ", "Hắc Phong Sơn",
                  "Lưu Sa Than", "Cổ Đạo Dịch Trạm", "Linh Tuyền Khê", "Đoạn Kiếm Nhai", "Tàn Nguyệt Thành", "Vạn Thú Lĩnh"]),
    ("Linh Hoang", ["Hoang Cổ Thảo Nguyên", "Huyết Sắc Sa Mạc", "Vạn Độc Trạch", "Lôi Minh Sơn Mạch", "Tuyết Vực Băng Nguyên",
                    "Thiên Trì", "Hỏa Diệm Sơn", "Cổ Thụ Lâm", "Phong Bạo Hiệp", "Tử Vong Cốc", "Long Mạch Phong", "Linh Hoang Cổ Thành"]),
    ("Huyền Thiên", ["Huyền Thiên Đài", "Tinh Lạc Hải", "Vân Hải Tiên Đảo", "Cửu U Uyên", "Thái Âm Sơn", "Liệt Dương Cung",
                     "Vạn Kiếm Trủng", "Thiên Cơ Các", "Bích Lạc Hồ", "Huyền Băng Quật", "Thần Mộc Lâm", "Phi Tiên Nhai"]),
    ("Vạn Đạo Giới", ["Vạn Đạo Bi Lâm", "Luật Pháp Thiên Đình", "Đạo Vực Chiến Trường", "Hư Không Hành Lang", "Thời Quang Hà",
                      "Nhân Quả Thụ", "Vận Mệnh Chi Môn", "Tạo Hóa Lò", "Hủy Diệt Hố", "Âm Dương Đảo", "Ngũ Hành Sơn", "Vạn Pháp Thành"]),
    ("Thái Sơ Hải", ["Thái Sơ Bờ Biển", "Hỗn Độn Hải Nhãn", "Hồng Mông Đảo", "Kỷ Nguyên Phế Tích", "Sáng Thế Đài", "Vô Lượng Hải",
                     "Tinh Hà Nguồn", "Đạo Tổ Di Tích", "Nguyên Sơ Lôi Hải", "Thái Sơ Thần Thụ", "Vạn Giới Môn", "Chưởng Mệnh Điện"]),
    ("Đạo Ngoại Thiên", ["Bỉ Ngạn Hoa Điền", "Vô Danh Hoang Mạc", "Tuyệt Không Chi Địa", "Nhân Quả Tận Đầu", "Vô Chung Hà",
                         "Quy Tịch Thâm Uyên", "Nhất Niệm Đài", "Siêu Kỷ Môn", "Bất Định Hải", "Ngoại Đạo Thiên Môn",
                         "Vĩnh Hằng Điện", "Đạo Ngoại Chi Đỉnh"]),
]
TERRAINS = ["Bình nguyên", "Núi", "Rừng", "Hồ", "Sa mạc", "Thung lũng", "Đảo", "Hang động", "Băng nguyên", "Thành trì", "Vực sâu", "Hư không"]
WEATHERS = ["Quang đãng", "Mưa linh", "Sương mù", "Lôi bạo", "Tuyết rơi", "Linh khí triều", "Nhật thực", "Tinh vũ"]


def gen_regions():
    regions = []
    for li, (lname, names) in enumerate(LAYERS):
        for j, n in enumerate(names):
            rid = slug(n)
            els = [EL_IDS[(li * 5 + j) % 15], EL_IDS[(li * 3 + j * 2) % 15]]
            regions.append({
                "id": rid, "name": n, "layer": li, "layer_name": lname, "idx": li * 12 + j,
                "spirit_qi": round(0.7 + li * 0.45 + (j % 4) * 0.08, 2),
                "terrain": TERRAINS[(j + li) % len(TERRAINS)], "elements": els,
                "unlock": {"realm": li * 6 + (j // 4) * 2, "previous": None},
                "secret_realm": {"id": f"bc_{rid}", "name": f"{n} Bí Cảnh", "banner": f"banners/secret_{li * 12 + j:02d}.png",
                                 "realm_req": li * 6 + (j // 4) * 2 + 1, "enemy_tier": li * 6 + j // 2},
                "weather_pool": [WEATHERS[(j + k) % len(WEATHERS)] for k in range(3)],
                "danger": li * 2 + j % 3,
            })
    return regions


# ---------------------------------------------------------------- NPC (100)
NPC_SURNAMES = ["Lâm", "Tiêu", "Diệp", "Mộ Dung", "Thượng Quan", "Hàn", "Vân", "Bạch", "Tô", "Lục", "Tần", "Liễu",
                "Phương", "Cố", "Sở", "Lăng", "Đoan Mộc", "Nam Cung", "Tư Mã", "Hoa"]
NPC_GIVEN = ["Thanh Phong", "Vân Hi", "Tử Yên", "Mạc Ly", "Thiên Hành", "Nguyệt Dao", "Huyền Cơ", "Lạc Trần", "Vô Ưu",
             "Kiếm Tâm", "Tịch Dương", "Băng Nhi", "Hạo Nhiên", "Linh Lung", "Trường Ca", "Thu Thủy", "Phi Vũ", "Cửu Ca",
             "Minh Nguyệt", "Lăng Tiêu", "Vấn Đạo", "Tri Thu", "Hàn Sương", "Tinh Hà", "Ngộ Không"]
NPC_PERSON = ["Chính trực", "Gian xảo", "Hiếu chiến", "Ôn hòa", "Cô độc", "Tham lam", "Hào sảng", "Cẩn trọng", "Kiêu ngạo", "Từ bi"]
NPC_GOALS = ["dot_pha", "kiem_tien", "tim_bao", "ket_giao", "bao_thu", "truyen_dao", "luyen_dan", "kham_pha"]


def gen_npcs(regions, professions):
    npcs = []
    used = set()
    origins = ["pham_nhan", "son_da_tan_tu", "co_toc_hau_due", "tong_mon_de_tu", "linh_gioi_di_dan", "thuong_co_di_mach",
               "vo_danh_chi_nhan", "thien_dia_di_linh"]
    for i in range(100):
        while True:
            n = f"{RNG.choice(NPC_SURNAMES)} {RNG.choice(NPC_GIVEN)}"
            if n not in used:
                used.add(n)
                break
        home = regions[(i * 7) % 72] if i >= 24 else regions[i % 12]
        p = NPC_PERSON[i % len(NPC_PERSON)]
        npcs.append({
            "id": f"npc_{i:03d}", "name": n, "personality": p,
            "traits": {"aggression": RNG.randint(0, 100), "greed": RNG.randint(0, 100), "sociability": RNG.randint(0, 100),
                       "diligence": RNG.randint(20, 100)},
            "realm": min(35, home["layer"] * 6 + RNG.randint(0, 5)), "origin": origins[i % 8],
            "profession": professions[i % 12]["id"], "sect": None, "home": home["id"], "goal": NPC_GOALS[i % 8],
            "schedule": [{"hour_from": 0, "activity": "tu_luyen"}, {"hour_from": 8, "activity": RNG.choice(["giao_dich", "kham_pha"])},
                         {"hour_from": 14, "activity": RNG.choice(["ket_giao", "luyen_che"])}, {"hour_from": 20, "activity": "tu_luyen"}],
            "inventory_seed": [RNG.randint(0, 79) for _ in range(3)],
            "dialogue": {"greet": f"{n} khẽ gật đầu: \"Đạo hữu tìm ta có việc gì?\"",
                         "friendly": f"{n} mỉm cười: \"Gặp lại đạo hữu thật là duyên phận.\"",
                         "hostile": f"{n} lạnh lùng: \"Đừng làm phiền ta tu luyện.\""},
            "teaches_dao": DAO_GROUPS[i % 12][0],
        })
    return npcs


# ---------------------------------------------------------------- nghề nghiệp
def gen_professions(v11: bool = True):
    data = [
        ("luyen_dan_su", "Luyện Đan Sư", "Luyện chế đan dược từ linh dược.", ["linh_thuc_su"]),
        ("luyen_khi_su", "Luyện Khí Sư", "Rèn đúc pháp bảo, công cụ.", ["giam_bao_su", "tran_phap_su"]),
        ("tran_phap_su", "Trận Pháp Sư", "Bày trận tụ linh, hộ sơn.", ["luyen_khi_su"]),
        ("phu_luc_su", "Phù Lục Sư", "Vẽ phù chú chiến đấu và hỗ trợ.", ["dao_van_su"]),
        ("linh_thuc_su", "Linh Thực Sư", "Trồng linh dược, cung cấp cho Luyện Đan Sư.", ["luyen_dan_su"]),
        ("ngu_linh_su", "Ngự Linh Sư", "Thuần dưỡng linh thú, chế thức ăn linh thú.", ["linh_thuc_su"]),
        ("thien_co_su", "Thiên Cơ Sư", "Suy diễn thiên cơ, tăng khí vận.", ["giam_bao_su"]),
        ("khoi_loi_su", "Khôi Lỗi Sư", "Chế tạo khôi lỗi chiến đấu.", ["luyen_khi_su"]),
        ("giam_bao_su", "Giám Bảo Sư", "Giám định, phân giải bảo vật.", ["luyen_khi_su"]),
        ("tao_gioi_su", "Tạo Giới Sư", "Kiến tạo nội cảnh, giới thạch.", ["tran_phap_su"]),
        ("dao_van_su", "Đạo Văn Sư", "Khắc đạo văn lên pháp bảo.", ["phu_luc_su", "luyen_khi_su"]),
        ("cong_phap_dien_hoa_su", "Công Pháp Diễn Hóa Sư", "Diễn hóa, sửa khiếm khuyết công pháp.", ["dao_van_su"]),
    ]
    if v11:
        data += [p[:4] for p in V11.NEW_PROFS]
    specs = ["Tinh Thông", "Tiết Kiệm", "Kỳ Tài", "Đại Sư"]
    return [{"id": a, "name": b, "desc": c, "synergy": d, "emoji": f"ui.prof_{a}",
             "tools": [f"tool_{a}_{g}" for g in range(3)],
             "spec_tree": [{"id": slug(s), "name": s, "level_req": 5 + 10 * k,
                            "effect": ["success_pct", "cost_pct", "extra_pct", "quality_pct"][k], "value": [10, -15, 10, 15][k]}
                           for k, s in enumerate(specs)],
             "titles": [{"level": 10, "title": f"{b} Tinh Anh"}, {"level": 30, "title": f"{b} Tông Sư"}],
             "max_level": 60} for a, b, c, d in data]


def gen_recipes(professions, idx, items, skills):
    herbs, pills, ores, mats, arts, insc = idx["herbs"], idx["pills"], idx["ores"], idx["mats"], idx["artifacts"], idx["inscriptions"]
    recipes = []

    def r(prof, out, qty, inputs, level, exp, cur=None):
        recipes.append({"id": f"rc_{prof}_{out}", "profession": prof, "output": out, "qty": qty,
                        "inputs": [{"item": i, "qty": q} for i, q in inputs], "level_req": level, "exp": exp,
                        "cost": {"linh_thach": str(cur or 50 * (level + 1) ** 2)}, "base_success": max(40, 90 - level)})

    for k, pill in enumerate(pills[:40]):
        r("luyen_dan_su", pill, 2, [(herbs[(k * 2) % 80], 2), (herbs[(k * 2 + 1) % 80], 1)], k, 20 + 5 * k)
    for k, art in enumerate(arts[:40]):
        r("luyen_khi_su", art, 1, [(ores[k % 50], 3), (mats[k % len(mats)], 2)], k, 40 + 8 * k)
    for k in range(3):
        r("tran_phap_su", ["tu_linh_tran_ky", "huyen_linh_tran_ky", "thien_linh_tran_ky"][k], 1,
          [("tran_ky", 2 + k), (ores[k * 10], 2)], k * 12, 60 + 30 * k)
    for k in range(8):
        r("phu_luc_su", insc[k], 1, [("phu_chi", 2), ("linh_mac", 1), (herbs[k + 20], 1)], k * 3, 30 + 10 * k)
    for k in range(10):
        r("linh_thuc_su", herbs[k * 7 % 80], 4, [(herbs[k * 7 % 80], 1), ("linh_dich", 1)], k * 4, 15 + 8 * k, 30)
    for k, f in enumerate(idx["foods"]):
        r("ngu_linh_su", f, 3, [(herbs[k * 9], 2), (mats[k], 1)], k * 6, 25 + 10 * k)
    for k in range(4):
        r("thien_co_su", "thien_co_lenh", 1 + k, [("thien_co_ti", 1 + k), ("tinh_sa", 2)], k * 8, 40 + 15 * k)
    for k in range(4):
        r("khoi_loi_su", arts[50 + k], 1, [("khoi_loi_hach", 1), (ores[10 + k], 3)], 6 + k * 8, 70 + 20 * k)
    for k in range(4):
        r("giam_bao_su", "ngo_dao_thach", 1, [(ores[k * 5], 4), ("van_mau", 1)], k * 10, 35 + 12 * k)
    for k in range(4):
        r("tao_gioi_su", "gioi_thach", 1 + k, [("hu_khong_thach", 1 + k), (ores[30 + k], 2)], k * 10, 50 + 20 * k)
    for k in range(8, 20):
        r("dao_van_su", insc[k], 1, [("dao_van_tinh", 1), (insc[k - 8], 1)], (k - 8) * 4, 50 + 10 * k)
    for k in range(4):
        r("cong_phap_dien_hoa_su", "linh_duoc_tinh_hoa", 1, [(herbs[40 + k], 3), ("linh_mac", 2)], k * 10, 45 + 15 * k)
    for rc in recipes:
        for inp in rc["inputs"]:
            assert inp["item"] in items, inp
        assert rc["output"] in items, rc["output"]
    return recipes


# ---------------------------------------------------------------- chiến đấu: kẻ địch, hộ cảnh, boss, phó bản
def gen_enemies(regions):
    kinds = ["Yêu Lang", "Độc Xà", "Thạch Ma", "Âm Hồn", "Hỏa Linh", "Băng Yêu", "Lôi Thú", "Tà Tu", "Khôi Lỗi Cổ", "Hư Không Trùng"]
    enemies = []
    for t in range(40):
        for k in range(2):
            kind = kinds[(t + k * 5) % 10]
            enemies.append({"id": f"enemy_{t:02d}_{k}", "name": f"{kind} {['Sơ', 'Cường', 'Tinh Anh', 'Thống Lĩnh'][t % 4]}",
                            "tier": t, "element": EL_IDS[(t * 2 + k) % 15], **enemy_stats(t, 1.0)})
    guardians = []
    for i, (rn, _, _) in enumerate(REALMS_RAW):
        guardians.append({"id": f"guardian_{i:02d}", "name": f"Hộ Cảnh Linh · {rn}", "tier": i, "element": EL_IDS[i % 15],
                          "phases": 1 + i // 12, **enemy_stats(i, 1.25)})
    bosses = []
    boss_names = ["Hắc Phong Yêu Vương", "Huyết Sa Ma Tôn", "Cửu U Minh Xà", "Vạn Kiếm Tàn Hồn", "Luật Pháp Cự Nhân",
                  "Hỗn Độn Cổ Thú", "Tinh Hà Thôn Phệ Giả", "Kỷ Nguyên Tàn Ảnh", "Bỉ Ngạn Hoa Yêu", "Vô Danh Chi Ảnh",
                  "Quy Tịch Ma Thần", "Nhất Niệm Thiên Ma"]
    for b, n in enumerate(boss_names):
        tier = b * 3 + 2
        st = enemy_stats(tier, 3.0)
        bosses.append({"id": f"boss_{b:02d}", "name": n, "tier": tier, "element": EL_IDS[(b * 4) % 15],
                       "banner": f"banners/boss_{b:02d}.png", "phases": [
                           {"hp_pct": 100, "name": "Giai đoạn I", "atk_mult": 1.0},
                           {"hp_pct": 60, "name": "Giai đoạn II · Cuồng bạo", "atk_mult": 1.35, "status": "burn"},
                           {"hp_pct": 25, "name": "Giai đoạn III · Pháp tướng", "atk_mult": 1.7, "status": "stun"}],
                       "realm_req": max(0, tier - 2), "region_layer": min(5, b // 2),
                       "drops": [{"pool": "artifacts", "grade": min(11, tier // 3), "chance": 35},
                                 {"pool": "realm_mats", "idx": min(35, tier), "chance": 60}], **st})
    dungeons = []
    for d, reg in enumerate(regions[::3]):
        dungeons.append({"id": f"pb_{reg['id']}", "name": f"Phó Bản {reg['name']}", "region": reg["id"],
                         "realm_req": reg["unlock"]["realm"] + 1, "waves": 3, "enemy_tier": reg["layer"] * 6 + 2 + d % 3,
                         "max_party": 4, "boss": f"boss_{min(11, reg['layer'] * 2 + d % 2):02d}"})
    return enemies, guardians, bosses, dungeons


def enemy_stats(tier: int, mult: float) -> dict:
    s = 1.42 ** tier
    return {"hp": int(220 * s * mult), "atk": int(26 * s * mult), "def": int(12 * s * mult),
            "spd": int(10 + tier * 2), "res": min(60, 5 + tier), "dao_luc": int(5 * s * mult)}


# ---------------------------------------------------------------- nhiệm vụ & thành tựu
def gen_quests():
    q = []

    def add(qid, cat, name, objectives, rewards, period=None, **kw):
        q.append({"id": qid, "category": cat, "name": name, "objectives": objectives, "rewards": rewards,
                  "period": period, **kw})

    def obj(event, count, **flt):
        return {"event": event, "count": count, "filter": flt}

    LT = lambda n: {"type": "currency", "key": "linh_thach", "amount": str(n)}
    IT = lambda k, n: {"type": "item", "key": k, "qty": n}
    tut = [("tan_thu_1", "Lần đầu dẫn khí", [obj("CULTIVATION_COMPLETED", 1)], [LT(500), IT("tu_linh_dan", 2)]),
           ("tan_thu_2", "Xem hồ sơ bản thân", [obj("PROFILE_VIEWED", 1)], [LT(300)]),
           ("tan_thu_3", "Khám phá thế giới", [obj("EXPLORE_DONE", 2)], [LT(800), IT("thanh_tam_dan", 2)]),
           ("tan_thu_4", "Ngộ đạo sơ khởi", [obj("DAO_FRAGMENT_GAINED", 1)], [IT("ngo_dao_thach", 1)]),
           ("tan_thu_5", "Đột phá tiểu cảnh", [obj("REALM_ADVANCED", 1)], [LT(1500), IT("co_co_dan", 2)]),
           ("tan_thu_6", "Trận chiến đầu tiên", [obj("BATTLE_WON", 1)], [LT(1000)]),
           ("tan_thu_7", "Học một nghề", [obj("CRAFT_DONE", 1)], [LT(1200), IT("tool_luyen_dan_su_0", 1)]),
           ("tan_thu_8", "Bế quan tĩnh tu", [obj("CLOSED_DOOR_DONE", 1)], [LT(2000), {"type": "title", "key": "so_nhap_dao_mon"}])]
    for i, (qid, n, o, r) in enumerate(tut):
        add(qid, "tan_thu", n, o, r, prev=tut[i - 1][0] if i else None)
    for qid, n, o, r in [("ngay_tu_luyen", "Tu luyện 5 lần", [obj("CULTIVATION_COMPLETED", 5)], [LT(1500)]),
                         ("ngay_kham_pha", "Khám phá 3 lần", [obj("EXPLORE_DONE", 3)], [LT(1200), IT("thanh_tam_dan", 1)]),
                         ("ngay_chien_dau", "Thắng 3 trận", [obj("BATTLE_WON", 3)], [LT(1500)]),
                         ("ngay_che_tao", "Chế tạo 2 lần", [obj("CRAFT_DONE", 2)], [LT(1000)]),
                         ("ngay_npc", "Trò chuyện NPC 2 lần", [obj("NPC_INTERACTED", 2)], [{"type": "currency", "key": "danh_vong", "amount": "5"}]),
                         ("ngay_ngo_dao", "Ngộ đạo 2 lần", [obj("DAO_FRAGMENT_GAINED", 2)], [LT(800)]),
                         ("ngay_diem_danh", "Điểm danh", [obj("CHECKED_IN", 1)], [{"type": "currency", "key": "linh_tinh", "amount": "10"}]),
                         ("ngay_linh_thu", "Cho linh thú ăn", [obj("BEAST_FED", 1)], [LT(600)])]:
        add(qid, "hang_ngay", n, o, r, period="day")
    for qid, n, o, r in [("tuan_tu_luyen", "Tu luyện 40 lần", [obj("CULTIVATION_COMPLETED", 40)], [{"type": "currency", "key": "linh_tinh", "amount": "120"}]),
                         ("tuan_boss", "Hạ 3 boss", [obj("BOSS_DEFEATED", 3)], [IT("ngo_dao_thach", 3)]),
                         ("tuan_pho_ban", "Hoàn thành 3 phó bản", [obj("DUNGEON_CLEARED", 3)], [IT("ruong_tu_chon_linh_duoc", 1)]),
                         ("tuan_che_tao", "Chế tạo 15 lần", [obj("CRAFT_DONE", 15)], [LT(15000)]),
                         ("tuan_giao_dich", "Giao dịch 3 lần", [obj("TRADE_DONE", 3)], [LT(8000)]),
                         ("tuan_tong_mon", "Cống hiến tông môn 5 lần", [obj("SECT_DONATED", 5)], [{"type": "currency", "key": "cong_hien", "amount": "100"}])]:
        add(qid, "hang_tuan", n, o, r, period="week")
    for qid, n, o, r in [("thang_dot_pha", "Đột phá 5 lần", [obj("REALM_ADVANCED", 5)], [{"type": "currency", "key": "dao_tinh", "amount": "5"}]),
                         ("thang_kham_pha", "Khám phá 100 lần", [obj("EXPLORE_DONE", 100)], [IT("ruong_tu_chon_nguyen_lieu", 2)]),
                         ("thang_boss", "Hạ 15 boss", [obj("BOSS_DEFEATED", 15)], [IT("ruong_tu_chon_phap_bao", 1)]),
                         ("thang_diem_danh", "Điểm danh 20 ngày", [obj("CHECKED_IN", 20)], [{"type": "currency", "key": "ky_nguyen_an", "amount": "1"}])]:
        add(qid, "hang_thang", n, o, r, period="month")
    story = ["Khởi Đầu Phàm Trần", "Linh Hải Dậy Sóng", "Bí Mật Huyền Mạch", "Đạo Thai Thành Hình", "Tướng Hiện Linh Hoang",
             "Vạn Tượng Quy Tâm", "Thần Chiếu Huyền Thiên", "Vô Cấu Chi Lộ", "Hư Mệnh Nghịch Thiên", "Thiên Tâm Vấn Đạo"]
    for i, n in enumerate(story):
        add(f"cot_truyen_{i + 1}", "cot_truyen", n, [obj("REALM_ADVANCED", 1, major=True, realm=i + 1)],
            [LT(3000 * (i + 1) ** 2), IT("ngo_dao_thach", 1 + i // 3)], prev=f"cot_truyen_{i}" if i else None)
    for p in gen_professions():
        add(f"nghe_{p['id']}", "nghe_nghiep", f"Nhập môn {p['name']}", [obj("CRAFT_DONE", 3, profession=p["id"])],
            [IT(p["tools"][0], 1), LT(2000)])
    for qid, n, o, r in [("tm_gia_nhap", "Gia nhập tông môn", [obj("SECT_JOINED", 1)], [{"type": "currency", "key": "cong_hien", "amount": "50"}]),
                         ("tm_cong_hien", "Cống hiến 10 lần", [obj("SECT_DONATED", 10)], [{"type": "currency", "key": "cong_hien", "amount": "200"}]),
                         ("tm_luan_dao", "Tham gia luận đạo", [obj("SECT_DEBATE", 1)], [IT("ngo_dao_thach", 2)]),
                         ("tm_xay_dung", "Nâng cấp kiến trúc", [obj("SECT_BUILT", 1)], [{"type": "currency", "key": "cong_hien", "amount": "150"}])]:
        add(qid, "tong_mon", n, o, r)
    for qid, n, o, r in [("npc_ket_giao", "Kết giao 5 NPC", [obj("NPC_INTERACTED", 5)], [{"type": "currency", "key": "danh_vong", "amount": "20"}]),
                         ("npc_tang_qua", "Tặng quà NPC 3 lần", [obj("NPC_GIFTED", 3)], [LT(3000)]),
                         ("npc_luan_dao", "Luận đạo với NPC", [obj("NPC_DEBATED", 2)], [IT("ngo_dao_thach", 1)]),
                         ("npc_tri_ky", "Có NPC hảo cảm ≥ 50", [obj("NPC_FAVOR_REACHED", 1, min_favor=50)], [{"type": "title", "key": "tri_ky_khap_noi"}]),
                         ("npc_giao_dich", "Mua của NPC 3 lần", [obj("SHOP_BOUGHT", 3)], [LT(2000)])]:
        add(qid, "npc", n, o, r)
    for qid, n, o, r in [("dd_thuc_tinh", "Thức tỉnh đại đạo", [obj("DAO_AWAKENED", 1)], [IT("ngo_dao_thach", 2)]),
                         ("dd_ket_hop", "Kết hợp 5 mảnh đạo lý", [obj("DAO_FRAGMENTS_COMBINED", 5)], [LT(5000)]),
                         ("dd_ba_dao", "Lĩnh ngộ 3 đại đạo", [obj("DAO_AWAKENED", 3)], [{"type": "currency", "key": "dao_tinh", "amount": "2"}]),
                         ("dd_dao_chung", "Đạo chủng tiến hóa", [obj("DAO_SEED_EVOLVED", 1)], [LT(4000)])]:
        add(qid, "dai_dao", n, o, r)
    for qid, n, o, r in [("nc_khai_mo", "Xây kiến trúc nội cảnh", [obj("INNER_BUILT", 1)], [LT(3000)]),
                         ("nc_thu_hoach", "Thu hoạch nội cảnh 3 lần", [obj("INNER_HARVESTED", 3)], [IT("linh_duoc_tinh_hoa", 1)]),
                         ("nc_mo_rong", "Mở rộng nội cảnh", [obj("INNER_EXPANDED", 1)], [LT(2500)]),
                         ("nc_tien_hoa", "Nội cảnh tiến giai", [obj("INNER_STAGE_UP", 1)], [{"type": "currency", "key": "linh_tinh", "amount": "100"}])]:
        add(qid, "noi_canh", n, o, r)
    for qid, n, o, r in [("tg_kham_pha_10", "Phát hiện 10 khu vực", [obj("REGION_DISCOVERED", 10)], [LT(10000)]),
                         ("tg_su_kien", "Tham gia sự kiện thế giới", [obj("WORLD_EVENT_JOINED", 1)], [IT("ngo_dao_thach", 1)]),
                         ("tg_bi_canh", "Vượt bí cảnh", [obj("SECRET_REALM_CLEARED", 2)], [LT(6000)]),
                         ("tg_dong_gop", "Đóng góp khai phá 20 lần", [obj("EXPLORE_DONE", 20)], [{"type": "currency", "key": "danh_vong", "amount": "15"}])]:
        add(qid, "the_gioi", n, o, r)
    for qid, n, o, r in [("an_that_bai", "Thất bại là mẹ thành công", [obj("BREAKTHROUGH_FAILED", 5)], [{"type": "title", "key": "bat_khuat_dao_tam"}]),
                         ("an_tieu_dao", "Kẻ tiêu dao", [obj("CLOSED_DOOR_DONE", 20)], [LT(20000)]),
                         ("an_tham_lam", "Kẻ thu gom", [obj("ITEM_ACQUIRED", 500)], [LT(15000)]),
                         ("an_luan_hoi", "Bánh xe luân hồi", [obj("REINCARNATED", 1)], [{"type": "title", "key": "luan_hoi_giả"}]),
                         ("an_pha_han", "Phá vỡ giới hạn", [obj("LIMIT_BROKEN", 1)], [{"type": "currency", "key": "dao_tinh", "amount": "3"}]),
                         ("an_tu_luyen_qua_do", "Tẩu hỏa nhập ma", [obj("CULTIVATION_COMPLETED", 1, exhausted=True)], [IT("thanh_tam_dan", 3)])]:
        add(qid, "an", n, o, r, hidden=True)
    return q


def gen_achievements():
    a = []

    def add(aid, name, event, count, rewards, hidden=False, flt=None):
        a.append({"id": aid, "name": name, "event": event, "count": count, "filter": flt or {}, "rewards": rewards, "hidden": hidden})

    LT = lambda n: [{"type": "currency", "key": "linh_thach", "amount": str(n)}]
    for c in [1, 50, 500, 5000]:
        add(f"tu_luyen_{c}", f"Khổ tu {c} lần", "CULTIVATION_COMPLETED", c, LT(c * 30))
    for r in [3, 6, 12, 18, 24, 30, 36]:
        add(f"canh_gioi_{r}", f"Đạt đại cảnh giới thứ {r}", "REALM_ADVANCED", 1,
            LT(5000 * r * r) + [{"type": "title", "key": f"realm_title_{r}"}], flt={"realm_gte": r - 1, "major": True})
    for c in [10, 100, 1000]:
        add(f"kham_pha_{c}", f"Lữ khách {c}", "EXPLORE_DONE", c, LT(c * 50))
    for c in [10, 100, 500]:
        add(f"chien_thang_{c}", f"Chiến thắng {c} trận", "BATTLE_WON", c, LT(c * 80))
    for c in [1, 10, 50]:
        add(f"boss_{c}", f"Diệt {c} boss", "BOSS_DEFEATED", c, LT(c * 1000))
    for c in [10, 100, 500]:
        add(f"che_tao_{c}", f"Thợ thủ công {c}", "CRAFT_DONE", c, LT(c * 60))
    for c in [1, 5, 20]:
        add(f"dao_{c}", f"Lĩnh ngộ {c} đại đạo", "DAO_AWAKENED", c, [{"type": "currency", "key": "dao_tinh", "amount": str(c)}])
    for c in [7, 30, 100]:
        add(f"diem_danh_{c}", f"Điểm danh {c} ngày", "CHECKED_IN", c, [{"type": "currency", "key": "linh_tinh", "amount": str(c * 5)}])
    add("giftcode_1", "Người săn quà", "GIFTCODE_REDEEMED", 1, LT(1000))
    add("den_bu_1", "Bất diệt sau sự cố", "COMPENSATION_CLAIMED", 1, LT(1000))
    add("linh_thu_1", "Kết duyên linh thú", "BEAST_BONDED", 1, LT(2000))
    add("linh_thu_5", "Bách thú chi chủ", "BEAST_BONDED", 5, LT(10000))
    add("tong_mon_1", "Nhập tông", "SECT_JOINED", 1, LT(2000))
    add("luan_hoi_1", "Kiếp sau gặp lại", "REINCARNATED", 1, LT(50000), hidden=True)
    add("that_bai_10", "Bại nhi bất nản", "BREAKTHROUGH_FAILED", 10, LT(8000), hidden=True)
    add("pha_han_1", "Phá Hạn Giả", "LIMIT_BROKEN", 1, LT(10000))
    add("giao_dich_10", "Thương nhân", "TRADE_DONE", 10, LT(5000))
    add("noi_canh_8", "Độc lập kỷ nguyên", "INNER_STAGE_UP", 7, LT(5_000_000), hidden=True)
    return a


def gen_titles():
    t = {
        "khai_gioi_gia": {"name": "Khai Giới Giả", "bonus": {"cultivation_pct": 2}},
        "ky_nguyen_tai_khoi": {"name": "Kỷ Nguyên Tái Khởi", "bonus": {"cultivation_pct": 3}},
        "bat_diet_chi_nhan": {"name": "Bất Diệt Chi Nhân", "bonus": {"hp": 5}},
        "so_nhap_dao_mon": {"name": "Sơ Nhập Đạo Môn", "bonus": {}},
        "tri_ky_khap_noi": {"name": "Tri Kỷ Khắp Nơi", "bonus": {"npc_favor_pct": 10}},
        "bat_khuat_dao_tam": {"name": "Bất Khuất Đạo Tâm", "bonus": {"breakthrough_pct": 2}},
        "luan_hoi_giả": {"name": "Luân Hồi Giả", "bonus": {"cultivation_pct": 2}},
        "pha_han_gia": {"name": "Phá Hạn Giả", "bonus": {"atk": 3}},
        "dao_van_doc_nhat": {"name": "Đạo Văn Độc Nhất", "bonus": {"dao_luc": 5}},
    }
    for r in [3, 6, 12, 18, 24, 30, 36]:
        t[f"realm_title_{r}"] = {"name": f"{REALMS_RAW[r - 1][0]} Chân Nhân", "bonus": {"cultivation_pct": r // 6 + 1}}
    for p in gen_professions():
        for tt in p["titles"]:
            t[slug(tt["title"])] = {"name": tt["title"], "bonus": {"craft_pct": 3 if tt["level"] == 10 else 8}}
    return t


def gen_origins():
    rows = [
        ("pham_nhan", "Phàm Nhân", "Xuất thân bình thường nhưng đạo tâm kiên định.", {"dao_tam": 8, "khi_van": 2}, {"ngo_tinh": -1}, "Cảm nhận lòng người: +10% hảo cảm NPC.", {"npc_favor_pct": 10}),
        ("son_da_tan_tu", "Sơn Dã Tán Tu", "Lang bạt sơn dã, giỏi sinh tồn.", {"the_chat": 4, "khi_van": 3}, {"dao_tam": -2}, "+15% vật phẩm khi khám phá.", {"drop_pct": 15}),
        ("co_toc_hau_due", "Cổ Tộc Hậu Duệ", "Mang huyết mạch cổ tộc.", {"the_chat": 6, "linh_luc": 10}, {"khi_van": -2}, "Thể chất dễ tiến hóa.", {"body_evolve_pct": 15}),
        ("tong_mon_de_tu", "Tông Môn Đệ Tử", "Được tông môn bồi dưỡng.", {"ngo_tinh": 2, "linh_luc": 8}, {"the_chat": -1}, "+10% cống hiến tông môn.", {"contribution_pct": 10}),
        ("linh_gioi_di_dan", "Linh Giới Di Dân", "Đến từ linh giới xa xôi.", {"than_hon": 5, "linh_luc": 6}, {"dao_tam": -2}, "+8% linh khí hấp thu.", {"cultivation_pct": 8}),
        ("thuong_co_di_mach", "Thượng Cổ Di Mạch", "Hậu nhân thượng cổ, dễ ngộ đạo.", {"ngo_tinh": 3, "than_hon": 3}, {"khi_van": -3, "the_chat": -2}, "+15% cảm ngộ.", {"cam_ngo_pct": 15}),
        ("vo_danh_chi_nhan", "Vô Danh Chi Nhân", "Không ai biết lai lịch.", {"khi_van": 6}, {"linh_luc": -5}, "Nhân quả nhẹ: karma dao động ít hơn.", {"karma_pct": -30}),
        ("thien_dia_di_linh", "Thiên Địa Dị Linh", "Sinh ra từ linh khí thiên địa.", {"linh_luc": 12, "than_hon": 4}, {"dao_tam": -4, "khi_van": -2}, "Mệt mỏi tu luyện hồi nhanh.", {"fatigue_recovery_pct": 25}),
    ]
    return [{"id": a, "name": b, "desc": c, "bonus": d, "penalty": e, "perk": f, "perk_effect": g,
             "questline": "cot_truyen_1", "rarity_weight": [30, 20, 12, 15, 10, 6, 5, 2][i]}
            for i, (a, b, c, d, e, f, g) in enumerate(rows)]


def gen_orientations():
    return [{"id": "kiem_tu", "name": "Kiếm Tu", "desc": "Công kích sắc bén.", "bonus": {"atk": 8}},
            {"id": "the_tu", "name": "Thể Tu", "desc": "Rèn thân bất hoại.", "bonus": {"hp": 10, "def": 5}},
            {"id": "phap_tu", "name": "Pháp Tu", "desc": "Đạo lực hùng hậu.", "bonus": {"dao_luc": 10}},
            {"id": "dan_tu", "name": "Đan Tu", "desc": "Tinh thông luyện chế.", "bonus": {"craft_pct": 10}},
            {"id": "hon_tu", "name": "Hồn Tu", "desc": "Thần hồn cường đại.", "bonus": {"res": 8}},
            {"id": "tieu_dao", "name": "Tiêu Dao Tu", "desc": "Tùy duyên, tốc độ cao.", "bonus": {"spd": 8}}]


def gen_meridians():
    names = ["Thủ Thái Âm", "Thủ Dương Minh", "Túc Dương Minh", "Túc Thái Âm", "Thủ Thiếu Âm", "Thủ Thái Dương",
             "Túc Thái Dương", "Túc Thiếu Âm", "Thủ Quyết Âm", "Thủ Thiếu Dương", "Túc Thiếu Dương", "Túc Quyết Âm"]
    return [{"idx": i, "name": f"{n} Kinh", "stat": STAT_KEYS[i % 6], "max_level": 9} for i, n in enumerate(names)]


def gen_shops(items, idx):
    shop = []
    for i, iid in enumerate(idx["pills"][:20] + idx["herbs"][:15] + idx["ores"][:10] + ["ngo_dao_thach", "phu_chi", "linh_mac",
                                                                                       "tran_ky", "linh_dich", "khai_mach_dan", "tu_linh_tran_ky"]
                            + [f"tool_{p}_0" for p in TOOLS] + idx["foods"][:2]):
        it = items[iid]
        shop.append({"item": iid, "price": str(max(20, it["value"] * 2)), "currency": "linh_thach",
                     "daily_limit": 5 if it["grade"] >= 3 else 50, "realm_req": it["grade"] * 3 // 2})
    for iid, price in [("ruong_tu_chon_linh_duoc", 300), ("ngo_dao_thach", 40), ("tay_can_lenh", 800)]:
        shop.append({"item": iid, "price": str(price), "currency": "linh_tinh", "daily_limit": 2, "realm_req": 0})
    for iid in idx["legacies"][:6]:
        shop.append({"item": iid, "price": str(items[iid]["value"] // 20), "currency": "cong_hien", "daily_limit": 1, "realm_req": items[iid]["grade"] * 2})
    return shop


def gen_world_events(regions):
    return [
        {"id": "linh_khi_trieu", "name": "Linh Khí Triều Dâng", "effect": {"spirit_qi_mult": 1.5}, "hours": 6, "weight": 30},
        {"id": "yeu_thu_bao_dong", "name": "Yêu Thú Bạo Động", "effect": {"enemy_mult": 1.3, "drop_mult": 1.6}, "hours": 4, "weight": 25},
        {"id": "bi_canh_khai_mo", "name": "Bí Cảnh Khai Mở", "effect": {"secret_drop_mult": 2.0}, "hours": 8, "weight": 15},
        {"id": "dao_van_hien_the", "name": "Đạo Văn Hiển Thế", "effect": {"fragment_mult": 2.0}, "hours": 5, "weight": 15},
        {"id": "thien_kiep_phong_ba", "name": "Thiên Kiếp Phong Ba", "effect": {"breakthrough_bonus": 5}, "hours": 3, "weight": 10},
        {"id": "thuong_hoi_dai_hoi", "name": "Thương Hội Đại Hội", "effect": {"shop_discount": 0.85}, "hours": 12, "weight": 5},
    ]


def gen_rewards_config():
    giftcodes = [
        {"code": "THAISOV1", "name": "Quà Ra Mắt V1", "kind": "ra_mat", "description": "Mừng Thái Sơ Đạo Giới V1.0.0 ra mắt.",
         "rewards": [{"type": "currency", "key": "linh_thach", "amount": "50000"}, {"type": "currency", "key": "linh_tinh", "amount": "500"},
                     {"type": "item", "key": "tu_linh_dan", "qty": 30}, {"type": "item", "key": "co_co_dan", "qty": 10},
                     {"type": "item", "key": "ngo_dao_thach", "qty": 5}, {"type": "item", "key": "scroll_khoi_nguyen_dao_kinh", "qty": 1},
                     {"type": "title", "key": "khai_gioi_gia"}],
         "per_user_limit": 1, "total_limit": 0, "min_realm": 0, "version": "1.0.0", "permanent": True},
        {"code": "KHAIDAOKYNGUYEN", "name": "Khai Đạo Kỷ Nguyên", "kind": "ra_mat", "description": "Quà khai mở kỷ nguyên.",
         "rewards": [{"type": "currency", "key": "linh_thach", "amount": "100000"}, {"type": "currency", "key": "linh_tinh", "amount": "1000"},
                     {"type": "item", "key": "ngo_dao_thach", "qty": 20}, {"type": "item", "key": "linh_duoc_tinh_hoa", "qty": 10},
                     {"type": "item", "key": "phap_bao_khoi_nguyen", "qty": 1}],
         "per_user_limit": 1, "total_limit": 0, "min_realm": 0, "version": "1.0.0", "permanent": True},
        V11.GIFTCODE,
    ]
    comp_templates = [
        {"id": "bao_tri_lon", "name": "Gói Đền Bù Bảo Trì Lớn", "kind": "bao_tri",
         "rewards": [{"type": "currency", "key": "linh_thach", "amount": "300000"}, {"type": "currency", "key": "linh_tinh", "amount": "3000"},
                     {"type": "item", "key": "tu_linh_dan", "qty": 50}, {"type": "item", "key": "co_co_dan", "qty": 30},
                     {"type": "item", "key": "ngo_dao_thach", "qty": 30}, {"type": "currency", "key": "dao_tinh", "amount": "10"},
                     {"type": "item", "key": "ruong_tu_chon_linh_duoc", "qty": 3}, {"type": "title", "key": "ky_nguyen_tai_khoi"},
                     {"type": "buff", "key": "cultivation_speed", "pct": 25, "hours": 72}]},
        {"id": "su_co_nghiem_trong", "name": "Gói Đền Bù Sự Cố Nghiêm Trọng", "kind": "loi_database",
         "rewards": [{"type": "currency", "key": "linh_thach", "amount": "1000000"}, {"type": "currency", "key": "linh_tinh", "amount": "10000"},
                     {"type": "item", "key": "ngo_dao_thach", "qty": 100}, {"type": "currency", "key": "dao_tinh", "amount": "50"},
                     {"type": "item", "key": "co_co_dan", "qty": 30}, {"type": "item", "key": "ruong_tu_chon_nguyen_lieu", "qty": 10},
                     {"type": "item", "key": "ruong_tu_chon_phap_bao", "qty": 3}, {"type": "title", "key": "bat_diet_chi_nhan"},
                     {"type": "buff", "key": "cultivation_speed", "pct": 30, "hours": 168}]},
        V11.COMP_TEMPLATE,
    ]
    comp_kinds = {"bao_tri": "Đền bù bảo trì", "mat_ket_noi": "Đền bù mất kết nối", "loi_database": "Đền bù lỗi database",
                  "loi_gameplay": "Đền bù lỗi gameplay", "cap_nhat": "Đền bù cập nhật", "rollback": "Đền bù rollback",
                  "ca_nhan": "Đền bù cá nhân", "toan_may_chu": "Đền bù toàn máy chủ", "lien_may_chu": "Đền bù liên máy chủ"}
    code_kinds = {"tan_thu": "Code tân thủ", "ra_mat": "Code ra mắt", "cap_nhat": "Code cập nhật", "bao_tri": "Code bảo trì",
                  "su_kien": "Code sự kiện", "den_bu": "Code đền bù", "gioi_han": "Code giới hạn", "ca_nhan": "Code cá nhân",
                  "may_chu": "Code dành riêng máy chủ", "vinh_vien": "Code vĩnh viễn"}
    welfare = {
        # Hành trang nhập đạo: cấp MỘT lần cho mỗi tài khoản (luân hồi không nhận lại)
        "starter_kit": [{"type": "item", "key": "tu_linh_dan", "qty": 3}, {"type": "item", "key": "co_co_dan", "qty": 1},
                        {"type": "item", "key": "van_tuong_kiem", "qty": 1}, {"type": "currency", "key": "linh_thach", "amount": "1000"}],
        "newbie": [{"type": "currency", "key": "linh_thach", "amount": "5000"}, {"type": "item", "key": "tu_linh_dan", "qty": 5},
                   {"type": "item", "key": "thanh_tam_dan", "qty": 3}, {"type": "item", "key": "tool_linh_thuc_su_0", "qty": 1}],
        "checkin_base": [{"type": "currency", "key": "linh_thach", "amount": "1000"}, {"type": "currency", "key": "linh_tinh", "amount": "5"}],
        "checkin_streak_bonus": {"7": [{"type": "item", "key": "ngo_dao_thach", "qty": 1}],
                                 "14": [{"type": "item", "key": "ruong_tu_chon_linh_duoc", "qty": 1}],
                                 "30": [{"type": "currency", "key": "dao_tinh", "amount": "3"}]},
        "realm_milestones": {str(r): [{"type": "currency", "key": "linh_thach", "amount": str(2000 * r * r)},
                                      {"type": "item", "key": "co_co_dan", "qty": 2 + r // 3}] for r in range(1, 36)},
        "community": {"goal_key": "community_cultivations", "goal": 1000,
                      "rewards": [{"type": "currency", "key": "linh_tinh", "amount": "50"}, {"type": "item", "key": "tu_linh_dan", "qty": 5}]},
        "event_exchange": {"item": "phao_hoa_khai_gioi", "qty": 10,
                           "rewards": [{"type": "item", "key": "ruong_tu_chon_linh_duoc", "qty": 1}]},
    }
    return {"giftcodes": giftcodes, "compensation_templates": comp_templates, "compensation_kinds": comp_kinds,
            "code_kinds": code_kinds, "welfare": welfare}


def main():
    techs, skills = gen_techniques()
    beast_foods = ["Linh Cốc", "Huyết Nhục Linh Thú", "Linh Quả Tạp", "Long Huyết Thảo Bánh", "Phượng Hoàng Mật"]
    items, idx = gen_items(techs, skills, beast_foods)
    regions = gen_regions()
    realms = gen_realms(idx["realm_mats"])
    roots, bodies, mutations = gen_talents()
    beasts = gen_beasts(regions)
    profs = gen_professions()
    npcs = gen_npcs(regions, gen_professions(v11=False))  # NPC V1.0 giữ nguyên
    items.update({i["id"]: i for i in V11.items_v11()})
    recipes = gen_recipes(profs, idx, items, skills) + V11.recipes_v11(idx["ores"])
    enemies, guardians, bosses, dungeons = gen_enemies(regions)
    for reg in regions:
        reg["resources"] = [idx["herbs"][(reg["idx"] * 3 + k) % 80] for k in range(3)] + \
                           [idx["ores"][(reg["idx"] * 2 + k) % 50] for k in range(2)] + \
                           [idx["realm_mats"][min(35, reg["layer"] * 6 + k)] for k in range(0, 6, 2)]
        reg["beasts"] = [b["id"] for b in beasts if reg["id"] in b["habitat"]] or \
                        [b["id"] for b in beasts if b["tier"] // 2 == reg["layer"] and b["stage"] == 0][:3]
        reg["npcs"] = [n["id"] for n in npcs if n["home"] == reg["id"]]
        reg["enemies"] = [e["id"] for e in enemies if reg["layer"] * 6 <= e["tier"] <= reg["layer"] * 6 + 7][:6]
    rcfg = gen_rewards_config()
    for r in realms:
        for res in r["resources"]:
            if "item" in res:
                assert res["item"] in items
    for gc in rcfg["giftcodes"] + rcfg["compensation_templates"]:
        for rw in gc["rewards"]:
            if rw["type"] == "item":
                assert rw["key"] in items, rw
    dump("meta", {"version": "1.1.0", "codename": "Vạn Vật Khai Đạo", "grades": GRADES, "grade_colors": GRADE_COLORS,
                  "elements": [{"id": a, "name": b, "emoji": c} for a, b, c in ELEMENTS], "counters": COUNTERS,
                  "generates": GENERATES, "eras": [{"name": a, "desc": b} for a, b in ERAS],
                  "mechanics": [{"id": a, "desc": b} for a, b in MECHANICS], "mastery_names": MASTERY,
                  "dao_levels": DAO_LEVELS, "weathers": WEATHERS, "personalities": PERSONALITIES})
    dump("currencies", CURRENCIES)
    dump("realms", realms)
    dump("daos", gen_daos())
    dump("spirit_roots", roots)
    dump("bodies", bodies)
    dump("mutations", mutations)
    dump("dao_seed", gen_dao_seed())
    dump("inner_world", gen_inner_world())
    dump("techniques", techs)
    dump("skills", skills)
    dump("items", list(items.values()))
    dump("beasts", beasts)
    dump("regions", regions)
    dump("npcs", npcs)
    dump("professions", profs)
    dump("recipes", recipes)
    dump("enemies", {"enemies": enemies, "guardians": guardians, "bosses": bosses, "dungeons": dungeons})
    dump("quests", gen_quests() + V11.quests_v11())
    dump("achievements", gen_achievements() + V11.achievements_v11())
    dump("titles", gen_titles() | V11.titles_v11())
    dump("origins", gen_origins())
    dump("orientations", gen_orientations())
    dump("meridians", gen_meridians())
    dump("shop", gen_shops(items, idx))
    dump("world_events", gen_world_events(regions) + [V11.OMEN_EVENT])
    dump("rewards_config", rcfg)
    for name, table in V11.tables_v11().items():
        dump(name, table)
    print(f"realms={len(realms)} daos=108 roots={len(roots)} bodies={len(bodies)} mutations={len(mutations)} "
          f"techs={len(techs)} skills={len(skills)} items={len(items)} beasts={len(beasts)} regions={len(regions)} "
          f"npcs={len(npcs)} recipes={len(recipes)} legacies={len(idx['legacies'])}")


if __name__ == "__main__":
    main()
