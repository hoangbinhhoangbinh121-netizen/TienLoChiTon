# IMPLEMENTATION STATUS — Thái Sơ Đạo Giới v1.1.0

Cập nhật: 2026-12-26.

## V1.1.0 Vạn Vật Khai Đạo — kết quả kiểm thử (chạy thật)

`python -m pytest -q` → **231 test, 231 pass** trên Python 3.13 và trên Python 3.11 (bản của hosting).
`tests/test_v11.py` (30 test): từng hệ thống mới, giới hạn ngày, chống nhận hai lần, không thao tác được đồ người khác, luân hồi thật,
nâng cấp database 1.0 → 1.1 giữ nguyên tiền và lịch sử nhận thưởng, bấm mọi nút 10 màn hình mới với dữ liệu đầy đủ.

| Mục đặc tả V1.1.0 | Trạng thái |
|---|---|
| 1 Vạn Vật Hữu Linh · 2 Thiên Đạo · 3 Sáng tạo cảnh giới | Hoàn thành |
| 4 Đạo thống · 5 Dòng thời gian · 6 Nhân quả · 7 Đạo Tàng | Hoàn thành |
| 8 Tám nghề mới · 9 324 icon · 10 Giftcode và mẫu đền bù | Hoàn thành |
| 11 Lộ trình V1.2.0 → V2.0.0 | Chưa làm (đặc tả chỉ nêu lộ trình) |

Giới hạn V1.1.0:
- Chưa chạy trên Discord thật; giao diện kiểm bằng Interaction giả lập.
- Cân bằng (thiên luật, sức mạnh cảnh giới tự sáng, thưởng) là ước lượng, chưa có số liệu người chơi thật.
- Lời thoại linh vật là câu có sẵn theo tính cách; quy luật đặc trưng của cảnh giới tự sáng là chỉ số cộng/trừ, không phải kỹ năng riêng.
- Mỗi dòng thời gian là một cốt truyện cố định 5 biến cố, NPC chỉ xuất hiện trong biến cố.
- Đạo thống dùng lại công pháp có sẵn; muốn có công pháp riêng thì tạo bằng chức năng tự sáng tạo công pháp rồi truyền vào kho.
- Biểu tượng cảnh giới chọn trong 10 mẫu có sẵn.

---

# Trạng thái lúc phát hành V1.0.0 (2026-12-21, giữ để đối chiếu)

Cập nhật: 2026-12-21. Môi trường kiểm thử: Python 3.13, discord.py 2.7.1, aiosqlite 0.22.1, Pillow 13.0, pytest 9.2.

## Kết quả kiểm thử (chạy thật)

`python -m pytest -q` → **123 test chạy, 123 pass, 0 fail, 0 skip** (≈20 giây).

| File | Số test | Phạm vi |
|---|---|---|
| tests/test_required_scenarios.py | 24 | 15 tình huống bắt buộc của mục XXXIII (xem dưới) |
| tests/test_services.py | 46 | registry, nhân vật, tu luyện, đột phá, giftcode, đền bù, thư, phúc lợi, luân hồi, chợ, vật phẩm, chiến đấu, boss, nghề, linh thú, nội cảnh, đại đạo, NPC, tông môn, admin parse, backup, migration |
| tests/test_ui_smoke.py | 41 | dựng **mọi** màn hình (38) và bấm **724** button/select/modal (2 cấp) với Interaction giả; lỗi hệ thống ⇒ FAIL |
| tests/test_bot_commands.py | 7 | nạp cog, prefix `?`/`.`, gọi callback thật của mọi lệnh người chơi, cây slash `/admin`, `?code` không tham số hiện nút |
| tests/test_assets.py | 5 | 648 emoji (kích thước, trong suốt, GIF ≤256KB, tên hợp lệ), banner 16:9, alias, mọi key emoji dùng trong code tồn tại |

Tình huống bắt buộc → test:

| Tình huống | Test |
|---|---|
| Hai interaction nhập cùng giftcode đồng thời | `test_concurrent_giftcode_same_player`, `test_concurrent_giftcode_total_limit` |
| Nhận cùng gói đền bù bằng nhiều command | `test_compensation_multi_command` |
| Nhận tất cả đền bù cũ | `test_claim_all_legacy` |
| Nhận đền bù đã hết hạn | `test_expired_compensation` |
| Migration lịch sử nhận thưởng | `test_legacy_import_history_and_mapping`, `test_migrations_idempotent_no_reset` |
| Restart trong lúc cấp thưởng | `test_restart_mid_dispatch`, `test_handler_idempotent_on_replay` |
| Rollback giao dịch | `test_rollback_no_partial_rewards`, `test_no_negative_balance` |
| Vật phẩm cũ không còn tồn tại | `test_legacy_import_history_and_mapping` (ánh xạ do admin xác nhận) |
| Emoji bị xóa khỏi Discord | `test_emoji_sync_and_deleted_emoji`, `test_emoji_sync_respects_limit` |
| Người chơi không đủ quyền | `test_owned_view_rejects_other_user`, `test_admin_permission_required`, `test_admin_cog_check`, `test_duel_invite_only_target_accepts` |
| Cảnh giới đồng bộ nhiệm vụ | `test_realm_advance_syncs_quests`, `test_realm_up_unlocks_layer_and_mail` |
| Tu luyện ngoại tuyến | `test_offline_closed_door` |
| NPC hoạt động sau restart | `test_npc_after_restart` |
| Database bị khóa tạm thời | `test_database_locked_retry` |
| Tài nguyên vượt giới hạn số nguyên | `test_big_numbers` |

