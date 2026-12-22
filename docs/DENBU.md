# Đền bù, đền bù cũ và hết hạn

## Vì sao `?denbucu` đang trống?
Bot mới cài **chưa có gói đền bù nào**. Theo thiết kế, gói đền bù chỉ xuất hiện khi **quản trị viên tạo và phát hành**
(bot không tự phát quà vô hạn). Kho đền bù cũ chứa các gói của **phiên bản trước**: gói đã lưu trữ (archive), hoặc gói nhập từ bot cũ.

## Người chơi nhận thế nào
| Lệnh | Làm gì |
|---|---|
| `?denbu` | Gói đền bù đang phát hành → chọn gói → **Nhận gói này** hoặc **Nhận tất cả gói hợp lệ** |
| `?denbucu` | Kho đền bù cũ, chia mục: Chưa nhận · Đã nhận · Không đủ điều kiện · Đã hết hạn · Vĩnh viễn |
| `?lichsudenbu` | Lịch sử đã nhận (kể cả đã nhận ở bot cũ khi có dữ liệu nhập) |
| `?hethan` (`?hh`) | Gói đền bù / thư có quà **sắp hết hạn trong 7 ngày**, **đã hết hạn**, và hiệu ứng tăng ích còn bao lâu |

Mỗi gói chỉ nhận được **1 lần/tài khoản** (kể cả sau luân hồi, bấm nhiều lần hay dùng nhiều lệnh cùng lúc).

## Quản trị viên: tạo gói đền bù (hiện hành)
Cần ID của bạn trong `ADMIN_IDS` (file `.env`).

1. `/admin compensation create` (hoặc `?admin compensation create`) → điền form:
   - **Tên gói**, **Loại** (`bao_tri`, `mat_ket_noi`, `loi_database`, …), **Nguyên nhân**.
   - **Phần thưởng**: gõ mẫu có sẵn `bao_tri_lon` / `su_co_nghiem_trong`, hoặc tự ghi mỗi dòng một phần thưởng, ví dụ dòng 1 `linh_thach 50000`, dòng 2 `tu_linh_dan 10`.
   - **Tùy chọn**: `scope=all;min_realm=0;retroactive=1;permanent=0;expires_hours=168`
     - `retroactive=1`: người nhập đạo **sau** sự cố cũng nhận được. Để `0` nếu chỉ dành cho người chơi cũ.
     - `expires_hours=168`: hết hạn sau 7 ngày (`0` = không hạn). `permanent=1`: vĩnh viễn.
2. Bot trả về bản nháp có ID dạng `cmp_...` → kiểm tra phần thưởng → bấm **Xác nhận phát hành**
   (hoặc `/admin compensation publish goi:cmp_...`).
3. Người chơi vào `?denbu` để nhận.

## Đưa gói vào kho đền bù cũ
- Khi sang phiên bản mới: `/admin compensation archive goi:cmp_...` → gói chuyển sang `?denbucu`, **không bị xóa**,
  người chưa nhận vẫn nhận được (nếu đủ điều kiện), người đã nhận không nhận lại.
- Mở lại gói: `/admin compensation reopen goi:cmp_... gio_het_han:72`.

## Nhập đền bù từ bot cũ
1. Chuyển dữ liệu cũ sang định dạng `docs/legacy_example.json` (gói, phần thưởng, danh sách ai đã nhận).
2. Ký: `python -m tools.import_legacy sign du_lieu.json da_ky.json` (dùng `LEGACY_IMPORT_SECRET`).
3. Nhập: `/admin compensation import tep:da_ky.json`, hoặc tắt bot rồi chạy `python -m tools.import_legacy apply da_ky.json`.
4. Vật phẩm cũ không còn tồn tại → `/admin compensation map ma_cu:<khóa cũ> phan_thuong:tu_linh_dan 1` rồi `publish`.
5. Bản ghi mơ hồ → `/admin compensation reconcile` để xử lý tay. Bot **không tự đoán** ai đã nhận.

## Hết hạn (quản trị)
| Lệnh | Tác dụng |
|---|---|
| `/admin compensation expire goi:cmp_... gio:0` | Gói hết hạn **ngay** (`gio:24` = hết hạn sau 24 giờ). Bỏ cờ vĩnh viễn nếu có |
| `/admin code expire ma:THAISOV1 gio:0` | Giftcode hết hạn ngay hoặc sau N giờ |
| `/admin compensation reopen goi:... gio_het_han:N` | Gia hạn / mở lại gói đã hết hạn |

Hết hạn **không xóa** gói hay mã; lịch sử nhận được giữ nguyên, người chơi thấy ở mục **Đã hết hạn** và trong `?hethan`.
