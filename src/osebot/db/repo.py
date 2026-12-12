"""Доступ к данным: персонажи, оружие, журнал бросков."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Character, RollLog, Weapon


async def get_character(session: AsyncSession, owner_id: int) -> Character | None:
    return await session.scalar(select(Character).where(Character.owner_id == owner_id))


async def create_character(
    session: AsyncSession, owner_id: int, name: str, char_class: str, level: int
) -> Character:
    char = Character(owner_id=owner_id, name=name, char_class=char_class, level=level)
    session.add(char)
    await session.flush()
    return char


async def delete_character(session: AsyncSession, char: Character) -> None:
    await session.delete(char)


async def add_weapon(
    session: AsyncSession, char: Character, name: str, damage: str, kind: str, bonus: int
) -> Weapon:
    weapon = Weapon(character_id=char.id, name=name, damage=damage, kind=kind, bonus=bonus)
    session.add(weapon)
    await session.flush()
    await session.refresh(char, ["weapons"])
    return weapon


async def remove_weapon(session: AsyncSession, char: Character, weapon: Weapon) -> None:
    await session.delete(weapon)
    await session.flush()
    await session.refresh(char, ["weapons"])


async def log_roll(
    session: AsyncSession, chat_id: int, user_id: int, actor: str, kind: str, text: str
) -> None:
    session.add(RollLog(chat_id=chat_id, user_id=user_id, actor=actor, kind=kind, text=text))


async def recent_rolls(session: AsyncSession, chat_id: int, limit: int = 10) -> list[RollLog]:
    rows = await session.scalars(
        select(RollLog).where(RollLog.chat_id == chat_id).order_by(RollLog.id.desc()).limit(limit)
    )
    return list(rows)