Lỗi tìm ra và đã sửa nhờ kiểm thử ở giai đoạn 7: khóa chỉ số `df`→`def` trong hồ sơ trang 2; giao diện tông môn của tông chủ có 6 nút trên một hàng (Discord giới hạn 5) → chuyển "Ngoại giao" xuống hàng 4; thiếu "hành trang nhập đạo"; Pháp Bảo Khởi Nguyên (quà ra mắt) yêu cầu cảnh giới quá cao để trang bị → hạ xuống Linh phẩm; thiếu alias `realm.khai_menh`.

## Tiến độ theo giai đoạn

| Giai đoạn | Trạng thái |
|---|---|
| 1. Kiến trúc, database, registry, transaction, event bus | Hoàn thành |
| 2. Nhân vật, cảnh giới, tu luyện, đại đạo, nội cảnh | Hoàn thành |
| 3. Công pháp, vật phẩm, nghề nghiệp, linh thú, chiến đấu | Hoàn thành |
| 4. NPC, thế giới, tông môn, nhiệm vụ, kinh tế | Hoàn thành |
| 5. Giftcode, thư tín, phúc lợi, đền bù, đền bù cũ | Hoàn thành |
| 6. Emoji pixel, banner, UI Discord | Hoàn thành (xem giới hạn đồ họa) |
| 7. Kiểm thử tích hợp, đóng gói | Hoàn thành ở mức offline (xem giới hạn) |

## Tính năng hoàn thành (theo mục đặc tả)

III cảnh giới · IV nhập đạo · V hồ sơ 4 trang · VI tu luyện/bế quan/ngộ đạo/đột phá/phá hạn · VII linh căn/thể chất · VIII đạo chủng ·
IX 108 đại đạo · X nội cảnh · XI công pháp/thần thông · XII chiến đấu · XIII 12 nghề · XIV vật phẩm/pháp bảo · XV linh thú · XVI thế giới ·
XVII NPC · XVIII tông môn · XIX luân hồi · XX kinh tế · XXI nhiệm vụ · XXII giftcode · XXIII đền bù · XXIV đền bù cũ · XXV quản trị ·
XXVI phúc lợi & thư · XXVII asset · XXVIII Emoji Manager · XXIX UI (menu 19 mục, nút chỉ chủ giao diện, timeout, làm mới, quay lại) ·
XXX database (đủ toàn bộ bảng yêu cầu + bảng phụ, tổng 65 bảng) · XXXI Event Bus · XXXII chống khai thác · XXXIII kiểm thử · XXXIV bàn giao.

Danh sách lệnh đầy đủ: [docs/COMMANDS.md](docs/COMMANDS.md) (80 lệnh tiền tố, 52 slash gốc). Schema: [docs/SCHEMA.md](docs/SCHEMA.md).

## Giới hạn & phần còn thiếu (báo cáo trung thực)

1. **Chưa chạy với Discord thật.** Môi trường phát triển không có token/kết nối Discord. Toàn bộ UI được kiểm thử bằng Interaction/Context
   giả lập; đồng bộ slash command, giới hạn kích thước modal/embed thực tế và việc upload Application Emoji cần chạy thử trên máy chủ test
   (`DEV_GUILD_ID`) trước khi phát hành.
2. **Đồ họa là pixel art phong cách Donghua sinh bằng thuật toán** (`tools/pixel_engine.py` + `tools/emoji_art.py`): lưới 64×64
   phóng 2×, đổ bóng 7 tông lệch sắc, viền chọn lọc, hào quang linh khí, tinh quang, tường vân, đài sen, đan hỏa, kiếm khí.
   Đây không phải tranh vẽ tay của họa sĩ. File đúng quy cách (128×128, nền trong suốt, GIF ≤256KB, banner 16:9), không watermark,
   không sao chép nhân vật có bản quyền. Muốn thay bằng tranh vẽ tay: ghi đè file cùng tên trong `assets/` rồi `python -m tools.sync_emoji`.
   Banner 16:9 chưa được vẽ lại theo bộ engine mới.
3. **Cân bằng kinh tế/chỉ số chưa qua thử nghiệm người chơi thật.** Các giá trị trong `data/` (giftcode, đền bù, tốc độ tu luyện, giá)
   theo đề xuất của đặc tả và công thức trong `tools/gen_data.py`; cần điều chỉnh sau khi có số liệu vận hành.
4. **Nội dung dữ liệu được sinh có quy tắc** (`tools/gen_data.py`): tên/mô tả của vật phẩm, NPC, khu vực… được ghép từ bộ từ vựng,
   nên nhiều mục có mô tả ngắn và theo khuôn mẫu.
5. **Nhập đền bù từ bot cũ**: chưa có dữ liệu bot cũ thật; định dạng import được định nghĩa ở `tools/import_legacy.py`
   (ví dụ: `docs/legacy_example.json`). Cần chuyển đổi dữ liệu cũ sang định dạng này.
6. **Phó bản tổ đội & PvP** chỉ kiểm thử ở mức service và nút mời; chưa thử nhiều người bấm thật cùng lúc trên Discord.
7. **Nhiệm vụ tân thủ sau luân hồi**: tiến độ chạy lại nhưng phần thưởng đã nhận ở kiếp trước không nhận lại được (đúng quy định chống khai thác);
   bảng nhiệm vụ vẫn hiện nhiệm vụ "hoàn thành" và báo "đã nhận" khi bấm.

## Tiếp tục phát triển

- Sinh lại dữ liệu: `python tools/gen_data.py` (deterministic) → `python tools/gen_assets.py` → `python tools/gen_docs.py`.
- Thêm migration mới: `migrations/002_*.sql` (chỉ ALTER/CREATE, không DROP dữ liệu người chơi).
- Thêm màn hình: viết hàm `async def x_screen(game, user, guild_id)` với `@screen("x")` trong `bot/ui/*`, test UI smoke tự bao phủ.
