"""Dữ liệu V1.1.0 «Vạn Vật Khai Đạo» — gọi từ tools/gen_data.py (không dùng RNG chung nên dữ liệu V1.0 giữ nguyên)."""
from __future__ import annotations

NEW_PROFS = [
    ("khai_linh_su", "Khai Linh Sư", "Tăng tỉ lệ thức tỉnh linh vật.", ["dien_hoa_su", "ngu_linh_su"], "Linh Khế Bút"),
    ("menh_van_su", "Mệnh Văn Sư", "Tăng thưởng thiên mệnh, khắc mệnh văn.", ["thien_co_su", "nhan_qua_su"], "Mệnh Bàn"),
    ("nhan_qua_su", "Nhân Quả Sư", "Giảm giá phải trả khi cắt nhân quả.", ["menh_van_su"], "Nhân Quả La Bàn"),
    ("su_dao_su", "Sử Đạo Sư", "Tăng điểm tri thức Đạo Tàng.", ["dao_thong_su"], "Sử Đạo Trúc Giản"),
    ("thoi_khong_su", "Thời Không Sư", "Tăng ổn định khi vào dòng thời gian.", ["tao_gioi_su"], "Thời Không Sa Lậu"),
    ("thien_luat_su", "Thiên Luật Sư", "Tăng công đức, tác động thiên luật.", ["dao_van_su"], "Thiên Luật Thước"),
    ("dao_thong_su", "Đạo Thống Sư", "Tăng uy vọng đạo thống.", ["su_dao_su"], "Đạo Thống Ấn Tỷ"),
    ("dien_hoa_su", "Diễn Hóa Sư", "Tăng linh tính khi nuôi linh vật.", ["khai_linh_su"], "Diễn Hóa Đỉnh"),
]

SPIRIT_KINDS = [  # id, tên, chỉ số cộng, %/giai đoạn, cách gắn đối tượng
    ("dan_duoc", "Đan Dược", "hp", 1.0, {"type": "item", "category": "dan_duoc", "qty": 5}, "🧪"),
    ("linh_thach", "Linh Thạch", "drop_pct", 0.8, {"type": "currency", "currency": "linh_thach", "amount": "100000"}, "💎"),
    ("cong_phap", "Công Pháp", "cultivation_pct", 0.8, {"type": "technique"}, "📖"),
    ("tran_phap", "Trận Pháp", "def", 1.0, {"type": "item", "ids": ["tu_linh_tran_ky", "huyen_linh_tran_ky", "thien_linh_tran_ky"], "qty": 2}, "🔯"),
    ("linh_mach", "Linh Mạch", "cultivation_pct", 0.8, {"type": "region"}, "🌊"),
    ("co_thu", "Cổ Thụ", "fatigue_recovery_pct", 2.0, {"type": "region", "terrains": ["Rừng", "Thung lũng", "Đảo", "Bình nguyên"]}, "🌳"),
    ("son_mach", "Sơn Mạch", "def", 1.0, {"type": "region", "terrains": ["Núi", "Hang động", "Vực sâu", "Băng nguyên"]}, "⛰️"),
    ("bi_canh", "Bí Cảnh", "drop_pct", 0.8, {"type": "secret"}, "🌀"),
    ("tong_mon", "Tông Môn", "contribution_pct", 2.0, {"type": "sect"}, "🏯"),
    ("noi_canh", "Nội Cảnh", "dao_luc", 1.0, {"type": "inner", "stage": 1}, "🌌"),
]
SPIRIT_STAGES = [  # exp cần để LÊN giai đoạn này
    {"name": "Vô Linh"},
    {"name": "Sơ Sinh Linh Tính", "exp": 50, "realm": 0, "essence": 1, "chance": 90},
    {"name": "Khai Linh Trí", "exp": 200, "realm": 2, "essence": 2, "chance": 75},
    {"name": "Ngưng Linh Thể", "exp": 600, "realm": 5, "essence": 3, "chance": 60},
    {"name": "Tự Thành Ý Chí", "exp": 1500, "realm": 9, "essence": 5, "chance": 50},
    {"name": "Hóa Sinh Đạo Linh", "exp": 3500, "realm": 14, "essence": 8, "chance": 40},
    {"name": "Vạn Vật Thành Đạo", "exp": 8000, "realm": 20, "essence": 12, "chance": 30},
]
PERSONALITIES = {
    "on_hoa": {"name": "Ôn hòa", "like": "talk", "lines": ["Hôm nay linh khí thật êm.", "Ở bên đạo hữu, ta thấy yên lòng.", "Cứ từ từ, đại đạo còn dài."]},
    "ngao_man": {"name": "Ngạo mạn", "like": "feed", "lines": ["Hừ, ngươi đến muộn.", "Ta miễn cưỡng nghe ngươi nói.", "Chút linh khí này mà cũng khoe?"]},
    "tinh_nghich": {"name": "Tinh nghịch", "like": "talk", "lines": ["Bắt được ta thì ta cho quà!", "Chơi thêm chút nữa đi!", "Ta vừa giấu một viên linh thạch đấy."]},
    "tram_mac": {"name": "Trầm mặc", "like": "feed", "lines": ["…", "Ta nghe.", "Đạo ở trong tĩnh."]},
    "hieu_chien": {"name": "Hiếu chiến", "like": "goal", "lines": ["Khi nào lại xuất chiến?", "Máu nóng của ta đang sôi!", "Kẻ địch đâu rồi?"]},
    "hieu_ky": {"name": "Hiếu kỳ", "like": "goal", "lines": ["Bên kia núi có gì vậy?", "Kể ta nghe chuyện hôm nay đi.", "Ta muốn nhìn thấy tinh hải."]},
}
SPIRIT_GOALS = [
    {"id": "tu_hanh", "name": "Cùng tu luyện", "event": "CULTIVATION_COMPLETED", "count": 10, "exp": 60},
    {"id": "du_ngoan", "name": "Du ngoạn thiên hạ", "event": "EXPLORE_DONE", "count": 8, "exp": 60},
    {"id": "chinh_chien", "name": "Chinh chiến", "event": "BATTLE_WON", "count": 6, "exp": 70},
    {"id": "ngo_dao", "name": "Lắng nghe đạo âm", "event": "DAO_FRAGMENT_GAINED", "count": 5, "exp": 60},
    {"id": "che_tac", "name": "Xem chế tác", "event": "CRAFT_DONE", "count": 6, "exp": 60},
    {"id": "ket_giao", "name": "Làm quen nhân thế", "event": "NPC_INTERACTED", "count": 4, "exp": 60},
]

