"""Характеристики и их модификаторы по OSE Classic Fantasy."""

from __future__ import annotations

# Ключ -> (название поля модели, сокращение для вывода)
ABILITIES: dict[str, tuple[str, str]] = {
    "str": ("strength", "СИЛ"),
    "int": ("intelligence", "ИНТ"),
    "wis": ("wisdom", "МДР"),
    "dex": ("dexterity", "ЛОВ"),
    "con": ("constitution", "ТЕЛ"),
    "cha": ("charisma", "ХАР"),
}

# Русские сокращения и латинские варианты, которые принимает бот.
ABILITY_ALIASES: dict[str, str] = {
    "сил": "str", "str": "str",
    "инт": "int", "int": "int",
    "мдр": "wis", "мудр": "wis", "wis": "wis",
    "лов": "dex", "dex": "dex",
    "тел": "con", "con": "con",
    "хар": "cha", "cha": "cha",
}  # fmt: skip


def modifier(score: int) -> int:
    """Основная таблица OSE: СИЛ (ближний бой, урон), ЛОВ (стрельба, КД)."""
    if score <= 3:
        return -3
    if score <= 5:
        return -2
    if score <= 8:
        return -1
    if score <= 12:
        return 0
    if score <= 15:
        return 1
    if score <= 17:
        return 2
    return 3


def small_modifier(score: int) -> int:
    """Короткая таблица OSE: реакция от ХАР, очки здоровья от ТЕЛ."""
    if score <= 3:
        return -2
    if score <= 8:
        return -1
    if score <= 12:
        return 0
    if score <= 17:
        return 1
    return 2


def open_doors_chance(strength: int) -> int:
    """Шанс выломать дверь: X из 6 по силе."""
    if strength <= 8:
        return 1
    if strength <= 12:
        return 2
    if strength <= 15:
        return 3
    if strength <= 17:
        return 4
    return 5
