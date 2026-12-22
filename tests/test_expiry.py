"""Lệnh hết hạn: admin cho gói/mã hết hạn; người chơi xem mục đã/sắp hết hạn."""
import pytest

from bot.core import clock
from bot.core.errors import GameError


async def _pkg(game, **kw):
    pid = await game.compensation.create(999, name="Gói thử", kind="bao_tri", template=None,
                                         rewards=[{"type": "currency", "key": "linh_thach", "amount": "100"}], retroactive=True, **kw)
    await game.compensation.publish(999, pid)
    return pid


async def test_admin_expire_package_now_blocks_claim(game, player):
    pid = await _pkg(game)
    await game.compensation.expire(999, pid, 0)
    with pytest.raises(GameError, match="hết hạn"):
        await game.compensation.claim(player, pid)
    ov = await game.compensation.expiry_overview(player)
    assert [p["package_id"] for p in ov["comp_expired"]] == [pid]


async def test_admin_expire_later_shows_soon_then_expired(game, player):
    pid = await _pkg(game, permanent=True)
    await game.compensation.expire(999, pid, 48)
    ov = await game.compensation.expiry_overview(player)
    assert [p["package_id"] for p in ov["comp_soon"]] == [pid] and not ov["comp_expired"]
    clock.advance(49 * 3600)
    ov = await game.compensation.expiry_overview(player)
    assert [p["package_id"] for p in ov["comp_expired"]] == [pid]


async def test_giftcode_expire(game, player):
    await game.giftcodes.create(999, code="HETHAN1", name="t", kind="su_kien",
                                rewards=[{"type": "currency", "key": "linh_thach", "amount": "10"}], status="active")
    await game.giftcodes.expire(999, "hethan 1", 0)
    with pytest.raises(GameError):
        await game.giftcodes.redeem(player, "HETHAN1")


async def test_negative_hours_rejected(game, player):
    pid = await _pkg(game)
    with pytest.raises(GameError):
        await game.compensation.expire(999, pid, -1)