TIMELINES = [
    ("mat_phap", "Mạt Pháp Kỷ", "Linh khí suy kiệt", 1, ["Tàn Linh Tinh", "Khô Tuyền Thủy", "Mạt Pháp Tro"],
     ["Lão Tàn", "Cố Vô Linh", "Tiểu Mộc", "Thẩm Khô", "Bạch Cốt Nhân"],
     [("Giếng linh cạn", ["Đào sâu mạch giếng", "Chia nước cho dân", "Phong ấn giếng"]),
      ("Tông môn hoang phế", ["Dựng lại sơn môn", "Lục tìm tàng khố", "Đọc bia cổ"]),
      ("Đoàn người di cư", ["Hộ tống đoàn người", "Đoạt linh thạch dự trữ", "Chỉ đường rồi rời đi"]),
      ("Trận nhãn cuối cùng", ["Truyền linh lực giữ trận", "Rút trận lấy linh", "Quan sát trận văn"]),
      ("Hơi thở cuối của linh mạch", ["Hiến linh cứu mạch", "Luyện hóa linh mạch", "Ghi lại đạo vận"])],
     ["Linh Tuyền Tái Sinh", "Độc Chiếm Tàn Linh", "Người Chép Mạt Pháp"]),
    ("van_thu", "Vạn Thú Kỷ", "Linh thú thống trị", 4, ["Thú Vương Lân", "Huyết Nguyệt Nha", "Bách Thú Phù"],
     ["Kim Sư Vương", "A Lang", "Hồ Tam Nương", "Quy Tướng", "Vũ Hoàng"],
     [("Trại nhốt nhân tộc", ["Đàm phán thả người", "Phá trại trong đêm", "Trà trộn dò xét"]),
      ("Săn hội trăng máu", ["Bảo vệ thú non", "Tranh đoạt thủ khoa", "Ghi chép tập tính"]),
      ("Hội đồng bách thú", ["Nói lý trước hội đồng", "Thách đấu thú tướng", "Lặng nghe tranh luận"]),
      ("Hang thú vương", ["Chữa thương cho vương", "Ám sát thú vương", "Tìm cổ khế ước"]),
      ("Đêm đổi ngôi", ["Lập minh ước nhân thú", "Đăng ngôi thú chủ", "Rời đi trong im lặng"])],
     ["Nhân Thú Đồng Minh", "Bách Thú Chi Chủ", "Người Ghi Cổ Khế"]),
    ("that_truyen", "Thất Truyền Kỷ", "Công pháp thất truyền", 7, ["Tàn Hiệt Cổ Kinh", "Đạo Âm Thạch", "Vô Tự Trúc Giản"],
     ["Thư Si", "Mặc Tử Du", "Câm Đạo Nhân", "Lục Vô Tự", "Ấn Lão"],
     [("Thư các cháy dở", ["Lao vào cứu thư", "Chiếm bộ kinh quý", "Chép lại tro tàn"]),
      ("Kẻ truyền miệng", ["Bái sư học khẩu quyết", "Ép giao khẩu quyết", "Đối chiếu dị bản"]),
      ("Bia đá vô tự", ["Khắc lại kinh văn", "Đập bia lấy tinh", "Tọa thiền trước bia"]),
      ("Hội đấu kinh", ["Công bố kinh tàn", "Bán kinh giá cao", "Sửa lỗi dị bản"]),
      ("Trang cuối cùng", ["Truyền cho hậu thế", "Độc tu trang cuối", "Để trống trang cuối"])],
     ["Khai Tông Truyền Pháp", "Độc Bộ Cổ Kinh", "Vô Tự Chân Kinh"]),
    ("vo_thien", "Vô Thiên Kỷ", "Thiên Đạo chưa hình thành", 11, ["Hỗn Độn Nguyên Khí", "Sơ Khai Đạo Văn", "Vô Luật Kết Tinh"],
     ["Nguyên Sơ", "Hỗn Đồng", "Vô Danh Thị", "Khai Nhật", "Tịch Diệt"],
     [("Trời đất chưa phân", ["Nâng trời mở đất", "Nuốt hỗn độn khí", "Đứng giữa hỗn độn"]),
      ("Sinh linh đầu tiên", ["Dạy sinh linh dẫn khí", "Thu làm nô bộc", "Đặt tên cho vạn vật"]),
      ("Quy luật hỗn loạn", ["Đặt ra quy luật", "Lợi dụng khe hở", "Đo đạc dao động"]),
      ("Hạt giống Thiên Đạo", ["Gieo hạt giống", "Dung hợp hạt giống", "Canh giữ hạt giống"]),
      ("Tiếng gọi đầu tiên", ["Trao ý chí cho trời", "Thay trời hành đạo", "Để trời tự chọn"])],
     ["Khai Thiên Lập Luật", "Tự Thân Vi Thiên", "Thiên Đạo Tự Sinh"]),
    ("tang_dao", "Táng Đạo Kỷ", "Kỷ nguyên đã biến mất", 16, ["Táng Đạo Tro Tàn", "Kỷ Nguyên Tàn Ảnh", "Vĩnh Tịch Sa"],
     ["Thủ Mộ Nhân", "Di Quang", "Mạt Đế", "Ảnh Vô Ngân", "Chung Yên"],
     [("Lăng mộ kỷ nguyên", ["Thắp đèn trường minh", "Mở quan tài đế", "Vẽ lại bích họa"]),
      ("Tàn ảnh chúng sinh", ["Siêu độ tàn ảnh", "Thu tàn ảnh luyện khí", "Hỏi chuyện xưa"]),
      ("Đồng hồ ngừng trôi", ["Lên dây thời gian", "Rút cát thời gian", "Đếm từng hạt cát"]),
      ("Đế vương cuối cùng", ["Hoàn nguyện cho đế", "Đoạt đế ấn", "Chép đế thư"]),
      ("Bụi tàn khép lại", ["Mang ký ức trở về", "Mang bảo vật trở về", "Khắc tên lên bia"])],
     ["Hoàn Nguyện Kỷ Nguyên", "Đạo Tặc Thời Gian", "Bia Ghi Vĩnh Tịch"]),
]
AXES = ["thuan", "nghich", "trung"]
STATS_FOR_AXIS = [["dao_tam", "the_chat", "than_hon", "linh_luc", "dao_tam"], ["the_chat", "khi_van", "linh_luc", "the_chat", "khi_van"],
                  ["ngo_tinh", "than_hon", "ngo_tinh", "than_hon", "ngo_tinh"]]

