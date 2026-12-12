"""Игровые действия персонажа. Общий слой для команд бота и Mini App.

Каждая функция возвращает (вид, HTML-текст) или бросает ActionError с понятным сообщением.
"""

from __future__ import annotations

from ..db.models import Character, Weapon
from ..rules import abilities, checks, dice
from . import format as fmt
from .fields import SAVES


class ActionError(Exception):
    """Ошибка для показа пользователю (обычный текст, без HTML)."""


Result = tuple[str, str]


def free_roll(actor: str, expression: str) -> Result:
    try:
        res = dice.roll(expression)
    except dice.DiceError as err:
        raise ActionError(str(err)) from None
    return "roll", fmt.free_roll(actor, res)


def check(char: Character, ability: str) -> Result:
    key = abilities.ABILITY_ALIASES.get(ability.strip().lower())
    if not key:
        raise ActionError("Пример: /check сил (сил инт мдр лов тел хар)")
    attr, label = abilities.ABILITIES[key]
    return "check", fmt.check(char.name, label, checks.ability_check(getattr(char, attr)))


def save(char: Character, kind: str, modifier: int = 0) -> Result:
    found = SAVES.get(kind.strip().lower())
    if not found:
        raise ActionError(
            "Пример: /save death [+N]\nВиды: death wands paralysis breath spells "
            "(смерть палочки паралич дыхание заклинания)"
        )
    attr, label = found
    return "save", fmt.save(char.name, label, checks.saving_throw(getattr(char, attr), modifier))


def pick_weapon(char: Character, name: str) -> Weapon | None:
    """Без названия — первое оружие. Сначала точное совпадение, затем по подстроке."""
    if not name:
        return char.weapons[0] if char.weapons else None
    name = name.lower()
    exact = [w for w in char.weapons if w.name.lower() == name]
    part = [w for w in char.weapons if name in w.name.lower()]
    return (exact or part or [None])[0]


def _weapon_mods(char: Character, weapon: Weapon | None) -> tuple[str, str, int, int]:
    """(название, урон, модификатор атаки, модификатор урона)."""
    strength = abilities.modifier(char.strength)
    if weapon is None:
        return "Кулаки", "1d2", strength, strength
    if weapon.kind == "missile":
        return (
            weapon.name,
            weapon.damage,
            abilities.modifier(char.dexterity) + weapon.bonus,
            weapon.bonus,
        )
    return weapon.name, weapon.damage, strength + weapon.bonus, strength + weapon.bonus


def _resolve_weapon(char: Character, name: str) -> Weapon | None:
    weapon = pick_weapon(char, name)
    if name and weapon is None:
        names = ", ".join(w.name for w in char.weapons) or "нет оружия"
        raise ActionError(f"Нет такого оружия. У персонажа: {names}")
    return weapon


def attack(char: Character, weapon_name: str, target_ac: int | None, situational: int) -> Result:
    weapon = _resolve_weapon(char, weapon_name)
    wname, wdamage, atk_mod, dmg_mod = _weapon_mods(char, weapon)
    atk_mod += situational
    if target_ac is None:
        roll = dice.roll("1d20").rolls[0]
        return "attack", fmt.attack_no_target(char.name, wname, char.thac0, atk_mod, roll)
    res = checks.attack(char.thac0, target_ac, atk_mod)
    damage = dice.roll(wdamage) if res.success else None
    return "attack", fmt.attack(char.name, wname, target_ac, res, damage, dmg_mod)


def damage(char: Character, weapon_name: str) -> Result:
    weapon = _resolve_weapon(char, weapon_name)
    wname, wdamage, _, dmg_mod = _weapon_mods(char, weapon)
    text = f"⚔️ <b>{fmt.escape(char.name)}</b>: {fmt.escape(wname)}\n" + fmt.damage_line(
        dice.roll(wdamage), dmg_mod
    )
    return "damage", text


X_IN_6 = {
    "doors": "выломать дверь",
    "listen": "слушать у двери",
    "search": "искать секретные двери",
}


def x_in_6(char: Character, kind: str) -> Result:
    if kind not in X_IN_6:
        raise ActionError("Неизвестный бросок")
    chance = {
        "doors": abilities.open_doors_chance(char.strength),
        "listen": char.listen_chance,
        "search": char.search_chance,
    }[kind]
    return kind, fmt.xin6(char.name, X_IN_6[kind], checks.x_in_6(chance))
