# Thái Sơ Đạo Giới — V1.1.0 · Kỷ Nguyên Khai Đạo

Discord RPG Bot tu tiên viết bằng Python 3.11+ / discord.py 2.x / SQLite WAL (aiosqlite).

- Lệnh tiền tố **`?`** và **`.`** (VD `?tuluyen`, `.tuluyen`, `.tl`), slash `/`, button, select menu, modal.
- Toàn bộ dữ liệu game nằm trong `data/*.json` (data registry, sinh bởi `tools/gen_data.py`), không hardcode giữa các module.
- Mọi phần thưởng (giftcode, đền bù, thư, nhiệm vụ, thành tựu, phúc lợi) đi qua **một** `RewardService` có idempotency key.

## Chạy nhanh

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
# lần chạy đầu bot tự tạo .env và hỏi DISCORD_TOKEN, ADMIN_IDS (hoặc tự chép .env.example → .env)
python -m bot.main
```

Trên Discord Developer Portal → Bot: bật **Message Content Intent** (cần cho lệnh `?`/`.`).
Mời bot với scope `bot applications.commands`, quyền: Send Messages, Embed Links, Attach Files, Use External Emojis, Read Message History.

Hướng dẫn chi tiết: [docs/VPS.md](docs/VPS.md) · [docs/TERMUX.md](docs/TERMUX.md) · [docs/DENBU.md](docs/DENBU.md) (đền bù, đền bù cũ, hết hạn) · [docs/TI_LE.md](docs/TI_LE.md) (bảng tỉ lệ rơi & tư chất) · [docs/HOSTING.md](docs/HOSTING.md) (hosting, Docker, Railway) · [docs/SAOLUU.md](docs/SAOLUU.md) (sao lưu, khôi phục, cài file từ Google Drive)

## Cấu trúc

```
bot/
  main.py               ThaiSoBot: tiền tố ?/., chống spam lệnh, xử lý lỗi, vòng lặp nền (NPC, thế giới, backup, kinh tế, outbox)
  core/                 config (.env), db (Transaction Manager), events (Event Bus outbox), migrations, registry,
                        bignum (số lớn dạng TEXT), clock, locks, logging_setup (JSON log), errors, text
  services/             Service layer — mỗi module sở hữu dữ liệu của mình:
                        player, stats, cultivation, realm, talents, dao, inner_world, techniques, items, professions,
                        beasts, combat, world, npc, sect, economy, quests, giftcode, compensation, mail, welfare,
                        reincarnation, rewards, audit, spirits, heaven, creation, doctrine, timeline, karma, library, repo (Repository: tiền tệ, túi đồ, instance, bộ đếm), game (container)
  ui/                   Giao diện Discord: common (OwnedView, Paginator, FormModal), screens, cultivation, gear, world,
                        social, vandao, rewards, admin, battle, registry (sổ đăng ký màn hình)
  cogs/                 player.py (lệnh người chơi), admin.py (/admin ...), base.py
  emoji_manager.py      Emoji Manager (manifest, cache, đồng bộ ID thật, fallback Unicode)
