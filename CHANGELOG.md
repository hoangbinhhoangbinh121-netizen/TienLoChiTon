# CHANGELOG

## [1.1.0] — 2026-12-26 · Vạn Vật Khai Đạo

- **Vạn Vật Hữu Linh** (`?linhvat`): 10 loại linh vật, 7 giai đoạn, 6 tính cách, ký ức, tâm nguyện; tối đa 3 đồng hành cộng chỉ số.
- **Thiên Đạo sống** (`?thiendao`): tự chỉnh 4 thiên luật trong ±10% (đột phá ±5 điểm) theo hoạt động toàn thế giới, thiên mệnh hằng ngày,
  công đức, kỷ nguyên 30 ngày, người khai sáng đầu tiên, dị tượng; `?bienniensu`.
- **Tự sáng tạo cảnh giới** (`?sangdao`, `?sangtaocanhgioi`): nghiên cứu, khảo nghiệm, truyền thừa; sức mạnh theo ngân sách (tổng ≤ 26%).
- **Đạo thống** (`?daothong`, `?luandao`): học thuyết, kho công pháp, người kế thừa, luận đạo NPC / người chơi (phải đồng ý); còn nguyên sau luân hồi.
- **Dòng thời gian** (`?thoikhong`): 5 thế giới, 15 kết cục; tài nguyên bản địa không mang ra ngoài được.
- **Nhân quả** (`?nhanqua`, `?catnhanqua`): 8 loại ấn, lời hứa với NPC, kết/cắt nhân quả, túc duyên qua kiếp.
- **Đạo Tàng** (`?daotang`): ghi chép, tán thưởng, tham ngộ, đổi điểm, nhận lại công pháp kiếp trước; quản trị ẩn bằng `/admin andaotang`.
- 8 nghề mới (tổng 20), 38 công thức, 100 vật phẩm, 324 icon (300 PNG + 24 GIF, tổng 1013), 11 nhiệm vụ, 8 thành tựu, 8 danh hiệu.
- Giftcode `VANVATKHAIDAO`; mẫu đền bù `cap_nhat_v110` (quản trị viên tạo và phát hành).
- Tu luyện, rơi đồ, mảnh đạo, đột phá dùng chung chỉ số từ các hệ mới; menu, nhiệm vụ, bảng tỉ lệ, túi đồ đồng bộ theo.
- Hệ số nhỏ của mảnh đạo/tài nguyên làm tròn gần nhất thay vì cắt xuống, để thiên luật ±10% không làm mất hẳn một đơn vị.
- Migration `002`: chỉ thêm bảng; dữ liệu và lịch sử nhận thưởng V1.0 giữ nguyên.

## [1.0.1] — 2026-12-21

### Giao diện
- Icon nút pixel dạng huy hiệu tròn (`tools/button_art.py`): vẽ lại 40 icon giao diện `ui.*` và thêm 39 icon nút `btn.*`
  (687 emoji). Mọi nút Discord dùng emoji Unicode được tự đổi sang icon pixel tương ứng khi đã đồng bộ (`EmojiManager.button`).
- Đồng bộ emoji tự thay ảnh trên Discord khi icon được vẽ lại (so mã băm file); bot tự đồng bộ khi khởi động nếu có emoji thiếu/đổi.

### Dùng file sao lưu
- `?dungbackup` (`?napdb`, `/dungbackup`): đính kèm file nhận từ `?backupdb` (hoặc link Drive) để nạp lại database, có bước xác nhận.

### Nguồn rơi cho mọi vật phẩm
- Bảng rơi thêm (`loot_tables` trong `data/odds.json`): Đạo Tinh Thạch đột phá, bí kíp công pháp/thần thông, đan dược,
  nguyên liệu chế tạo, công cụ nghề, túi linh thạch/hạp, vật phẩm nhiệm vụ — rơi từ chiến đấu, khám phá, phó bản, boss, bí cảnh;
  phẩm vật phẩm theo cấp quái.
- **Sửa lỗi kẹt cảnh giới**: 12 loại Đạo Tinh Thạch (Tụ Linh Hải, Chú Đạo Thai, Vô Cấu, Thiên Tâm…) trước đây không rơi ở đâu.
- Tham gia sự kiện thế giới nhận thêm 1–2 vật phẩm sự kiện.
- Không còn vật phẩm nào thiếu nguồn (có test kiểm tra).

### Bảng tỉ lệ
- `?tilerot` (`?tlr`, `/tilerot`): tỉ lệ rơi mọi vật phẩm — tổng quan, khám phá theo khu vực, chiến đấu & phó bản,
  boss, bí cảnh, tất cả vật phẩm rơi (tỉ lệ tốt nhất, độ hiếm, nơi rơi), vật phẩm không rơi; nút **Tra vật phẩm** xem mọi nơi rơi.
