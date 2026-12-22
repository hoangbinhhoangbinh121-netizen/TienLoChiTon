from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover
    from .game import Game


class Service:
    def __init__(self, game: "Game"):
        self.game = game

    @property
    def reg(self):
        return self.game.reg

    @property
    def db(self):
        return self.game.db

    @property
    def cur(self):
        return self.game.currency

    @property
    def inv(self):
        return self.game.inventory

    @property
    def counters(self):
        return self.game.counters

    @property
    def em(self):
        return self.game.emoji
