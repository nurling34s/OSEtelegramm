from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import Settings
from ...rules import checks
from .. import format as fmt
from ..context import args_of, is_gm, record

router = Router()

DENIED = "Эта команда только для мастера."


def _gm(message: Message, settings: Settings) -> bool:
    return bool(message.from_user) and is_gm(settings, message.from_user.id)


@router.message(Command("init"))
async def cmd_init(message: Message, session: AsyncSession, settings: Settings) -> None:
    if not _gm(message, settings):
        await message.reply(DENIED)
        return
    text = fmt.initiative(checks.initiative())
    await record(session, message, "Мастер", "init", text)
    await message.reply(text)


@router.message(Command("morale"))
async def cmd_morale(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    if not _gm(message, settings):
        await message.reply(DENIED)
        return
    arg = args_of(command.args)
    if not arg.isdigit() or not 2 <= int(arg) <= 12:
        await message.reply("Пример: /morale 8 (мораль монстра от 2 до 12)")
        return
    text = fmt.morale(checks.morale(int(arg)))
    await record(session, message, "Мастер", "morale", text)
    await message.reply(text)


@router.message(Command("reaction"))
async def cmd_reaction(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    if not _gm(message, settings):
        await message.reply(DENIED)
        return
    arg = args_of(command.args)
    modifier = 0
    if arg:
        try:
            modifier = int(arg)
        except ValueError:
            await message.reply("Пример: /reaction или /reaction +1 (модификатор от харизмы)")
            return
    text = fmt.reaction(checks.reaction(modifier))
    await record(session, message, "Мастер", "reaction", text)
    await message.reply(text)
