from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..config import Settings

log = logging.getLogger(__name__)


class AccessMiddleware(BaseMiddleware):
    """Пропускает только разрешённые чаты (и личку мастера), если список задан."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        if not settings.allowed_chat_ids:
            log.warning("ALLOWED_CHAT_IDS не задан: бот отвечает в любых чатах")

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if not isinstance(event, Message) or not self.settings.allowed_chat_ids:
            return await handler(event, data)
        user_id = event.from_user.id if event.from_user else 0
        if event.chat.id in self.settings.allowed_chat_ids or (
            event.chat.type == "private" and user_id in self.settings.gm_ids
        ):
            return await handler(event, data)
        return None


class DbSessionMiddleware(BaseMiddleware):
    """Открывает сессию БД на время обработки сообщения и коммитит при успехе."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        self.sessionmaker = sessionmaker

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        async with self.sessionmaker() as session:
            data["session"] = session
            result = await handler(event, data)
            await session.commit()
            return result