KARMA_KINDS = [("an_tinh", "Ân Tình", "danh_vong", "10"), ("truyen_thua", "Truyền Thừa", "linh_tinh", "80"),
               ("loi_hua", "Lời Hứa", "danh_vong", "15"), ("su_do", "Sư Đồ", "linh_tinh", "100"),
               ("giao_dich", "Giao Dịch", "linh_thach", "20000"), ("cuu_tro", "Cứu Trợ", "danh_vong", "15"),
               ("khai_sang", "Khai Sáng Đại Đạo", "dao_tinh", "2"), ("tong_mon", "Đóng Góp Tông Môn", "cong_hien", "80")]


def items_v11() -> list[dict]:
    out: list[dict] = []

    def add(iid, name, cat, grade, desc, value, use=None, **kw):
        it = {"id": iid, "name": name, "category": cat, "grade": grade, "desc": desc, "value": value,
              "stackable": kw.pop("stackable", True), "tradeable": kw.pop("tradeable", True), "emoji": f"item.{iid}"}
        if use:
            it["use"] = use
        it.update(kw)
        out.append(it)

    for pid, _n, _d, _s, tool in NEW_PROFS:
        for g, q in enumerate(["Sơ Cấp", "Trung Cấp", "Cao Cấp"]):
            add(f"tool_{pid}_{g}", f"{q} {tool}", "cong_cu", g * 3, "Công cụ nghề nghiệp. Tăng tỷ lệ thành công chế tạo.", 1000 * 8 ** g,
                stackable=False, tool_for=pid, tool_bonus=5 + 10 * g)
    add("khai_linh_tinh_hoa", "Khai Linh Tinh Hoa", "linh_vat", 3, "Dùng khi thức tỉnh linh vật (?linhvat).", 3000)
    add("nhan_qua_thach", "Nhân Quả Thạch", "linh_vat", 4, "Dùng để cắt nhân quả (?catnhanqua).", 5000)
    for k, (kid, kn, *_r) in enumerate(SPIRIT_KINDS):
        for t, q in enumerate(["Hạ Phẩm", "Trung Phẩm", "Thượng Phẩm"]):
            add(f"core_{kid}_{t}", f"{q} {kn} Linh Tủy", "linh_vat", t * 2, "Nuôi linh vật, hợp loại được thêm linh tính.", 300 * 5 ** t,
                spirit_kind=kid, spirit_exp=[15, 50, 160][t])
    relic_uses = [{"type": "dao_tam", "value": 5}, {"type": "stat", "stat": "khi_van", "value": 1}, {"type": "cam_ngo", "value": 30},
                  {"type": "dao_fragment", "count": 2}]
    for i, tl in enumerate(TIMELINES):
        for e, ending in enumerate(tl[7]):
            add(f"relic_{tl[0]}_{e}", f"Di Vật · {ending}", "di_vat", min(8, 2 + i), "Di vật mang về từ dòng thời gian.", 4000 * (i + 1), relic_uses[e],
                tradeable=False)
        add(f"relic_{tl[0]}_3", f"Tín Vật {tl[1]}", "di_vat", min(8, 3 + i), "Tín vật của người ở dòng thời gian khác.", 6000 * (i + 1), relic_uses[3],
            tradeable=False)
    mats = ["Linh Khế Chỉ", "Mệnh Sa", "Nhân Quả Ti", "Cổ Sử Mặc", "Thời Không Trần", "Thiên Luật Tiết", "Hương Hỏa Tinh", "Diễn Hóa Dịch"]
    for (pid, *_), n in zip(NEW_PROFS, mats):
        add(f"vm_{pid}", n, "linh_vat", 1, "Nguyên liệu nghề nghiệp.", 400)
    prod = [("Khai Linh Phù", "Vạn Linh Phù", "spirit_exp", 80, 300), ("Mệnh Văn Thạch", "Thiên Mệnh Văn Thạch", "stat", 1, 3),
            ("Đoạn Nhân Quả Đao", "Trảm Nghiệp Đao", "karma_purge", 2, 8), ("Sử Đạo Bút", "Xuân Thu Bút", "knowledge", 5, 20),
            ("Thời Không Toa", "Vạn Giới Thời Toa", "timeline_ticket", 1, 2), ("Thiên Luật Lệnh", "Đại Thiên Luật Lệnh", "heaven_contrib", 5, 20),
            ("Đạo Thống Phù Ấn", "Đạo Thống Kim Ấn", "doctrine_prestige", 10, 40), ("Diễn Hóa Đan", "Tạo Hóa Đan", "spirit_evolve", 5, 15)]
    for (pid, *_), (a, b, t, v1, v2) in zip(NEW_PROFS, prod):
        for lvl, (n, v) in enumerate(((a, v1), (b, v2))):
            use = {"type": t, "value": v}
            if t == "stat":
                use["stat"] = "khi_van"
            add(f"vp_{pid}_{lvl}", n, "dao_khi", 2 + lvl * 3, "Đạo khí của " + next(p[1] for p in NEW_PROFS if p[0] == pid) + ".", 3000 * (1 + 4 * lvl), use)
    assert len(out) == 100, len(out)
    return out


