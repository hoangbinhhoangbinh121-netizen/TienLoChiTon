"""Sổ đăng ký màn hình: key menu → hàm dựng Screen. Các module UI tự đăng ký bằng @screen."""
from __future__ import annotations

from typing import Awaitable, Callable

SCREENS: dict[str, Callable[..., Awaitable]] = {}


def screen(key: str):
    def deco(fn):
        SCREENS[key] = fn
        return fn
    return deco


def load_all() -> None:
    """Import mọi module UI để các @screen được đăng ký."""
    from . import cultivation, gear, odds, rewards, screens, social, vandao, world  # noqa: F401