- `?tuchat` (`?tc`, `/tuchat`): bảng tư chất linh căn Hạ / Trung / Thượng / Thiên phẩm (tỉ lệ, độ hiếm, tốc độ tu luyện, tiến hóa),
  thể chất, tinh thuần, biến dị; xem theo từng xuất thân. `?linhcan` hiện phẩm tư chất của bản thân.
- Mọi tỉ lệ ngẫu nhiên chuyển vào `data/odds.json`: gameplay và bảng dùng chung một nguồn (test so với kết quả quay thật).
- `docs/TI_LE.md` (sinh bằng `python tools/gen_odds_doc.py`).

### Hosting
- Sửa lỗi cú pháp f-string chỉ chạy trên Python 3.12 (`bot/ui/gear.py`); toàn bộ test chạy được trên Python 3.11, thêm test kiểm tra.
- `index.js` + `package.json`: chạy bot Python trên server panel loại Node.js (tìm Python ≥ 3.11, tự cài thư viện vào `.pydeps`,
  cài lại khi `requirements.txt` đổi; không có Python thì in hướng dẫn đổi sang server Python).
- Tự tạo `.env` khi chạy lần đầu (`bot/core/envsetup.py`): chép từ `.env.example`, quyền 600, tự sinh `LEGACY_IMPORT_SECRET`;
  trong terminal hỏi `DISCORD_TOKEN` (nhập ẩn, kiểm tra dạng token) và `ADMIN_IDS`; trên hosting báo cần điền rồi dừng.
  Biến môi trường của hosting luôn được ưu tiên. `THAISO_ENV_DIR` để đặt thư mục chứa `.env`.
- `main.py` ở thư mục gốc (`python main.py`) cho panel hosting; `Dockerfile` (dữ liệu ở volume `/data`), `Procfile`, `runtime.txt`.
- Biến `PORT`: mở `/health` cho hosting dạng web service. Hướng dẫn: `docs/HOSTING.md`.

### Sao lưu & cài file
- `?backupdb` / `/backupdb`: sao lưu ngay, gửi file `.zip` riêng cho admin (slash: chỉ mình thấy; prefix: tin nhắn riêng).
- `?saoluu`: quản lý sao lưu (tạo, tải về, khôi phục). `?khoiphuc`: khôi phục khi bot đang chạy, tự sao lưu bản hiện tại trước.
- `?caifile <db|assets|data|update> <link>`: tải từ Google Drive (tự đổi link chia sẻ, vượt trang xác nhận), Dropbox, GitHub,
  link trực tiếp hoặc file đính kèm; xem trước, kiểm tra từng file, nén file cũ vào `backups/` rồi mới ghi đè. Chống zip-slip.
- `?khoidonglai`: khởi động lại bot để áp dụng code / dữ liệu mới. Icon nút mới: sao lưu, tải về (689 emoji).

### Đền bù & hết hạn
- `?hethan` / `?hh` / `/hethan`: gói đền bù và thư có quà sắp hết hạn (7 ngày), đã hết hạn, hiệu ứng tăng ích còn lại.
  Nút **Hết hạn** trong `?denbu`/`?denbucu`, mục **Hết hạn** trong menu chính.
- Admin: `/admin compensation expire goi gio`, `/admin code expire ma gio` (0 = hết hạn ngay; không xóa dữ liệu, giữ lịch sử).
- `docs/DENBU.md`: hướng dẫn tạo, phát hành, lưu trữ vào kho đền bù cũ, nhập từ bot cũ.
- Thẻ ảnh 960×400 phong cách tiên hiệp pixel (`bot/ui/cards.py`) gắn vào màn Tu luyện, Hồ sơ, Đột phá:
  biểu tượng cảnh giới, đạo hiệu, thanh tu vi ngọc, chuỗi 6 bước linh tức, hệ số hiệu suất, thanh mệt mỏi,
  thuộc tính & chỉ số chiến đấu, điều kiện đột phá kèm dấu đạt/thiếu, ấn triện kết quả. Vẽ ở luồng phụ, không chặn bot.
  Tắt bằng cài đặt "banner" của người chơi. Font DejaVu đi kèm `assets/fonts/` (chạy giống nhau trên Termux/VPS).
- Tự đồng bộ 648 emoji pixel lên Discord (Application Emoji) khi bot khởi động lần đầu (`AUTO_SYNC_EMOJI=1`),
  nút và embed chuyển từ emoji Unicode sang emoji pixel.
- Token: tự bỏ dấu ngoặc/khoảng trắng/tiền tố `Bot `; báo lỗi tiếng Việt khi token sai hoặc thiếu Message Content Intent.