def recipes_v11(ores: list[str]) -> list[dict]:
    out = []

    def r(prof, output, inputs, level, exp, cost):
        out.append({"id": f"rc_{prof}_{output}", "profession": prof, "output": output, "qty": 1,
                    "inputs": [{"item": i, "qty": q} for i, q in inputs], "level_req": level, "exp": exp,
                    "cost": {"linh_thach": str(cost)}, "base_success": max(40, 90 - level)})

    kinds = [k[0] for k in SPIRIT_KINDS]
    for i, (pid, *_r) in enumerate(NEW_PROFS):
        r(pid, f"vp_{pid}_0", [(f"vm_{pid}", 3), (ores[i], 2)], 0, 40, 3000)
        r(pid, f"vp_{pid}_1", [(f"vp_{pid}_0", 3), (f"vm_{pid}", 5)], 15, 180, 30000)
    r("khai_linh_su", "khai_linh_tinh_hoa", [("vm_khai_linh_su", 4), ("core_linh_thach_0", 2)], 3, 60, 5000)
    r("nhan_qua_su", "nhan_qua_thach", [("vm_nhan_qua_su", 5), ("vm_menh_van_su", 2)], 3, 60, 8000)
    for k in kinds:  # Diễn Hóa Sư tinh luyện linh tủy
        r("dien_hoa_su", f"core_{k}_1", [(f"core_{k}_0", 4)], 5, 60, 2000)
        r("dien_hoa_su", f"core_{k}_2", [(f"core_{k}_1", 4)], 18, 160, 12000)
    return out


