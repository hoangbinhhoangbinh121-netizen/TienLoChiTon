"""Sao lưu / khôi phục database, cài file từ link (Google Drive…) / đính kèm, ghi đè assets / data / code có kiểm tra."""
from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from aiohttp import web
from PIL import Image, ImageDraw

from bot.core import installer
from bot.core.errors import GameError
from tests.conftest import ROOT, new_player


@pytest.fixture
def sandbox(game, tmp_path):
    """Bản sao thư mục bot (manifest, vài emoji/banner, data) để kiểm thử ghi đè mà không đụng file thật."""
    root = tmp_path / "botroot"
    (root / "assets" / "emoji").mkdir(parents=True)
    shutil.copy(ROOT / "assets" / "emoji_manifest.json", root / "assets" / "emoji_manifest.json")
    mf = json.loads((ROOT / "assets" / "emoji_manifest.json").read_text(encoding="utf-8"))
    png = next(m for m in mf["icons"].values() if not m.get("animated"))
    gif = next(m for m in mf["icons"].values() if m.get("animated"))
    for m in (png, gif):
        (root / "assets" / m["file"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "assets" / m["file"], root / "assets" / m["file"])
    (root / "assets" / "banners").mkdir(parents=True)
    shutil.copy(ROOT / "assets" / "banners" / "realm_00.png", root / "assets" / "banners" / "realm_00.png")
    shutil.copytree(ROOT / "data", root / "data")
    (root / "bot").mkdir()
    (root / "bot" / "main.py").write_text("print('old')\n")
    (root / ".env").write_text("DISCORD_TOKEN=secret\n")
    game.backups.root = root
    return {"root": root, "png": png["file"], "gif": gif["file"]}


def make_zip(path: Path, files: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in files.items():
            zf.writestr(name, data)
    return path


def png_bytes(size=(128, 128), transparent=True, color=(200, 40, 40, 255)) -> bytes:
    im = Image.new("RGBA", size, (0, 0, 0, 0) if transparent else (10, 10, 10, 255))
    w, h = size
    ImageDraw.Draw(im).rectangle([w // 4, h // 4, w * 3 // 4, h * 3 // 4], fill=color)
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


class FakeAttachment:
    def __init__(self, path: Path):
        self.path, self.filename, self.size = path, path.name, path.stat().st_size

    async def save(self, dest):
        shutil.copy(self.path, dest)


# ====================================================================== sao lưu & khôi phục
async def test_backup_list_and_inspect(game, player):
    p = await game.backups.create("manual", 999)
    rows = game.backups.list()
    assert rows[0]["name"] == p.name and rows[0]["kind"] == "manual"
    info = installer.inspect_db(p)
    assert info["players"] == 1 and info["migrations"]
    audit = await game.db.fetchval("SELECT COUNT(*) FROM admin_audit_logs WHERE action='backup.create'")
    assert audit == 1


async def test_restore_replaces_state_and_keeps_pre_restore(game, player):
    snap = await game.backups.create("manual")
    await new_player(game, 2, name="Bach Van")
    assert await game.db.fetchval("SELECT COUNT(*) FROM players") == 2
    res = await game.backups.restore_backup(snap.name, 999)
    assert res["players"] == 1
    assert await game.db.fetchval("SELECT COUNT(*) FROM players") == 1
    pre = game.backups.get(res["backup"])
    assert installer.inspect_db(pre)["players"] == 2  # bản trước khôi phục giữ được người chơi thứ 2
    # bot vẫn ghi được sau khi khôi phục
    await new_player(game, 3, name="Tieu Dao")
    assert await game.db.fetchval("SELECT COUNT(*) FROM players") == 2
    assert not await game.db.integrity_check()


async def test_restore_rejects_bad_file(game, tmp_path, player):
    bad = tmp_path / "x.db"
    bad.write_bytes(b"not a db" * 300)
    with pytest.raises(GameError):
        await game.backups.prepare("db", bad)
    other = tmp_path / "other.db"
    import sqlite3
    con = sqlite3.connect(other)
    con.execute("CREATE TABLE foo(x)")
    con.executemany("INSERT INTO foo VALUES (?)", [(i,) for i in range(200)])
    con.commit()
    con.close()
    with pytest.raises(GameError, match="không phải của Thái Sơ"):
        await game.backups.prepare("db", other)
    with pytest.raises(GameError):
        game.backups.get("../../etc/passwd")


async def test_install_db_from_zipped_attachment(game, player, tmp_path):
    snap = await game.backups.create("manual")
    await new_player(game, 2, name="Bach Van")
    z = make_zip(tmp_path / "up.zip", {"thaiso.db": snap.read_bytes()})
    src = await game.backups.fetch(attachment=FakeAttachment(z))
    plan = await game.backups.prepare("db", src)
    assert plan.info["players"] == 1
    res = await game.backups.apply(plan, 999)
    assert res["players"] == 1
    assert await game.db.fetchval("SELECT COUNT(*) FROM admin_audit_logs WHERE action='install.db'") == 1


def test_prune_keeps_latest(game, tmp_path):
    d = Path(game.config.backup_dir)
    d.mkdir(parents=True, exist_ok=True)
    import os
    for i in range(5):
        f = d / f"thaiso_auto_2026010{i}_000000.db"
        f.write_bytes(b"x")
        os.utime(f, (1_700_000_000 + i, 1_700_000_000 + i))
    (d / "thaiso_manual.db").write_bytes(b"x")
    assert game.backups.prune(2) == 3
    names = {r["name"] for r in game.backups.list()}
    assert "thaiso_auto_20260104_000000.db" in names and "thaiso_auto_20260100_000000.db" not in names
    assert "thaiso_manual.db" in names  # bản thủ công không bị xóa tự động


# ====================================================================== ghi đè assets / data / code
async def test_install_assets_checks_each_file(game, sandbox, tmp_path):
    root = sandbox["root"]
    z = make_zip(tmp_path / "art.zip", {
        f"thaiso_art_kit/assets/{sandbox['png']}": png_bytes(),                     # hợp lệ
        "thaiso_art_kit/assets/emoji/ui/khong_co.png": png_bytes(),                 # tên lạ
        f"assets/{sandbox['gif']}": png_bytes(),                                     # GIF bị thay bằng PNG
        "assets/banners/realm_00.png": png_bytes((1280, 720), transparent=False),    # banner 16:9 hợp lệ
        "DANH_SACH.md": b"ghi chu",
    })
    plan = await game.backups.prepare("assets", z)
    targets = {d.relative_to(root).as_posix() for _, d in plan.files}
    assert targets == {f"assets/{sandbox['png']}", "assets/banners/realm_00.png"}
    assert len(plan.rejected) == 2
    old = (root / "assets" / sandbox["png"]).read_bytes()
    res = await game.backups.apply(plan, 999)
    assert res["written"] == 2 and (root / "assets" / sandbox["png"]).read_bytes() == png_bytes()
    with zipfile.ZipFile(Path(game.config.backup_dir) / res["backup"]) as zf:
        assert zf.read(f"assets/{sandbox['png']}") == old  # ảnh cũ được lưu lại


async def test_install_assets_rejects_bad_specs(game, sandbox, tmp_path):
    z = make_zip(tmp_path / "bad.zip", {
        f"assets/{sandbox['png']}": png_bytes((64, 64)),
        "assets/banners/realm_00.png": png_bytes((500, 500)),
    })
    plan = await game.backups.prepare("assets", z)
    assert not plan.files and len(plan.rejected) == 2
    z2 = make_zip(tmp_path / "opaque.zip", {f"assets/{sandbox['png']}": png_bytes(transparent=False)})
    plan2 = await game.backups.prepare("assets", z2)
    assert "trong suốt" in plan2.rejected[0]


async def test_zip_slip_blocked(game, sandbox, tmp_path):
    z = make_zip(tmp_path / "evil.zip", {"../../evil.py": b"x"})
    with pytest.raises(GameError, match="không an toàn"):
        await game.backups.prepare("assets", z)


async def test_install_data_validates_registry(game, sandbox, tmp_path):
    root = sandbox["root"]
    realms = json.loads((root / "data" / "realms.json").read_text(encoding="utf-8"))
    # dữ liệu phá vỡ quy tắc (mất cảnh giới) → từ chối toàn bộ
    broken = realms[:10]
    with pytest.raises(GameError, match="không hợp lệ|không nạp"):
        await game.backups.prepare("data", make_zip(tmp_path / "d1.zip", {"data/realms.json": json.dumps(broken).encode()}))
    # JSON lỗi + file lạ → bị từ chối, không ghi gì
    plan = await game.backups.prepare("data", make_zip(tmp_path / "d2.zip", {"data/realms.json": b"{oops", "data/new.json": b"{}"}))
    assert not plan.files and len(plan.rejected) == 2
    # chỉnh hợp lệ (đổi mô tả) → ghi, cần khởi động lại
    good = json.loads(json.dumps(realms))
    good[0]["description"] = "Mô tả mới"
    f = tmp_path / "realms.json"
    f.write_text(json.dumps(good, ensure_ascii=False), encoding="utf-8")
    plan = await game.backups.prepare("data", f)
    assert len(plan.files) == 1 and plan.needs_restart
    res = await game.backups.apply(plan, 999)
    assert json.loads((root / "data" / "realms.json").read_text(encoding="utf-8"))[0]["description"] == "Mô tả mới"
    assert res["needs_restart"]


async def test_install_update_keeps_env_and_db(game, sandbox, tmp_path):
    root = sandbox["root"]
    with pytest.raises(GameError, match="bot/main.py"):
        await game.backups.prepare("update", make_zip(tmp_path / "u0.zip", {"README.md": b"x"}))
    z = make_zip(tmp_path / "u.zip", {
        "thaiso/bot/main.py": b"print('new')\n",
        "thaiso/.env": b"DISCORD_TOKEN=hacked\n",
        "thaiso/thaiso.db": b"x",
        "thaiso/backups/a.db": b"x",
        "thaiso/requirements.txt": b"discord.py\n",
    })
    plan = await game.backups.prepare("update", z)
    targets = {d.relative_to(root).as_posix() for _, d in plan.files}
    assert targets == {"bot/main.py", "requirements.txt"}
    res = await game.backups.apply(plan, 999)
    assert (root / "bot" / "main.py").read_text() == "print('new')\n"
    assert (root / ".env").read_text() == "DISCORD_TOKEN=secret\n"
    assert res["needs_restart"] and res["requirements_changed"]


# ====================================================================== link Google Drive & tải về
def test_drive_links():
    fid = "1AbCdEfGhIjKlMnOpQrStUv"
    for url in (f"https://drive.google.com/file/d/{fid}/view?usp=sharing", f"https://drive.google.com/open?id={fid}",
                f"https://drive.google.com/uc?id={fid}&export=download", f"https://docs.google.com/uc?export=download&id={fid}"):
        assert installer.drive_file_id(url) == fid
        assert installer.direct_url(url) == f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"
    with pytest.raises(GameError, match="thư mục"):
        installer.direct_url("https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn")
    assert installer.direct_url("https://www.dropbox.com/s/x/a.zip?dl=0").endswith("dl=1")
    assert installer.direct_url("https://github.com/u/r/blob/main/a.zip") == "https://raw.githubusercontent.com/u/r/main/a.zip"
    with pytest.raises(GameError):
        installer.direct_url("ftp://x")


@pytest.fixture
async def file_server(tmp_path):
    payload = b"PK-test-" * 1000
    confirm_hits = []

    async def file_(request):
        return web.Response(body=payload, headers={"Content-Disposition": 'attachment; filename="thaiso_art.zip"',
                                                   "Content-Type": "application/zip"})

    async def html(request):
        return web.Response(text="<html>Sign in</html>", content_type="text/html")

    async def confirm(request):
        if request.query.get("confirm") == "yes":
            confirm_hits.append(1)
            return await file_(request)
        return web.Response(text='<form id="d" action="/download?x=1" method="get"><input type="hidden" name="confirm" value="yes"></form>',
                            content_type="text/html")

    async def private(request):
        return web.Response(status=403)

    app = web.Application()
    app.add_routes([web.get("/f", file_), web.get("/html", html), web.get("/confirm", confirm), web.get("/download", confirm), web.get("/private", private)])
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    yield {"base": f"http://127.0.0.1:{port}", "payload": payload, "confirm_hits": confirm_hits}
    await runner.cleanup()


async def test_download(file_server, tmp_path):
    base = file_server["base"]
    p = await installer.download(f"{base}/f", tmp_path / "dl")
    assert p.name == "thaiso_art.zip" and p.read_bytes() == file_server["payload"]
    p2 = await installer.download(f"{base}/confirm", tmp_path / "dl2")  # trang xác nhận kiểu Drive
    assert p2.read_bytes() == file_server["payload"] and file_server["confirm_hits"]
    with pytest.raises(GameError, match="trang web"):
        await installer.download(f"{base}/html", tmp_path / "dl3")
    with pytest.raises(GameError, match="Bất kỳ ai"):
        await installer.download(f"{base}/private", tmp_path / "dl4")
    with pytest.raises(GameError, match="quá lớn"):
        await installer.download(f"{base}/f", tmp_path / "dl5", max_bytes=100)


async def test_concurrent_install_is_serialized(game, player):
    snap = await game.backups.create("manual")
    plan = await game.backups.prepare("db", snap)
    async with game.backups._lock:
        with pytest.raises(GameError, match="thao tác cài đặt khác"):
            await game.backups.apply(plan, 999)
