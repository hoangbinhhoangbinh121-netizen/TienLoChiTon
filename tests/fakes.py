"""Interaction/User giả lập để kiểm thử View, Button, Select, Modal mà không cần kết nối Discord."""
from __future__ import annotations

import discord


class FakeUser:
    def __init__(self, uid: int, admin: bool = False):
        self.id = uid
        self.name = f"user{uid}"
        self.display_name = self.name
        self.mention = f"<@{uid}>"
        self.bot = False
        self.guild_permissions = discord.Permissions(administrator=admin)

    def __eq__(self, o):
        return getattr(o, "id", None) == self.id

    def __hash__(self):
        return hash(self.id)


class FakeResponse:
    def __init__(self, inter):
        self.inter = inter
        self.sent: list[dict] = []
        self._done = False

    def is_done(self):
        return self._done

    async def send_message(self, content=None, **kw):
        self._done = True
        self.sent.append({"content": content, **kw})

    async def edit_message(self, **kw):
        self._done = True
        self.sent.append({"edit": True, **kw})
        self.inter.last_edit = kw

    async def defer(self, **kw):
        self._done = True

    async def send_modal(self, modal):
        self._done = True
        self.sent.append({"modal": modal})
        self.inter.modal = modal


class FakeMessage:
    def __init__(self):
        self.edits = []
        self.id = 1

    async def edit(self, **kw):
        self.edits.append(kw)
        return self

    async def delete(self):
        self.deleted = True


class FakeFollowup:
    def __init__(self, inter):
        self.inter = inter
        self.sent = []

    async def send(self, content=None, **kw):
        self.sent.append({"content": content, **kw})
        return FakeMessage()


class FakeGuild:
    def __init__(self, gid=1):
        self.id = gid
        self.name = "Test Guild"


class FakeInteraction:
    def __init__(self, game, user_id: int = 1, guild_id: int | None = 1, admin: bool = False):
        self.user = FakeUser(user_id, admin)
        self.guild = FakeGuild(guild_id) if guild_id else None
        self.guild_id = guild_id
        self.channel = None
        self.message = FakeMessage()
        self.response = FakeResponse(self)
        self.followup = FakeFollowup(self)
        self.client = type("C", (), {"game": game})()
        self.modal = None
        self.last_edit = None
        self.data = {}

    async def edit_original_response(self, **kw):
        self.last_edit = kw
        return self.message

    async def original_response(self):
        return self.message