def tables_v11() -> dict:
    spirits = {
        "kinds": [{"id": a, "name": b, "stat": c, "per_stage": d, "bind": e, "unicode": u} for a, b, c, d, e, u in SPIRIT_KINDS],
        "stages": SPIRIT_STAGES, "personalities": PERSONALITIES, "goals": SPIRIT_GOALS, "max_active": 3, "max_owned": 12,
        "talk_exp": 15, "bond_max": 100, "match_mult": 1.5, "fail_exp_loss_pct": 10, "fail_bonus": 10, "will_stage": 4, "essence_item": "khai_linh_tinh_hoa",
    }
    heaven = {
        "epoch_days": 30, "adjust_hours": 6, "law_min": 90, "law_max": 110, "min_events": 10,
        "laws": {
            "tu_luyen": {"name": "Tu luyện", "share": 0.40, "events": ["CULTIVATION_COMPLETED", "CLOSED_DOOR_DONE"]},
            "roi_do": {"name": "Cơ duyên rơi đồ", "share": 0.35, "events": ["EXPLORE_DONE", "BATTLE_WON", "BOSS_DEFEATED"]},
            "dao_ngo": {"name": "Đạo vận", "share": 0.15, "events": ["DAO_FRAGMENTS_COMBINED", "DAO_AWAKENED", "NPC_DEBATED"]},
            "dot_pha": {"name": "Đột phá", "share": 0.10, "events": ["REALM_ADVANCED", "LIMIT_BROKEN"]},
        },
        "wills": {
            "tich_mich": {"name": "Tịch Mịch", "bonus": {}},
            "tu_luyen": {"name": "Cần Hành", "bonus": {"cultivation_pct": 2}},
            "roi_do": {"name": "Chinh Phạt", "bonus": {"drop_pct": 2}},
            "dao_ngo": {"name": "Vấn Đạo", "bonus": {"dao_luc": 2}},
            "dot_pha": {"name": "Nghịch Thiên", "bonus": {"breakthrough_pct": 1}},
        },
        "destinies": [
            {"id": "khai_nguyen", "name": "Khai nguyên", "law": "tu_luyen", "event": "CULTIVATION_COMPLETED", "count": 8},
            {"id": "tinh_tu", "name": "Tĩnh tu", "law": "tu_luyen", "event": "CLOSED_DOOR_DONE", "count": 1},
            {"id": "tuan_thien", "name": "Tuần thiên", "law": "roi_do", "event": "EXPLORE_DONE", "count": 6},
            {"id": "tru_yeu", "name": "Trừ yêu", "law": "roi_do", "event": "BATTLE_WON", "count": 5},
            {"id": "hop_dao_ly", "name": "Hợp đạo lý", "law": "dao_ngo", "event": "DAO_FRAGMENT_GAINED", "count": 4},
            {"id": "van_dao_nhan_the", "name": "Vấn đạo nhân thế", "law": "dao_ngo", "event": "NPC_INTERACTED", "count": 3},
            {"id": "nghich_canh", "name": "Nghịch cảnh", "law": "dot_pha", "event": "REALM_ADVANCED", "count": 1, "max_realm": 5},
        ],
        "destiny_rewards": {"stone_base": 3000, "items": [{"type": "item", "key": "khai_linh_tinh_hoa", "qty": 1}]},
        "contribution": {"first_dao": 20, "first_realm": 30, "destiny": 10, "custom_realm": 50, "doctrine": 20, "library": 3, "spirit_dao": 40},
        "ranking_rewards": [
            {"top": 1, "rewards": [{"type": "currency", "key": "dao_tinh", "amount": "10"}, {"type": "item", "key": "khai_linh_tinh_hoa", "qty": 10},
                                   {"type": "title", "key": "thien_menh_chi_nhan"}]},
            {"top": 3, "rewards": [{"type": "currency", "key": "dao_tinh", "amount": "6"}, {"type": "item", "key": "khai_linh_tinh_hoa", "qty": 6}]},
            {"top": 10, "rewards": [{"type": "currency", "key": "dao_tinh", "amount": "3"}, {"type": "item", "key": "khai_linh_tinh_hoa", "qty": 3}]},
        ],
        "omen_event": "di_tuong", "omen_gifs": 24,
    }
    creation = {
        "min_realm": 8, "min_dao_level": 3, "min_limit_breaks": 1, "min_cam_ngo": 100, "max_per_user": 3, "realm_per_slot": 9,
        "found_cost": {"linh_thach": "500000", "dao_tinh": "5"}, "research_item": "ngo_dao_thach", "research_cam_ngo": 10,
        "research_cooldown": 1800, "practice_cooldown": 3600, "budget_base": 6.0, "budget_per_realm": 0.3, "max_level": 9, "trial_mult": 1.1,
        "directions": [
            {"id": "sat_phat", "name": "Sát Phạt", "weights": {"atk": 0.7, "spd": 0.3}},
            {"id": "ho_the", "name": "Hộ Thể", "weights": {"def": 0.6, "hp": 0.4}},
            {"id": "truong_sinh", "name": "Trường Sinh", "weights": {"hp": 0.6, "cultivation_pct": 0.4}},
            {"id": "than_thong", "name": "Thần Thông", "weights": {"dao_luc": 0.8, "atk": 0.2}},
            {"id": "tieu_dao", "name": "Tiêu Dao", "weights": {"spd": 0.6, "drop_pct": 0.4}},
            {"id": "ngo_dao", "name": "Ngộ Đạo", "weights": {"cultivation_pct": 0.6, "dao_luc": 0.4}},
        ],
        "rules": [
            {"id": "can_bang", "name": "Cân bằng", "bonus": {"def": 1}},
            {"id": "cuong_bao", "name": "Cuồng bạo", "bonus": {"atk": 4, "def": -3}},
            {"id": "bat_dong", "name": "Bất động", "bonus": {"def": 4, "spd": -3}},
            {"id": "than_toc", "name": "Thần tốc", "bonus": {"spd": 4, "hp": -3}},
            {"id": "huyet_te", "name": "Huyết tế", "bonus": {"dao_luc": 4, "hp": -3}},
            {"id": "tinh_tich", "name": "Tĩnh tịch", "bonus": {"cultivation_pct": 3, "atk": -2}},
        ],
        "conditions": [
            {"id": "khong", "name": "Không điều kiện", "req": None, "bonus": 0.0},
            {"id": "the_chat", "name": "Thể chất ≥ 100", "req": {"type": "stat_the_chat", "value": 100}, "bonus": 0.05},
            {"id": "than_hon", "name": "Thần hồn ≥ 100", "req": {"type": "stat_than_hon", "value": 100}, "bonus": 0.05},
            {"id": "da_dao", "name": "Lĩnh ngộ ≥ 5 đại đạo", "req": {"type": "daos_count", "value": 5}, "bonus": 0.1},
            {"id": "noi_canh", "name": "Nội cảnh ≥ giai đoạn 3", "req": {"type": "inner_world_stage", "value": 3}, "bonus": 0.1},
            {"id": "nghe", "name": "Cấp nghề ≥ 20", "req": {"type": "profession_level", "value": 20}, "bonus": 0.15},
            {"id": "vo_nghiep", "name": "|Nhân quả| ≤ 5", "req": {"type": "karma_abs_max", "value": 5}, "bonus": 0.1},
            {"id": "tri_ky", "name": "Hảo cảm NPC ≥ 50", "req": {"type": "npc_favor", "value": 50}, "bonus": 0.1},
        ],
        "symbols": [{"id": f"s{i:02d}", "name": n, "emoji": f"heaven.symbol_{i:02d}"} for i, n in enumerate(
            ["Nhật", "Nguyệt", "Tinh", "Long", "Phượng", "Liên", "Kiếm", "Sơn", "Hải", "Lôi"])],
    }
    timelines = []
    for i, (tid, name, theme, realm, res, npcs, nodes, endings) in enumerate(TIMELINES):
        timelines.append({"id": tid, "name": name, "theme": theme, "realm_req": realm, "resources": res, "emoji": f"timeline.{tid}_gate",
                          "nodes": [{"title": n, "npc": npcs[k], "choices": [
                              {"label": lb, "axis": AXES[a], "stat": STATS_FOR_AXIS[a][k], "res": (k + a) % 3} for a, lb in enumerate(chs)]}
                              for k, (n, chs) in enumerate(nodes)],
                          "endings": {AXES[e]: {"name": en, "relic": f"relic_{tid}_{e}"} for e, en in enumerate(endings)},
                          "token": f"relic_{tid}_3", "quest": {"res": i % 3, "qty": 3}})
    karma = {
        "kinds": [{"id": a, "name": b, "reward": {"type": "currency", "key": c, "amount": d}} for a, b, c, d in KARMA_KINDS],
        "levels": [{"min": 0, "name": "Nhạt"}, {"min": 20, "name": "Sâu"}, {"min": 50, "name": "Khắc cốt"}],
        "resolve_min": 20, "max_weight": 100, "cut_item": "nhan_qua_thach", "promise_hours": 72, "promise_max": 3, "promise_keep": 20, "promise_break": -15,
        "luck_div": 40, "luck_cap": 5, "past_life_mult": 1.5,
        "events": {"NPC_GIFTED": {"kind": "an_tinh", "weight": 3, "other": "npc"}, "SECT_DONATED": {"kind": "tong_mon", "weight": 2, "other": "sect"},
                   "TRADE_DONE": {"kind": "giao_dich", "weight": 1, "other": "player", "field": "partner"},
                   "TECHNIQUE_TAUGHT": {"kind": "su_do", "weight": 8, "other": "player", "field": "student"},
                   "DOCTRINE_JOINED": {"kind": "su_do", "weight": 10, "other": "doctrine", "field": "doctrine"},
                   "LIBRARY_STUDIED": {"kind": "truyen_thua", "weight": 2, "other": "player", "field": "author"}},
    }
    doctrine = {"min_realm": 5, "min_dao_level": 2, "cost": {"linh_thach": "200000", "danh_vong": "10"}, "level_base": 100, "max_level": 10,
                "cultivation_per_level": 0.5, "dao_per_level": 0.5, "capacity_base": 10, "capacity_per_level": 4, "max_techniques": 12,
                "npc_debates_per_day": 3, "win_prestige": 12, "lose_prestige": 4, "learn_cost": 10, "submit_contribution": 15, "submit_prestige": 15}
    library = {"categories": {"cong_phap": "Công pháp", "lich_su": "Lịch sử", "linh_duoc": "Linh dược", "quy_luat": "Quy luật", "bi_mat": "Bí mật thế giới",
                              "hoc_thuyet": "Học thuyết"},
               "publish_points": 10, "publish_per_day": 3, "vote_points": 2, "study_per_day": 3, "study_cam_ngo": 3, "study_author_points": 1,
               "body_min": 10, "body_max": 1200, "inherit_cost": 30,
               "exchange": [{"id": "ngo_dao_thach", "cost": 20, "qty": 1}, {"id": "khai_linh_tinh_hoa", "cost": 25, "qty": 1},
                            {"id": "nhan_qua_thach", "cost": 40, "qty": 1}, {"id": "vp_thoi_khong_su_0", "cost": 60, "qty": 1}]}
    return {"spirits": spirits, "heaven": heaven, "creation": creation, "timelines": timelines, "karma": karma, "doctrine": doctrine, "library": library}