### Đồ họa
- Vẽ lại toàn bộ 648 emoji theo phong cách Donghua pixel bằng engine mới `tools/pixel_engine.py`:
  lưới 64×64 (phóng 2×) thay cho 32×32, đổ bóng 7 tông có lệch sắc, chất liệu cầu/ngọc/kim loại/phát sáng,
  viền chọn lọc theo màu, hào quang linh khí, vệt khí xoắn, tinh quang 4 cánh, tường vân.
- Thiết kế lại: cảnh giới (pháp châu trên đài sen, vòng phù văn, linh hỏa, nhật thực hư vô), đại đạo (thái cực, bát quái, tinh trận),
  đan dược (đan hỏa), pháp bảo (kiếm khí, chuông, hồ lô, ngọc tỷ), linh thú (thanh long cuộn mình), bí kíp (cuộn trục ngọc, cổ thư đóng gáy),
  phù lục nhiều mẫu chu sa.
- GIF động dùng bảng màu chung và chỉ số trong suốt chuẩn.

## [1.0.0] — Kỷ Nguyên Khai Đạo — 2026-12-21

Phát hành đầu tiên (bot mới hoàn toàn).

### Nền tảng
- SQLite WAL + aiosqlite, Transaction Manager (một kết nối ghi, `BEGIN IMMEDIATE`, retry khi khóa, rollback toàn phần).
- Event Bus bền vững (transactional outbox + `event_handled` idempotent), 18 event chuẩn của đặc tả và các event mở rộng.
- Migration runner (`schema_migrations`), Data Registry JSON có `validate()`, số lớn lưu TEXT, structured JSON logging.
- Tiền tố `?` và `.` (VD `.tuluyen`), slash, button, select, modal; chống spam lệnh (1,5 giây) và chống spam button (khóa theo người).

### Gameplay
- 36 đại cảnh giới / 6 kỷ nguyên, 6 tiểu cảnh giới, điều kiện đột phá riêng từng cảnh giới, thử thách Hộ Cảnh Linh & Thiên Kiếp, phá hạn tùy chọn.
- Nhập đạo (8 xuất thân, khu vực khởi đầu, thiên hướng, linh căn, đạo chủng, hành trang nhập đạo một lần/tài khoản).
- Tu luyện linh tức tuần hoàn 6 bước có mệt mỏi; bế quan 7 chế độ tính theo timestamp; ngộ đạo & mảnh đạo lý.
- Linh căn/thể chất/biến dị tiến hóa, đạo chủng 8 giai đoạn + dung hợp, 108 đại đạo, nội cảnh 8 giai đoạn.
- Công pháp/thần thông/truyền thừa, sáng tạo công pháp theo quy tắc cân bằng, truyền thụ đệ tử.
- Chiến đấu theo lượt (trạng thái, hồi chiêu, tương khắc, đạo vực, linh thú hỗ trợ, boss nhiều giai đoạn, phó bản tổ đội, PvP tự nguyện, battle log).
- 12 nghề nghiệp, 793 vật phẩm/12 phẩm cấp với instance ID, pháp bảo có linh trí, 80 linh thú, 72 khu vực/6 tầng, 100 NPC sống.
- Tông môn (phân quyền, bảo khố có nhật ký, tàng kinh các, ngoại giao, đại hội luận đạo), luân hồi có xem trước & giữ lịch sử.
- Kinh tế 7 tiền tệ ảo: cửa hàng NPC có giới hạn nguồn cung, chợ người chơi có phí, giao dịch trực tiếp, chỉ số giá điều tiết lạm phát.
- Nhiệm vụ 12 loại tự cập nhật qua Event Bus, thành tựu (kể cả ẩn), phúc lợi, điểm danh, thư tín.

### Giftcode & đền bù
- Giftcode 10 loại, quy trình nhận nguyên tử 10 bước, chống nhận trùng/vượt lượt/spam; code ra mắt THAISOV1, KHAIDAOKYNGUYEN.
- Đền bù 9 loại, phát hành thủ công bởi admin; mẫu "Bảo trì lớn" và "Sự cố nghiêm trọng".
- Kho đền bù cũ (5 tab, nhận từng gói / nhận tất cả / lịch sử / phân trang), import dữ liệu cũ có chữ ký HMAC, bảng ánh xạ vật phẩm, danh sách đối soát.
- `/admin code ...`, `/admin compensation ...` có modal, bản nháp, xem trước, thống kê, xuất CSV, audit log.

### Đồ họa
- 648 emoji pixel 128×128 nền trong suốt (gồm 36 GIF ≤ 256 KB) và 128 banner 16:9, vẽ bằng `tools/gen_assets.py`.
- Emoji Manager: manifest + alias, cache, đồng bộ Application Emoji/emoji máy chủ, tải lại emoji bị xóa, fallback Unicode, báo cáo thiếu.
