from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ...config import Settings
from ...db import repo
from ...db.models import Character, Weapon
from ...rules import abilities, checks, dice
from .. import format as fmt
from ..context import NO_CHARACTER, args_of, record, target_character
from ..fields import SAVES

router = Router()


def _int(token: str) -> int | None:
    try:
        return int(token)
    except ValueError:
        return None


@router.message(Command("roll"))
async def cmd_roll(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    arg = args_of(command.args)
    if not arg:
        await message.reply("Пример: /roll 2d6+3")
        return
    try:
        result = dice.roll(arg)
    except dice.DiceError as err:
        await message.reply(f"⚠️ {fmt.escape(str(err))}")
        return
    char = await target_character(session, message, settings)
    actor = char.name if char else (message.from_user.full_name if message.from_user else "?")
    text = fmt.free_roll(actor, result)
    await record(session, message, actor, "roll", text)
    await message.reply(text)


@router.message(Command("check"))
async def cmd_check(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    key = abilities.ABILITY_ALIASES.get(args_of(command.args).lower())
    if not key:
        await message.reply("Пример: /check сил (сил инт мдр лов тел хар)")
        return
    attr, label = abilities.ABILITIES[key]
    text = fmt.check(char.name, label, checks.ability_check(getattr(char, attr)))
    await record(session, message, char.name, "check", text)
    await message.reply(text)


@router.message(Command("save"))
async def cmd_save(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    tokens = args_of(command.args).lower().split()
    modifier = 0
    if len(tokens) == 2 and (m := _int(tokens[1])) is not None:
        modifier = m
        tokens = tokens[:1]
    save = SAVES.get(tokens[0]) if len(tokens) == 1 else None
    if not save:
        await message.reply(
            "Пример: /save death [+N]\nВиды: death wands paralysis breath spells "
            "(смерть палочки паралич дыхание заклинания)"
        )
        return
    attr, label = save
    text = fmt.save(char.name, label, checks.saving_throw(getattr(char, attr), modifier))
    await record(session, message, char.name, "save", text)
    await message.reply(text)


def _pick_weapon(char: Character, name: str) -> Weapon | None:
    if not name:
        return char.weapons[0] if char.weapons else None
    name = name.lower()
    exact = [w for w in char.weapons if w.name.lower() == name]
    part = [w for w in char.weapons if name in w.name.lower()]
    return (exact or part or [None])[0]


def _weapon_mods(char: Character, weapon: Weapon | None) -> tuple[str, str, int, int]:
    """(название, урон, модификатор атаки, модификатор урона)."""
    if weapon is None:
        return "Кулаки", "1d2", abilities.modifier(char.strength), abilities.modifier(char.strength)
    if weapon.kind == "missile":
        return (
            weapon.name,
            weapon.damage,
            abilities.modifier(char.dexterity) + weapon.bonus,
            weapon.bonus,
        )
    strength = abilities.modifier(char.strength)
    return weapon.name, weapon.damage, strength + weapon.bonus, strength + weapon.bonus


@router.message(Command("attack"))
async def cmd_attack(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    tokens = args_of(command.args).split()
    target_ac: int | None = None
    situational = 0
    name_parts: list[str] = []
    for tok in tokens:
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
    weapon = _pick_weapon(char, " ".join(name_parts))
    if name_parts and weapon is None:
        names = ", ".join(w.name for w in char.weapons) or "нет оружия"
        await message.reply(f"Нет такого оружия. У персонажа: {fmt.escape(names)}")
        return
    wname, wdamage, atk_mod, dmg_mod = _weapon_mods(char, weapon)
    atk_mod += situational

    if target_ac is None:
        roll = dice.roll("1d20").rolls[0]
        text = fmt.attack_no_target(char.name, wname, char.thac0, atk_mod, roll)
    else:
        res = checks.attack(char.thac0, target_ac, atk_mod)
        damage = dice.roll(wdamage) if res.success else None
        text = fmt.attack(char.name, wname, target_ac, res, damage, dmg_mod)
    await record(session, message, char.name, "attack", text)
    await message.reply(text)


@router.message(Command("damage"))
async def cmd_damage(
    message: Message, command: CommandObject, session: AsyncSession, settings: Settings
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    name = args_of(command.args)
    weapon = _pick_weapon(char, name)
    if name and weapon is None:
        await message.reply("Нет такого оружия. Список: /me")
        return
    wname, wdamage, _, dmg_mod = _weapon_mods(char, weapon)
    text = f"⚔️ <b>{fmt.escape(char.name)}</b>: {fmt.escape(wname)}\n" + fmt.damage_line(
        dice.roll(wdamage), dmg_mod
    )
    await record(session, message, char.name, "damage", text)
    await message.reply(text)


async def _x_in_6(
    message: Message, session: AsyncSession, settings: Settings, label: str, kind: str
) -> None:
    char = await target_character(session, message, settings)
    if not char:
        await message.reply(NO_CHARACTER)
        return
    chance = {
        "doors": abilities.open_doors_chance(char.strength),
        "listen": char.listen_chance,
        "search": char.search_chance,
    }[kind]
    text = fmt.xin6(char.name, label, checks.x_in_6(chance))
    await record(session, message, char.name, kind, text)
    await message.reply(text)


@router.message(Command("doors"))
async def cmd_doors(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _x_in_6(message, session, settings, "выломать дверь", "doors")


@router.message(Command("listen"))
async def cmd_listen(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _x_in_6(message, session, settings, "слушать у двери", "listen")


@router.message(Command("search"))
async def cmd_search(message: Message, session: AsyncSession, settings: Settings) -> None:
    await _x_in_6(message, session, settings, "искать секретные двери", "search")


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
