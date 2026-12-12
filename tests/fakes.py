from __future__ import annotations

from datetime import UTC, datetime

from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message


class FakeSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[str] = []

    async def make_request(self, bot, method: TelegramMethod, timeout=None):
        assert isinstance(method, SendMessage)
        self.sent.append(method.text)
        return Message(
            message_id=1, date=datetime.now(UTC), chat=Chat(id=method.chat_id, type="supergroup"),
            text=method.text,
        )  # fmt: skip

    async def stream_content(self, *a, **kw):  # pragma: no cover
        raise NotImplementedError

    async def close(self) -> None:
        pass