def titles_v11() -> dict:
    return {"van_vat_khai_dao": {"name": "Vạn Vật Khai Đạo", "bonus": {"cultivation_pct": 3}},
            "thien_menh_chi_nhan": {"name": "Thiên Mệnh Chi Nhân", "bonus": {"breakthrough_pct": 2}},
            "khai_canh_to_su": {"name": "Khai Cảnh Tổ Sư", "bonus": {"dao_luc": 6}},
            "dao_thong_to_su": {"name": "Đạo Thống Tổ Sư", "bonus": {"cultivation_pct": 4}},
            "van_linh_chi_huu": {"name": "Vạn Linh Chi Hữu", "bonus": {"drop_pct": 4}},
            "du_khach_thoi_khong": {"name": "Du Khách Thời Không", "bonus": {"spd": 5}},
            "tang_kinh_chu": {"name": "Tàng Kinh Chủ", "bonus": {"cultivation_pct": 3}},
            "lieu_ket_nhan_qua": {"name": "Liễu Kết Nhân Quả", "bonus": {"npc_favor_pct": 10}}}


def quests_v11() -> list[dict]:
    q = []

    def add(qid, name, event, count, rewards, period=None, cat="van_dao", **flt):
        q.append({"id": qid, "category": cat, "name": name, "objectives": [{"event": event, "count": count, "filter": flt}],
                  "rewards": rewards, "period": period})
    C = lambda k, n: {"type": "currency", "key": k, "amount": str(n)}
    I = lambda k, n: {"type": "item", "key": k, "qty": n}
    add("vd_nhan_linh_vat", "Nhận một linh vật", "SPIRIT_ADOPTED", 1, [I("khai_linh_tinh_hoa", 2)])
    add("vd_khai_linh", "Thức tỉnh linh tính đầu tiên", "SPIRIT_EVOLVED", 1, [C("linh_thach", 8000), I("core_linh_thach_1", 2)])
    add("vd_thien_menh", "Hoàn thành thiên mệnh", "DESTINY_COMPLETED", 1, [I("vp_menh_van_su_0", 1)])
    add("vd_thoi_khong", "Đi hết một dòng thời gian", "TIMELINE_FINISHED", 1, [I("vp_thoi_khong_su_0", 1)])
    add("vd_nhan_qua", "Kết một nhân quả", "KARMA_RESOLVED", 1, [I("nhan_qua_thach", 2)])
    add("vd_dao_tang", "Ghi chép vào Đạo Tàng", "LIBRARY_PUBLISHED", 1, [C("linh_tinh", 50)])
    add("vd_dao_thong", "Vào một đạo thống", "DOCTRINE_JOINED", 1, [C("danh_vong", 10)])
    add("vd_luan_dao", "Luận đạo cho đạo thống 3 lần", "DOCTRINE_DEBATED", 3, [I("vp_dao_thong_su_0", 1)])
    add("vd_sang_dao", "Khai sáng một cảnh giới", "CUSTOM_REALM_RECOGNIZED", 1, [C("dao_tinh", 10)])
    add("ngay_linh_vat", "Trò chuyện với linh vật", "SPIRIT_TALKED", 1, [C("linh_thach", 1000)], "day", "hang_ngay")
    add("tuan_thien_menh", "Hoàn thành 3 thiên mệnh", "DESTINY_COMPLETED", 3, [I("khai_linh_tinh_hoa", 3)], "week", "hang_tuan")
    return q


