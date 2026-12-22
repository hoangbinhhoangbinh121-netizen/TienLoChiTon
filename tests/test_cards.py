"""Thẻ ảnh giao diện: render được cho mọi cảnh giới, đúng kích thước, gắn đúng vào embed."""
from PIL import Image

from bot.ui import cards
from bot.ui.common import Screen, embed


async def test_cards_render_all_realms(game, player):
    for idx in range(36):
        async with game.db.tx() as tx:
            await tx.execute("UPDATE player_realms SET realm_idx=?, sub_stage=0 WHERE player_id=?", (idx, player))
        ctx = await game.players.load(player)
        for f in (cards.cultivation_card(game, ctx), cards.profile_card(game, ctx),
                  cards.breakthrough_card(game, ctx, await game.realms.preview(player))):
            im = Image.open(f.fp)
            assert im.size == (cards.W, cards.H)


async def test_card_with_result_and_attach(game, player):
    res = await game.cultivation.cultivate(player)
    ctx = await game.players.load(player)
    f = cards.cultivation_card(game, ctx, res)
    scr = cards.attach_card(Screen(embed(game, "t"), None), f)
    assert scr.embed.image.url == "attachment://tuluyen.png" and scr.files == [f]
    off = cards.attach_card(Screen(embed(game, "t"), None), cards.cultivation_card(game, ctx), {"banners": False})
    assert off.files == [] and not off.embed.image
