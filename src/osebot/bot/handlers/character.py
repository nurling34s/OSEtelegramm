from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import Settings
from ...db import repo
from ...rules import dice
from .. import format as fmt
from ..context import NO_CHARACTER, args_of, target_character
from ..fields import FieldError, apply_delta, apply_field, parse_set_args

router = Router()

KINDS = {
    "melee": "melee", "ближний": "melee", "ближнее": "melee", "бл": "melee", "м": "melee",
    "missile": "missile", "дальний": "missile", "дальнее": "missile", "дальн": "missile",
    "д": "missile",
}  # fmt: skip


@router.message(Command("newchar"))
async def cmd_newchar(message: Message, command: CommandObject, session: AsyncSession) -> None:
    if not message.from_user:
        return
    if await repo.get_character(session, message.from_user.id):
        await message.reply("Персонаж уже есть. Чтобы создать нового: /delchar удалить")
        return
    parts = [p.strip() for p in args_of(command.args).split(",")]
    if len(parts) != 3 or not parts[0] or not parts[2].isdigit():
        await message.reply("Формат: /newchar Имя, Класс, Уровень\nПример: /newchar Торин, Воин, 1")
        return
    name, char_class, level = parts[0][:64], parts[1][:64], int(parts[2])
    if not 1 <= level <= 14:
        await message.reply("Уровень должен быть от 1 до 14")
        return
    char = await repo.create_character(session, message.from_user.id, name, char_class, level)
    await message.reply(
        f"Создан персонаж <b>{fmt.escape(char.name)}</b>. Теперь заполните лист, например:\n"
        "<code>/set str 16 int 9 wis 10 dex 12 con 14 cha 8 hp 7 ac 5 thac0 19</code>\n"
        "и спасброски: <code>/set save_death 12 save_wands 13 save_paralysis 14 "
        "save_breath 15 save_spells 16</code>"
    )


@router.message(Command("delchar"))
async def cmd_delchar(message: Message, command: CommandObject, session: AsyncSession) -> None:
    if not message.from_user:
        return
    char = await repo.get_character(session, message.from_user.id)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    if args_of(command.args).lower() != "удалить":
        await message.reply(
            f"Это удалит персонажа «{fmt.escape(char.name)}» безвозвратно. "
            "Подтвердите: /delchar удалить"
        )
        return
    await repo.delete_character(session, char)
    await message.reply("Персонаж удалён.")


@router.message(Command("me"))
async def cmd_me(message: Message, session: AsyncSession, settings: Settings) -> None:
    char = await target_character(session, message, settings)
    await message.reply(fmt.sheet(char) if char else NO_CHARACTER)


@router.message(Command("set"))
async def cmd_set(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    try:
        pairs = parse_set_args(args_of(command.args))
        if not pairs:
            raise FieldError("Пример: /set str 16 dex 12 hp 7")
        done = [apply_field(char, key, value) for key, value in pairs]
    except FieldError as err:
        await message.reply(f"⚠️ {fmt.escape(str(err))}")
        return
    await message.reply("Сохранено:\n" + "\n".join(f"• {fmt.escape(d)}" for d in done))


@router.message(Command("hp"))
async def cmd_hp(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    arg = args_of(command.args)
    if arg:
        try:
            char.hp_cur = apply_delta(char.hp_cur, arg, 0, char.hp_max)
        except FieldError as err:
            await message.reply(f"⚠️ {fmt.escape(str(err))}")
            return
    text = f"❤️ <b>{fmt.escape(char.name)}</b>: {char.hp_cur}/{char.hp_max} ХП"
    if char.hp_cur == 0:
        text += "\n💀 0 ХП — персонаж погиб (или при смерти по правилам стола)"
    await message.reply(text)


async def _counter(
    message: Message,
    command: CommandObject,
    session: AsyncSession,
    settings: Settings,
    attr: str,
    label: str,
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    arg = args_of(command.args)
    if arg:
        try:
            setattr(char, attr, apply_delta(getattr(char, attr), arg, 0, 10_000_000))
        except FieldError as err:
            await message.reply(f"⚠️ {fmt.escape(str(err))}")
            return
    await message.reply(f"<b>{fmt.escape(char.name)}</b>: {label} {getattr(char, attr)}")


@router.message(Command("gold"))
async def cmd_gold(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    await _counter(message, command, session, settings, "gold", "💰 золото:")


@router.message(Command("xp"))
async def cmd_xp(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    await _counter(message, command, session, settings, "xp", "✨ опыт:")


@router.message(Command("weapon"))
async def cmd_weapon(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    arg = args_of(command.args)
    action, _, rest = arg.partition(" ")
    action = action.lower()
    if action in ("add", "добавить"):
        parts = [p.strip() for p in rest.split(",")]
        if len(parts) not in (3, 4) or not parts[0]:
            await message.reply("Формат: /weapon add Название, 1d8, ближний[, +1]")
            return
        kind = KINDS.get(parts[2].lower())
        try:
            expr = dice.parse(parts[1])
            bonus = int(parts[3]) if len(parts) == 4 else 0
        except (dice.DiceError, ValueError):
            await message.reply("⚠️ Урон вида 1d8 или 1d6+1, бонус — целое число")
            return
        if kind is None:
            await message.reply("⚠️ Тип оружия: ближний или дальний")
            return
        await repo.add_weapon(session, char, parts[0][:64], str(expr), kind, bonus)
        await message.reply(f"Добавлено оружие: {fmt.escape(parts[0])}")
    elif action in ("del", "удалить"):
        name = rest.strip().lower()
        found = next((w for w in char.weapons if w.name.lower() == name), None)
        if not found:
            await message.reply("Нет такого оружия. Список: /me")
            return
        await repo.remove_weapon(session, char, found)
        await message.reply(f"Удалено: {fmt.escape(found.name)}")
    else:
        await message.reply(
            "/weapon add Название, 1d8, ближний[, +1]\n/weapon del Название\nСписок виден в /me"
        )