def achievements_v11() -> list[dict]:
    a = []

    def add(aid, name, event, count, rewards, hidden=False, **flt):
        a.append({"id": aid, "name": name, "event": event, "count": count, "filter": flt, "rewards": rewards, "hidden": hidden})
    C = lambda k, n: {"type": "currency", "key": k, "amount": str(n)}
    T = lambda k: {"type": "title", "key": k}
    add("linh_vat_5", "Vạn linh quy tụ", "SPIRIT_ADOPTED", 5, [T("van_linh_chi_huu")])
    add("linh_vat_thanh_dao", "Vạn vật thành đạo", "SPIRIT_EVOLVED", 1, [C("dao_tinh", 20)], True, stage=6)
    add("sang_canh_gioi", "Khai cảnh", "CUSTOM_REALM_RECOGNIZED", 1, [T("khai_canh_to_su")])
    add("lap_dao_thong", "Khai tông lập đạo", "DOCTRINE_FOUNDED", 1, [T("dao_thong_to_su")])
    add("thoi_khong_10", "Du khách thời không", "TIMELINE_FINISHED", 10, [T("du_khach_thoi_khong")])
    add("dao_tang_10", "Tàng kinh chi chủ", "LIBRARY_PUBLISHED", 10, [T("tang_kinh_chu")])
    add("nhan_qua_10", "Liễu kết nhân quả", "KARMA_RESOLVED", 10, [T("lieu_ket_nhan_qua")])
    add("thien_menh_30", "Thuận thiên mà hành", "DESTINY_COMPLETED", 30, [C("dao_tinh", 10)])
    return a


