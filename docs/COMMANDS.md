# Danh sách lệnh — Thái Sơ Đạo Giới v1.1.0

> Tự sinh từ mã nguồn (`tools/gen_docs.py`). Mọi lệnh người chơi dùng được với tiền tố `?` hoặc `.` (VD `?tuluyen`, `.tuluyen`) và dạng slash `/` khi có.
> Lệnh có giao diện nút/menu: chỉ người mở mới bấm được; tự vô hiệu sau 3 phút không thao tác.

## Khởi đầu

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?menu` | ?m | ✔ | Menu chính Thái Sơ Đạo Giới |
| `?nhapdao [dao_hieu]` | — | ✔ | Nhập đạo — tạo nhân vật |
| `?hoso [nguoi_choi]` | — | ✔ | Hồ sơ nhân vật |
| `?profile [nguoi_choi]` | — | ✔ | Hồ sơ nhân vật (alias của hoso) |
| `?danhhieu` | — | ✔ | Chọn danh hiệu hiển thị |
| `?caidat` | — | ✔ | Cài đặt giao diện cá nhân |
| `?lenh` | ?trogiup, ?help | ✔ | Danh sách toàn bộ lệnh |

## Tu luyện

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?tuluyen` | ?tl | ✔ | Tu luyện linh tức tuần hoàn (?tuluyen / .tuluyen) |
| `?bequan [che_do] [gio]` | — | ✔ | Bế quan (ngoại tuyến theo thời gian thực) |
| `?ngodao [phuong_thuc]` | — | ✔ | Ngộ đạo — thu thập & kết hợp mảnh đạo lý |
| `?dotpha [hanh_dong]` | — | ✔ | Xem điều kiện & đột phá cảnh giới |
| `?phahan` | — | ✔ | Phá hạn — hoàn thiện cảnh giới vượt Đạo Mãn |
| `?linhcan` | — | ✔ | Linh căn & tiến hóa |
| `?thechat` | — | ✔ | Thể chất & cây tiến hóa |
| `?daochung` | — | ✔ | Bản mệnh đạo chủng |
| `?daodao` | — | ✔ | 108 đại đạo |
| `?noicanh` | — | ✔ | Nội cảnh thế giới |

## Công pháp & trang bị

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?congphap` | — | ✔ | Công pháp: chủ tu, khắc phục, sáng tạo, truyền thụ |
| `?thanthong` | — | ✔ | Thần thông & ô trang bị |
| `?tuido` | ?inv | ✔ | Túi đồ |
| `?dung <vat_pham> [so_luong]` | — | ✔ | Sử dụng vật phẩm |
| `?khoa <muc_tieu>` | — | ✔ | Khóa/mở khóa vật phẩm hoặc pháp bảo (chống bán/phân giải nhầm) |
| `?phapbao` | — | ✔ | Pháp bảo: trang bị, cường hóa, khảm đạo văn, phân giải |
| `?trangbi [ma]` | — | ✔ | Trang bị pháp bảo theo mã instance (hoặc mở giao diện) |
| `?linhthu` | — | ✔ | Linh thú |
| `?nghenghiep` | — | ✔ | 20 nghề nghiệp & chế tạo |

## Thế giới

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?thegioi` | — | ✔ | Thế giới, thời tiết, sự kiện |
| `?bando` | — | ✔ | Bản đồ 72 khu vực |
| `?didi <khu_vuc>` | — | ✔ | Di chuyển đến khu vực |
| `?khampha` | — | ✔ | Khám phá khu vực hiện tại |
| `?bicanh` | — | ✔ | Vào bí cảnh khu vực (miễn phí 1 lần/ngày) |
| `?npc [ten]` | — | ✔ | NPC tại khu vực |
| `?daohuu` | — | ✔ | Quan hệ đạo hữu với NPC |
| `?thach` | — | ✔ | Thách đấu |
| `?thach dau [doi_thu]` | — | ✔ | Thách đấu: khu vực (không chỉ định) hoặc mời luận võ (PvP tự nguyện) |
| `?thachdau [doi_thu]` | — | — |  |
| `?phoban` | — | ✔ | Phó bản tổ đội |
| `?boss` | — | ✔ | Boss nhiều giai đoạn |

## Xã hội & kinh tế

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?tongmon` | — | ✔ | Tông môn |
| `?cuahang` | ?shop | ✔ | Cửa hàng NPC |
| `?cho [tim]` | — | ✔ | Chợ người chơi |
| `?giaodich <nguoi_nhan> <vat_pham> [so_luong] [gia] [tien_te]` | — | ✔ | Giao dịch trực tiếp (người nhận phải xác nhận) |
| `?nhiemvu` | — | ✔ | Nhiệm vụ |
| `?thanhtuu` | — | ✔ | Thành tựu |
| `?phucloi` | — | ✔ | Phúc lợi |
| `?diemdanh` | — | ✔ | Điểm danh hằng ngày |
| `?thu` | — | ✔ | Thư tín |
| `?luanhoi` | — | ✔ | Luân hồi chuyển thế (có xác nhận) |
| `?chuyenthe` | — | ✔ | Luân hồi chuyển thế (alias) |

## Vạn Vật Khai Đạo

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?linhvat` | ?lv | ✔ | Linh vật — vạn vật hữu linh |
| `?thiendao` | ?td | ✔ | Thiên Đạo: thiên luật, thiên mệnh, công đức |
| `?sangdao` | — | ✔ | Sáng đạo: cảnh giới tự sáng |
| `?sangtaocanhgioi` | ?stcg | ✔ | Tự sáng tạo cảnh giới |
| `?daothong` | ?dt | ✔ | Đạo thống: lập trường phái, học thuyết |
| `?thoikhong` | ?dongthoigian, ?tk | ✔ | Dòng thời gian song song |
| `?nhanqua` | ?nq | ✔ | Nhân quả: Nhân Quả Ấn, lời hứa |
| `?catnhanqua` | ?cnq | ✔ | Cắt đứt nhân quả |
| `?daotang` | — | ✔ | Đạo Tàng: thư viện tri thức |
| `?bienniensu` | ?bns | ✔ | Đạo Giới Biên Niên Sử |
| `?luandao <doi_thu>` | ?daotranh | ✔ | Mời người khác đạo thống luận đạo (cần đồng ý) |

