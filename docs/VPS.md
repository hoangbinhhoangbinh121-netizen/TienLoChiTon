# Chạy trên VPS (Ubuntu/Debian)

```bash
sudo apt update && sudo apt install -y python3 python3-venv python3-pip git sqlite3
cd /opt && sudo mkdir thaiso && sudo chown $USER thaiso && cd thaiso
# giải nén thaiso_v1.0.1.zip vào đây
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env && nano .env     # DISCORD_TOKEN, ADMIN_IDS, LEGACY_IMPORT_SECRET
python -m tools.sync_emoji --report   # kiểm tra asset
python -m bot.main                    # chạy thử, Ctrl+C để dừng
```

## Chạy nền bằng systemd

`/etc/systemd/system/thaiso.service`:

```ini
[Unit]
Description=Thai So Dao Gioi Discord bot
After=network-online.target

[Service]
WorkingDirectory=/opt/thaiso
ExecStart=/opt/thaiso/.venv/bin/python -m bot.main
Restart=always
RestartSec=5
User=thaiso

[Install]
WantedBy=multi-user.target
```

```bash
sudo useradd -r -s /usr/sbin/nologin thaiso && sudo chown -R thaiso /opt/thaiso
sudo systemctl daemon-reload && sudo systemctl enable --now thaiso
journalctl -u thaiso -f        # xem log (JSON khi LOG_JSON=1)
```

## Vận hành

- **Backup**: tự động mỗi `BACKUP_INTERVAL_MIN` phút vào `BACKUP_DIR`, giữ `BACKUP_KEEP` bản (SQLite backup API, nhất quán khi bot đang chạy).
  Thủ công: `?backupdb` (gửi file cho bạn), `?saoluu`, hoặc `python -m tools.admin_cli backup`.
- **Khôi phục**: `?khoiphuc` / `?saoluu` → chọn bản → Khôi phục (không cần tắt bot). Hoặc thủ công: dừng bot → chép file backup thành `DB_PATH` (xóa `-wal`, `-shm` cũ) → khởi động lại.
- **Cài file từ Google Drive**: `?caifile <db|assets|data|update> <link>`, xem [SAOLUU.md](SAOLUU.md).
- **Cập nhật phiên bản**: dừng bot → backup → chép mã mới (giữ `.env`, `thaiso.db`, `backups/`) → `pip install -r requirements.txt` → khởi động.
  Migration tự chạy, không xóa dữ liệu; event chưa xử lý trong `event_outbox` được xử lý tiếp khi khởi động.
- **Kiểm tra toàn vẹn**: `/admin integrity` hoặc `python -m tools.admin_cli integrity`.