GIFTCODE = {"code": "VANVATKHAIDAO", "name": "Vạn Vật Khai Đạo", "kind": "cap_nhat", "description": "Mừng cập nhật V1.1.0.",
            "rewards": [{"type": "currency", "key": "linh_thach", "amount": "500000"}, {"type": "currency", "key": "linh_tinh", "amount": "5000"},
                        {"type": "item", "key": "ngo_dao_thach", "qty": 50}, {"type": "item", "key": "khai_linh_tinh_hoa", "qty": 20},
                        {"type": "item", "key": "nhan_qua_thach", "qty": 10}, {"type": "title", "key": "van_vat_khai_dao"}],
            "per_user_limit": 1, "total_limit": 0, "min_realm": 0, "version": "1.1.0", "permanent": True}
COMP_TEMPLATE = {"id": "cap_nhat_v110", "name": "Gói Đền Bù Cập Nhật V1.1.0", "kind": "cap_nhat",
                 "rewards": [{"type": "currency", "key": "linh_thach", "amount": "300000"}, {"type": "currency", "key": "linh_tinh", "amount": "3000"},
                             {"type": "item", "key": "ngo_dao_thach", "qty": 20}, {"type": "item", "key": "khai_linh_tinh_hoa", "qty": 10},
                             {"type": "item", "key": "nhan_qua_thach", "qty": 5}, {"type": "buff", "key": "cultivation_speed", "pct": 25, "hours": 72}]}
OMEN_EVENT = {"id": "di_tuong", "name": "Thiên Địa Dị Tượng", "effect": {"spirit_qi_mult": 1.1}, "hours": 2, "weight": 0}