## Quà & đền bù

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?giftcode [ma]` | ?code | ✔ | Nhập giftcode |
| `?denbu` | — | ✔ | Gói đền bù hiện hành |
| `?denbucu` | — | ✔ | Kho đền bù cũ |
| `?tilerot` | ?tlr, ?droprate, ?bangroi | ✔ | Bảng tỉ lệ rơi vật phẩm: khám phá, chiến đấu, phó bản, boss, bí cảnh, tra từng vật phẩm |
| `?tuchat` | ?bangtuchat, ?tc | ✔ | Bảng tư chất: tỉ lệ linh căn (hạ → thiên phẩm), thể chất, tinh thuần, biến dị |
| `?hethan` | ?hh | ✔ | Gói đền bù, thư, hiệu ứng đã/sắp hết hạn |
| `?lichsudenbu` | — | ✔ | Lịch sử nhận đền bù |

## Quản trị

| Lệnh | Bí danh | Slash | Mô tả |
|---|---|---|---|
| `?admin` | — | ✔ | Quản trị Thái Sơ Đạo Giới |
| `?admin compensation` | — | ✔ | Quản trị đền bù |
| `?admin compensation expire <goi> [gio]` | — | ✔ | Cho gói đền bù hết hạn (ngay hoặc sau N giờ) |
| `?admin compensation publish <goi>` | — | ✔ | Phát hành gói đền bù (sau khi xác nhận sự cố) |
| `?admin compensation map <ma_cu> <phan_thuong>` | — | ✔ | Ánh xạ vật phẩm cũ → phần thưởng mới (admin xác nhận) |
| `?admin compensation preview <goi>` | — | ✔ | Xem trước gói đền bù |
| `?admin compensation reopen <goi> [gio_het_han]` | — | ✔ | Mở lại gói đã lưu trữ |
| `?admin compensation create` | — | ✔ | Tạo gói đền bù (bản nháp) |
| `?admin compensation import <tep>` | — | ✔ | Nhập dữ liệu đền bù từ bot cũ (JSON đã ký HMAC) |
| `?admin compensation reconcile [ban_ghi] [hanh_dong]` | — | ✔ | Danh sách cần đối soát / xử lý một bản ghi |
| `?admin compensation history <goi>` | — | ✔ | Lịch sử nhận của một gói |
| `?admin compensation archive <goi>` | — | ✔ | Lưu trữ gói (chuyển vào kho đền bù cũ, không xóa) |
| `?admin compensation list [trang_thai]` | — | ✔ | Danh sách gói đền bù |
| `?admin backup` | — | ✔ | Sao lưu database ngay |
| `?admin audit` | — | ✔ | Nhật ký thao tác quản trị |
| `?admin emoji` | — | ✔ | Quản lý emoji pixel |
| `?admin emoji report` | — | ✔ | Báo cáo asset/emoji thiếu |
| `?admin emoji sync [upload] [gioi_han]` | — | ✔ | Đồng bộ emoji với Discord (application emoji, fallback emoji máy chủ) |
| `?admin event` | — | ✔ | Khởi phát một sự kiện thế giới ngẫu nhiên |
| `?admin code` | — | ✔ | Quản trị giftcode |
| `?admin code list [trang_thai]` | — | ✔ | Danh sách giftcode |
| `?admin code edit <ma> <truong> <gia_tri>` | — | ✔ | Sửa thuộc tính giftcode |
| `?admin code export <ma>` | — | ✔ | Xuất báo cáo CSV lượt nhận giftcode |
| `?admin code expire <ma> [gio]` | — | ✔ | Cho giftcode hết hạn (ngay hoặc sau N giờ) |
| `?admin code create [ma]` | — | ✔ | Tạo giftcode (Modal, mặc định bản nháp) |
| `?admin code stats <ma>` | — | ✔ | Thống kê / xem trước giftcode |
| `?admin code disable <ma>` | — | ✔ | Vô hiệu hóa giftcode |
| `?admin mail` | — | ✔ | Gửi thư cá nhân/toàn máy chủ (có đính kèm) |
| `?admin andaotang <so>` | — | ✔ | Ẩn một ghi chép Đạo Tàng vi phạm |
| `?admin integrity` | — | ✔ | Kiểm tra toàn vẹn dữ liệu |
| `?backupdb` | ?bkdb | ✔ | [Admin] Sao lưu database ngay và gửi file cho bạn |
| `?saoluu` | ?backup, ?bk | ✔ | [Admin] Quản lý sao lưu: tạo, tải về, khôi phục |
| `?khoiphuc [ten]` | ?restore | ✔ | [Admin] Khôi phục database từ một bản sao lưu |
| `?dungbackup [tep] [link]` | ?napdb, ?nhapdb, ?loaddb, ?usebackup | ✔ | [Admin] Dùng file từ ?backupdb: đính kèm file hoặc dán link Drive để nạp lại database |
| `?caifile [loai] [link] [tep]` | ?taive, ?install | ✔ | [Admin] Tải file từ Google Drive / link / đính kèm để ghi đè dữ liệu |
| `?khoidonglai` | ?restart | ✔ | [Admin] Khởi động lại bot (áp dụng code / dữ liệu mới) |
