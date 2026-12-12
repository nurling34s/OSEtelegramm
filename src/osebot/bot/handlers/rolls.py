from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import Settings
from ...db import repo
from .. import actions
from .. import format as fmt
from ..context import NO_CHARACTER, args_of, record, target_character

router = Router()


def _int(token: str) -> int | None:
    try:
        return int(token)
    except ValueError:
        return None


async def _run(
    message: Message,
    session: AsyncSession,
    settings: Settings,
    action,
    *args,
) -> None:
    """Общая обвязка: найти персонажа, выполнить действие, записать в журнал, ответить."""
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    try:
        kind, text = action(char, *args)
    except actions.ActionError as err:
        await message.reply(f"⚠️ {fmt.escape(str(err))}")
        return
    await record(session, message, char.name, kind, text)
    await message.reply(text)


@router.message(Command("roll"))
async def cmd_roll(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    arg = args_of(command.args)
    if not arg:
        await message.reply("Пример: /roll 2d6+3")
        return
    char = await target_character(session, message, settings)
    actor = char.name if char else (message.from_user.full_name if message.from_user else "?")
    try:
        kind, text = actions.free_roll(actor, arg)
    except actions.ActionError as err:
        await message.reply(f"⚠️ {fmt.escape(str(err))}")
        return
    await record(session, message, actor, kind, text)
    await message.reply(text)


@router.message(Command("check"))
async def cmd_check(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    await _run(message, session, settings, actions.check, args_of(command.args))


@router.message(Command("save"))
async def cmd_save(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    tokens = args_of(command.args).lower().split()
    modifier = 0
    if len(tokens) == 2 and (m := _int(tokens[1])) is not None:
        modifier = m
        tokens = tokens[:1]
    kind = tokens[0] if len(tokens) == 1 else ""
    await _run(message, session, settings, actions.save, kind, modifier)


@router.message(Command("attack"))
async def cmd_attack(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    target_ac: int | None = None
    situational = 0
    name_parts: list[str] = []
    for tok in args_of(command.args).split():
        number = _int(tok)
        if number is None:
            name_parts.append(tok)
        elif tok.startswith("+"):
            situational += number
        elif target_ac is None:
            target_ac = number
        else:
            await message.reply("Формат: /attack [оружие] [КД цели] [+бонус]")
            return
    await _run(
        message, session, settings, actions.attack, " ".join(name_parts), target_ac, situational
    )


@router.message(Command("damage"))
async def cmd_damage(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    await _run(message, session, settings, actions.damage, args_of(command.args))


@router.message(Command("doors"))
async def cmd_doors(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _run(message, session, settings, actions.x_in_6, "doors")


@router.message(Command("listen"))
async def cmd_listen(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _run(message, session, settings, actions.x_in_6, "listen")


@router.message(Command("search"))
async def cmd_search(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _run(message, session, settings, actions.x_in_6, "search")


@router.message(Command("log"))
async def cmd_log(message: Message, session: AsyncSession) -> None:
    rows = await repo.recent_rolls(session, message.chat.id)
    if not rows:
        await message.reply("Журнал пуст.")
        return
    lines = []
    for row in reversed(rows):
        first, _, rest = row.text.partition("\n")
        lines.append(f"{row.created_at:%H:%M} {fmt.escape(first)} — {fmt.escape(rest)}")
    await message.reply("<b>Последние броски</b>\n" + "\n".join(lines))
