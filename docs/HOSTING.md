# Chạy bot trên hosting

Bot là **worker** (luôn chạy, nối tới Discord), không phải trang web. Lệnh chạy trên mọi hosting:

```
python main.py
```

Yêu cầu: **Python 3.11 trở lên**, cài `requirements.txt`, khoảng 300 MB RAM, ổ đĩa lưu được file (database SQLite).

## Biến môi trường / file .env
**Bot tự tạo `.env`** ở lần chạy đầu (chép từ `.env.example`, tự sinh `LEGACY_IMPORT_SECRET`):
- Chạy trong terminal (Termux, VPS): bot **hỏi token** (nhập ẩn) và **ID admin**, lưu vào `.env`, rồi chạy luôn.
- Chạy trên hosting (console không gõ được): bot tạo `.env` rồi dừng với thông báo *Chưa có DISCORD_TOKEN* →
  mở **File Manager → `.env`**, điền `DISCORD_TOKEN=` và `ADMIN_IDS=`, bấm Start lại.
  Hoặc điền ở mục *Variables / Environment / Startup* của hosting (biến ở đây luôn được ưu tiên hơn file `.env`).

| Biến | Bắt buộc | Ghi chú |
|---|---|---|
| `DISCORD_TOKEN` | ✔ | Token bot (Developer Portal → Bot → Reset Token). **Không** đưa vào code / GitHub |
| `ADMIN_IDS` | ✔ | ID Discord của bạn (nhiều ID cách nhau dấu phẩy) |
| `LEGACY_IMPORT_SECRET` | nên có | Chuỗi ngẫu nhiên dài, dùng khi nhập đền bù cũ |
| `DEV_GUILD_ID` | tùy | ID máy chủ test để slash command hiện ngay |
| `DB_PATH` | tùy | Nơi lưu database. Phải nằm trên ổ **không bị xóa khi deploy lại** (xem từng hosting) |
| `BACKUP_DIR` | tùy | Thư mục sao lưu, nên cùng ổ với database |
| `PORT` | tùy | Chỉ khi hosting bắt buộc mở cổng web: bot mở `/health` trả `ok` |

Nhớ bật **MESSAGE CONTENT INTENT** trong Developer Portal → Bot.

## 1. Hosting bot Discord dạng panel (Pterodactyl / "Discord Bot Hosting")
Phổ biến ở các dịch vụ hosting bot giá rẻ / miễn phí.
1. Tạo server loại **Python**, chọn phiên bản **3.11 / 3.12**.
2. Đưa code lên:
   - Panel có ô **Git Repo**: điền `https://github.com/hoangbinhhoangbinh121-netizen/TienLoChiTon` (repo riêng tư thì điền thêm username + Personal Access Token).
   - Hoặc **File Manager → Upload** file `thaiso_v1.0.1.zip` → chuột phải **Unarchive** → chuyển nội dung thư mục `thaiso/` ra ngoài thư mục gốc.
3. **Startup**: file chạy (`App py file` / `BOT PY FILE`) = `main.py`; file thư viện = `requirements.txt`.
4. Bấm **Start** một lần: bot tự tạo `.env` rồi dừng. Mở `.env` trong File Manager, điền `DISCORD_TOKEN`, `ADMIN_IDS` (hoặc điền ở tab Startup nếu panel có).
5. Bấm **Start** lại, xem Console. Database `thaiso.db` nằm trong thư mục server, không mất khi khởi động lại.

### Server panel loại Node.js (báo `Cannot find module '/home/container/index.js'`)
Bot là Python, nhưng repo có sẵn `index.js` để chạy được trên server Node:
1. Đưa code vào **thư mục gốc** của server (`/home/container`): tab **GitHub** / Git Repo điền link repo, hoặc
   upload `thaiso_v1.0.1.zip` → Unarchive → chuyển **nội dung** thư mục `thaiso/` ra ngoài. Phải thấy `index.js`, `main.py`, `bot/` ở ngay thư mục gốc.
2. Startup: `MAIN_FILE` (file chạy) = `index.js`.
3. Start: `index.js` tìm Python ≥ 3.11, tự cài thư viện vào `.pydeps` (lần đầu 1–3 phút), rồi chạy `main.py`.
4. Console báo *Server này là Node.js và KHÔNG có Python* → vào **Startup → Docker Image** chọn Python 3.12
   (nếu có), hoặc tạo server loại Python / nhờ nhà cung cấp đổi egg. Với server Python: file chạy `main.py`.

## 2. Railway
1. **New Project → Deploy from GitHub repo** → chọn repo. Railway tự nhận `Dockerfile`.
2. **Variables**: thêm `DISCORD_TOKEN`, `ADMIN_IDS`, `LEGACY_IMPORT_SECRET`.
3. **Volume**: chuột phải service → *Attach Volume* → mount path `/data` (bắt buộc, nếu không mỗi lần deploy lại sẽ **mất dữ liệu**).
4. Không cần mở domain/cổng. Mỗi lần `git push` Railway tự build lại, dữ liệu trong `/data` vẫn giữ.

## 3. Render / Koyeb / Fly.io
- Render: tạo **Background Worker** (trả phí), runtime Docker, gắn **Disk** vào `/data`.
  Gói **Web Service** miễn phí: đặt biến `PORT` (Render tự đặt) — bot mở `/health`; nhưng gói miễn phí **tự ngủ và không có ổ lưu bền**, dữ liệu sẽ mất → chỉ dùng để thử.
- Koyeb / Fly.io: deploy từ GitHub bằng `Dockerfile`, gắn volume vào `/data`.

## 4. VPS / máy riêng có Docker
```bash
git clone https://github.com/hoangbinhhoangbinh121-netizen/TienLoChiTon.git && cd TienLoChiTon
python main.py   # lần đầu: tự tạo .env, hỏi token + ID admin, Ctrl+C sau khi bot online
docker build -t thaiso .
docker run -d --name thaiso --restart unless-stopped --env-file .env -v thaiso_data:/data thaiso
docker logs -f thaiso
```
Cập nhật: `git pull && docker build -t thaiso . && docker rm -f thaiso` rồi chạy lại lệnh `docker run` (dữ liệu trong volume `thaiso_data` vẫn còn).
Không dùng Docker: xem [VPS.md](VPS.md) (systemd).

## Chuyển dữ liệu từ Termux lên hosting
1. Trên Discord (bot đang chạy ở Termux): `?backupdb` → nhận file `.zip`.
2. Tắt bot ở Termux (**chỉ chạy một nơi**, hai bot cùng token sẽ tranh nhau).
3. Chạy bot trên hosting, rồi `?caifile db` kèm file `.zip` vừa nhận → **Xác nhận ghi đè**.

## Lỗi thường gặp
| Console báo | Cách sửa |
|---|---|
| `Cần Python 3.11 trở lên` | Đổi phiên bản Python của server sang 3.11/3.12 |
| `Chưa có DISCORD_TOKEN` | Mở file `.env` bot vừa tạo, điền `DISCORD_TOKEN=`, hoặc đặt biến `DISCORD_TOKEN` trên hosting |
| `Discord từ chối token (401)` | Token sai / đã reset → Reset Token, dán lại |
| `Chưa bật Message Content Intent` | Developer Portal → Bot → bật MESSAGE CONTENT INTENT |
| `ModuleNotFoundError` | Hosting chưa cài thư viện: chạy `pip install -r requirements.txt` hoặc đặt file thư viện = `requirements.txt` |
| Dữ liệu mất sau khi deploy lại | Chưa gắn volume / disk; đặt `DB_PATH=/data/thaiso.db` và gắn ổ vào `/data` |
