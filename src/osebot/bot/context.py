"""Общие помощники хендлеров: кто действует, чей персонаж, запись в журнал."""

from __future__ import annotations

import re

from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import Settings
from ..db import repo
from ..db.models import Character

_TAG = re.compile(r"<[^>]+>")


def plain(text: str) -> str:
    return _TAG.sub("", text)


def is_gm(settings: Settings, user_id: int) -> bool:
    return user_id in settings.gm_ids


async def target_character(
    session: AsyncSession, message: Message, settings: Settings
) -> Character | None:
    """Свой персонаж. Мастер ответом на сообщение игрока действует за его персонажа."""
    user = message.from_user
    if user is None:
        return None
    if is_gm(settings, user.id):
        replied = message.reply_to_message
        other = replied.from_user if replied else None
        if other and not other.is_bot and other.id != user.id:
            char = await repo.get_character(session, other.id)
            if char:
                return char
    return await repo.get_character(session, user.id)


NO_CHARACTER = "У вас ещё нет персонажа. Создайте: /newchar Имя, Класс, Уровень"


async def record(session: AsyncSession, message: Message, actor: str, kind: str, text: str) -> None:
    user_id = message.from_user.id if message.from_user else 0
    await repo.log_roll(session, message.chat.id, user_id, actor, kind, plain(text))


def args_of(command_args: str | None) -> str:
    return (command_args or "").strip()
