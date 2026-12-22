"""Fixture dùng chung: mỗi test một database SQLite tạm, đồng hồ trò chơi được reset."""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.core import clock  # noqa: E402
from bot.core.config import Config  # noqa: E402
from bot.services.game import Game  # noqa: E402


def make_config(tmp_path: Path, name: str = "test.db") -> Config:
    c = Config()
    c.db_path = str(tmp_path / name)
    c.backup_dir = str(tmp_path / "backups")
    c.admin_ids = {999}
    c.legacy_import_secret = "test-secret"
    return c


@pytest.fixture(autouse=True)
def _reset_clock():
    clock.reset()
    yield
    clock.reset()


@pytest.fixture
def config(tmp_path):
    return make_config(tmp_path)


@pytest.fixture
async def game(config):
    g = Game(config)
    await g.start()
    yield g
    await g.stop()


async def new_player(game: Game, pid: int = 1, name: str = "Lam Phong", origin: str = "pham_nhan",
                     region: str = "thanh_van_tran", orientation: str = "kiem_tu", seed: int = 1) -> dict:
    return await game.players.create(pid, name, origin, region, orientation, rng=random.Random(seed))


@pytest.fixture
async def player(game):
    await new_player(game, 1)
    await game.bus.dispatch_pending()
    return 1