data/                   Data registry JSON
assets/                 emoji/ (1013 emoji pixel 128×128, 60 GIF) · banners/ (128 banner 16:9) · emoji_manifest.json
migrations/             001_init.sql · 002_van_vat_khai_dao.sql
tools/                  gen_data.py · gen_data_v11.py · vandao_art.py · gen_assets.py · pixel_engine.py · emoji_art.py · sync_emoji.py · import_legacy.py · admin_cli.py · gen_docs.py
tests/                  pytest (unit + integration + UI smoke + tình huống bắt buộc)
docs/                   COMMANDS.md · SCHEMA.md · VPS.md · TERMUX.md · legacy_example.json
```

## Quy mô dữ liệu (đếm từ registry)

| Hạng mục | Số lượng |
|---|---|
| Đại cảnh giới (6 kỷ nguyên × 6) | 36, mỗi cảnh giới có điều kiện đột phá & tài nguyên đặc thù riêng |
| Tiểu cảnh giới | 6 (Sơ Khuyết → Phá Hạn) |
| Đại đạo | 108 (12 nhóm) |
| Linh căn / đặc thù | 42 / 12 |
| Thể chất · nhánh biến dị | 40 · 20 |
| Công pháp (đặc biệt) · thần thông · truyền thừa | 140 (20) · 100 · 30 |
| Vật phẩm | 893 (12 phẩm cấp) |
| Linh thú · khu vực (6 tầng) · NPC | 80 · 72 · 100 |
| Nghề nghiệp · công thức | 20 · 176 |
| Emoji pixel (gồm 60 GIF) · banner | 1013 · 128 |
| Loại linh vật · giai đoạn · dòng thời gian | 10 · 7 · 5 (15 kết cục) |

## Kiến trúc đồng bộ

- **Transaction Manager** (`core/db.py`): một kết nối ghi, `BEGIN IMMEDIATE`, tự retry khi DB bị khóa, lỗi bất kỳ → `ROLLBACK` toàn bộ.
- **Event Bus bền vững** (`core/events.py`): service gọi `tx.emit(...)` → ghi `event_outbox` trong *cùng* giao dịch. Handler (nhiệm vụ, thành tựu,
  phúc lợi mốc cảnh giới, mở tầng thế giới, audit) chạy trong giao dịch riêng, đánh dấu `event_handled(event_id, handler)` → restart không mất,
  không nhân đôi phần thưởng.
- **Giftcode** (10 bước): tồn tại → trạng thái → thời hạn → điều kiện (cảnh giới, máy chủ, cá nhân) → lịch sử nhận → khóa lượt dùng
  nguyên tử (`UPDATE ... WHERE used_count < total_limit`) → cấp toàn bộ thưởng → ghi lịch sử → commit → embed. Chống spam nhập sai.
- **Đền bù**: nháp → admin publish → người chơi nhận; archive chuyển sang **kho đền bù cũ** (không xóa). Import dữ liệu cũ phải có chữ ký
  HMAC (`LEGACY_IMPORT_SECRET`), mỗi lô chỉ import một lần; vật phẩm cũ chỉ nhận được sau khi admin xác nhận ánh xạ; bản ghi không xác định
  vào danh sách đối soát, không tự suy đoán; người mới chỉ nhận gói hồi tố.
- **Số lớn**: tiền tệ và tu vi lưu TEXT, xử lý bằng `int` Python (không giới hạn), không dùng float.

## Quản trị

- Slash: `/admin code create|edit|disable|expire|list|stats|export`, `/admin compensation create|publish|archive|reopen|expire|import|history|preview|list|map|reconcile`, `/admin code expire`,
  `/admin emoji report|sync`, `/admin mail`, `/admin backup`, `/admin audit`, `/admin integrity`, `/admin event`.
- Chỉ người trong `ADMIN_IDS` được thay đổi dữ liệu; người có quyền Administrator của máy chủ chỉ được xem. Mọi thao tác ghi `admin_audit_logs`.
- Sao lưu & cài file: `?backupdb`, `?saoluu`, `?khoiphuc`, `?caifile <db|assets|data|update> <link Google Drive>` (hoặc đính kèm), `?khoidonglai`.
- Ngoại tuyến: `python -m tools.admin_cli ...` (backup, integrity, codes, code-stats, export-code, comp-list, comp-publish, audit, outbox).

## Emoji & asset

```bash
python -m tools.gen_assets               # (tùy chọn) vẽ lại toàn bộ emoji/banner pixel từ registry
python -m tools.sync_emoji --report      # kiểm tra file, alias
python -m tools.sync_emoji               # tải lên Application Emoji của bot, ghi ID thật vào emoji_registry
```

Hoặc trong Discord: `/admin emoji sync`. Emoji bị xóa trên Discord sẽ được tải lại ở lần đồng bộ sau; khi chưa có ID, bot dùng Unicode fallback.
Asset do `tools/gen_assets.py` vẽ bằng thuật toán pixel art phong cách Donghua (engine `tools/pixel_engine.py`, hình vẽ `tools/emoji_art.py`; không dùng ảnh bên ngoài). Muốn thay bằng tranh vẽ tay: ghi đè file PNG/GIF
cùng tên trong `assets/emoji/...` (128×128, nền trong suốt, GIF ≤ 256 KB) rồi chạy lại đồng bộ.

## Kiểm thử

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

Xem kết quả và phạm vi trong [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md).

## Nguyên tắc dữ liệu

- Cập nhật bot **không reset** dữ liệu: migration chỉ thêm; giftcode registry dùng `INSERT OR IGNORE` (không ghi đè chỉnh sửa của admin).
- Token chỉ đọc từ `.env`. Tất cả tài nguyên là tiền tệ ảo trong game, không quy đổi tiền thật.
- PvP chỉ diễn ra khi người được thách đấu tự bấm chấp nhận.
