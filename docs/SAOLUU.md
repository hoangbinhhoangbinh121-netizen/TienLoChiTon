# Sao lưu, khôi phục và cài file từ Google Drive

Các lệnh dưới đây chỉ dành cho ID có trong `ADMIN_IDS` (file `.env`). Bot gửi kết quả **riêng cho bạn**:
lệnh slash chỉ bạn thấy, lệnh `?`/`.` gửi vào tin nhắn riêng. Bản sao lưu chứa dữ liệu người chơi, đừng chia sẻ công khai.

## Lệnh
| Lệnh | Tác dụng |
|---|---|
| `?backupdb` · `/backupdb` (`?bkdb`) | Sao lưu database **ngay** và gửi file `.zip` cho bạn |
| `?saoluu` · `/saoluu` (`?backup`) | Màn quản lý: danh sách bản sao lưu, nút **Sao lưu ngay**, **Sao lưu & tải về**, **Cài file / ghi đè**, chọn bản để tải về / khôi phục |
| `?khoiphuc [tên]` · `/khoiphuc` | Khôi phục database từ một bản sao lưu (có nút xác nhận) |
| `?caifile <loại> <link>` · `/caifile` (`?taive`) | Tải file từ Google Drive / Dropbox / GitHub / link trực tiếp, **hoặc đính kèm file**, rồi ghi đè |
| `?khoidonglai` · `/khoidonglai` | Khởi động lại bot để áp dụng code / dữ liệu mới |

Bot vẫn tự sao lưu mỗi `BACKUP_INTERVAL_MIN` phút và giữ `BACKUP_KEEP` bản tự động. Bản thủ công không bị xóa tự động.

## Các chỗ có thể tải về ghi đè (`loại`)
| Loại | File nhận | Bot kiểm tra gì |
|---|---|---|
| `db` | `.db`, hoặc `.zip` / `.gz` chứa 1 file `.db` | Đúng SQLite, toàn vẹn, có bảng của Thái Sơ. **Sao lưu bản hiện tại trước** (`thaiso_pre_restore_…`), thay xong tự chạy migration, không cần tắt bot |
| `assets` | `.zip` có `assets/emoji/...`, `assets/banners/...` (đúng cấu trúc bộ art kit) | Chỉ nhận **tên file đã có**; emoji 128×128, nền trong suốt, GIF động ≤256 KB; banner 16:9. File sai bị từ chối riêng, file đúng vẫn được ghi |
| `data` | `.zip` có `data/*.json`, hoặc 1 file `.json` | JSON hợp lệ, chỉ ghi đè file đã có, **dựng thử toàn bộ dữ liệu** trước (đủ 36 cảnh giới, 108 đại đạo…). Sai là từ chối cả gói |
| `update` | `.zip` bản phát hành (`thaiso_v….zip`) | Phải có `bot/main.py`. **Không đụng** `.env`, database, `backups/` |

Mọi lần ghi đè đều:
1. Hiện **bảng xem trước** (bao nhiêu file, file nào bị từ chối và vì sao) với nút **Xác nhận ghi đè** / **Hủy**.
2. Nén các file cũ vào `backups/<loại>_before_<thời gian>.zip` trước khi thay.
3. Ghi nhật ký vào `/admin audit`.

Sau khi cài `data` hoặc `update`, bấm **Khởi động lại bot** (hoặc `?khoidonglai`). Nếu `requirements.txt` đổi, chạy
`pip install -r requirements.txt` trước. Sau khi cài `assets`, khởi động lại để emoji mới được đưa lên Discord.

## Lấy link Google Drive đúng cách
1. Tải file lên Drive, bấm **⋮** → **Chia sẻ** → **Chia sẻ**.
2. Mục *Quyền truy cập chung* chọn **Bất kỳ ai có đường liên kết** (Người xem).
3. Bấm **Sao chép đường liên kết**. Link có dạng `https://drive.google.com/file/d/<ID>/view?usp=sharing`.
4. Discord: `/caifile loai:assets link:<dán link>` hoặc `?caifile assets <dán link>`.

Lưu ý:
- Phải là link của **file**, không phải thư mục. Hãy nén nhiều file thành `.zip` trước.
- Link để chế độ *Bị hạn chế* thì bot báo lỗi "trang web chứ không phải file". Đổi quyền như bước 2.
- Giới hạn 300 MB một file. File lớn trên Drive có trang "không quét virus được", bot tự vượt qua.
- Sau khi cài xong có thể tắt chia sẻ hoặc xóa file trên Drive (nhất là file database).

## Ví dụ
- Họa sĩ vẽ xong emoji: nén thư mục `assets/` → Drive → `?caifile assets <link>` → **Xác nhận ghi đè** → **Khởi động lại bot**.
- Chuyển bot sang máy khác: máy cũ `?backupdb` (nhận file zip) → máy mới `?dungbackup` kèm file zip đó (hoặc `?caifile db`).
- Cập nhật bản mới: tải `thaiso_v….zip` lên Drive → `?caifile update <link>` → **Khởi động lại bot**.
- Lỡ tay cài sai database: `?saoluu` → chọn bản `thaiso_pre_restore_…` → **Khôi phục bản này**.

## Dùng lại file `?backupdb` — `?dungbackup`

1. Gõ `?backupdb` → bot gửi file `.zip` vào tin nhắn riêng. Tải file về máy.
2. Ở bot mới / hosting mới: gõ **`?dungbackup`** và **đính kèm file .zip** đó (hoặc `?dungbackup <link Google Drive>`; slash: `/dungbackup`).
3. Bot kiểm tra file, hiện số người chơi / dung lượng → bấm **Xác nhận**. Database hiện tại được sao lưu tự động trước khi thay.

Tên khác: `?napdb`, `?nhapdb`, `?loaddb`. Giống hệt `?caifile db`.
