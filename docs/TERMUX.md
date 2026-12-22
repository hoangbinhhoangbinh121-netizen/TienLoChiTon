# Chạy trên Termux (Android)

```bash
pkg update && pkg upgrade
pkg install python git sqlite libjpeg-turbo libpng freetype zlib termux-api
termux-setup-storage                      # nếu cần đọc file zip trong bộ nhớ máy
mkdir -p ~/thaiso && cd ~/thaiso
unzip /sdcard/Download/thaiso_v1.0.1.zip -d .
python -m venv .venv && . .venv/bin/activate
pip install --upgrade pip wheel
pip install -r requirements.txt           # Pillow có thể mất vài phút để build
cp .env.example .env && nano .env         # DISCORD_TOKEN, ADMIN_IDS, LEGACY_IMPORT_SECRET
python -m bot.main
```

Ghi chú:

- Giữ bot chạy khi tắt màn hình: `termux-wake-lock` (gói termux-api) trước khi chạy, và tắt tối ưu pin cho Termux.
- Chạy nền: `pkg install tmux` → `tmux new -s thaiso` → `python -m bot.main` → `Ctrl+B D` để tách; `tmux attach -t thaiso` để quay lại.
- Nếu Pillow build lỗi: `pkg install python-pillow` rồi tạo venv với `python -m venv --system-site-packages .venv`.
- SQLite WAL hoạt động bình thường trên bộ nhớ trong của Termux (`~`); **không** đặt `DB_PATH` trong `/sdcard` (FUSE không hỗ trợ khóa WAL ổn định).
- Không cần GPU hay dịch vụ AI bên ngoài: NPC chạy bằng state machine + utility scoring nội bộ.

## Sao lưu & cài file ngay trên Discord
Không cần mở Termux để sao lưu hay thay file:
- `?backupdb`: bot gửi bản sao lưu vào tin nhắn riêng của bạn.
- `?caifile assets <link Google Drive>`: thay emoji/banner. `?caifile update <link>`: cập nhật bot. Sau đó `?khoidonglai`.
- Chi tiết: [SAOLUU.md](SAOLUU.md).
