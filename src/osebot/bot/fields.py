"""Редактируемые поля листа: ключи команды /set и разбор значений."""

from __future__ import annotations

from ..db.models import Character
from ..rules.abilities import ABILITIES, ABILITY_ALIASES

# Ключ -> (поле модели, подпись)
INT_FIELDS: dict[str, tuple[str, str]] = {
    "level": ("level", "Уровень"),
    "уровень": ("level", "Уровень"),
    "xp": ("xp", "Опыт"),
    "опыт": ("xp", "Опыт"),
    "gold": ("gold", "Золото"),
    "золото": ("gold", "Золото"),
    "ac": ("ac", "КД"),
    "кд": ("ac", "КД"),
    "thac0": ("thac0", "THAC0"),
    "save_death": ("save_death", "Спасбросок: смерть"),
    "save_wands": ("save_wands", "Спасбросок: палочки"),
    "save_paralysis": ("save_paralysis", "Спасбросок: паралич"),
    "save_breath": ("save_breath", "Спасбросок: дыхание"),
    "save_spells": ("save_spells", "Спасбросок: заклинания"),
    "listen": ("listen_chance", "Слух (X из 6)"),
    "слух": ("listen_chance", "Слух (X из 6)"),
    "search": ("search_chance", "Поиск (X из 6)"),
    "поиск": ("search_chance", "Поиск (X из 6)"),
}
TEXT_FIELDS: dict[str, tuple[str, str]] = {
    "name": ("name", "Имя"),
    "имя": ("name", "Имя"),
    "class": ("char_class", "Класс"),
    "класс": ("char_class", "Класс"),
}

SAVES: dict[str, tuple[str, str]] = {
    "death": ("save_death", "от смерти и яда"),
    "wands": ("save_wands", "от палочек"),
    "paralysis": ("save_paralysis", "от паралича и окаменения"),
    "breath": ("save_breath", "от дыхания"),
    "spells": ("save_spells", "от заклинаний и посохов"),
    "смерть": ("save_death", "от смерти и яда"),
    "палочки": ("save_wands", "от палочек"),
    "паралич": ("save_paralysis", "от паралича и окаменения"),
    "дыхание": ("save_breath", "от дыхания"),
    "заклинания": ("save_spells", "от заклинаний и посохов"),
}


KINDS = {
    "melee": "melee", "ближний": "melee", "ближнее": "melee", "бл": "melee", "м": "melee",
    "missile": "missile", "дальний": "missile", "дальнее": "missile", "дальн": "missile",
    "д": "missile",
}  # fmt: skip


class FieldError(ValueError):
    pass


def apply_field(char: Character, key: str, value: str) -> str:
    """Меняет поле листа. Возвращает строку для подтверждения."""
    key = key.lower().strip()
    value = value.strip()
    if not value:
        raise FieldError("Не указано значение")

    if key in ABILITY_ALIASES:
        attr, label = ABILITIES[ABILITY_ALIASES[key]]
        number = _to_int(value, 1, 30)
        setattr(char, attr, number)
        return f"{label} = {number}"

    if key in ("hp", "хп"):
        number = _to_int(value, 1, 9999)
        char.hp_max = char.hp_cur = number
        return f"ХП = {number}/{number}"
    if key in ("hpmax", "хпмакс"):
        number = _to_int(value, 1, 9999)
        was_full = char.hp_cur >= char.hp_max
        char.hp_max = number
        char.hp_cur = number if was_full else min(char.hp_cur, number)
        return f"Максимум ХП = {number}"

    if key in INT_FIELDS:
        attr, label = INT_FIELDS[key]
        low, high = (-20, 40) if attr in ("ac", "thac0") else (0, 10_000_000)
        if attr.endswith("_chance"):
            low, high = 0, 6
        if attr.startswith("save_"):
            low, high = 1, 30
        number = _to_int(value, low, high)
        setattr(char, attr, number)
        return f"{label} = {number}"

    if key in TEXT_FIELDS:
        attr, label = TEXT_FIELDS[key]
        if len(value) > 64:
            raise FieldError("Слишком длинное значение (максимум 64 символа)")
        setattr(char, attr, value)
        return f"{label} = {value}"

    raise FieldError(f"Неизвестное поле «{key}». Список: /help")


def _to_int(value: str, low: int, high: int) -> int:
    try:
        number = int(value)
    except ValueError:
        raise FieldError(f"«{value}» — не число") from None
    if not low <= number <= high:
        raise FieldError(f"Значение должно быть от {low} до {high}")
    return number


def parse_set_args(args: str) -> list[tuple[str, str]]:
    """«str 16 dex 12 имя Торин Железный» -> [(str,16), (dex,12), (имя, Торин Железный)]."""
    tokens = args.split()
    pairs: list[tuple[str, str]] = []
    i = 0
    while i < len(tokens):
        key = tokens[i].lower()
        if key in TEXT_FIELDS:
            value = " ".join(tokens[i + 1 :])
            if not value:
                raise FieldError(f"Не указано значение для «{key}»")
            pairs.append((key, value))
            break
        if i + 1 >= len(tokens):
            raise FieldError(f"Не указано значение для «{key}»")
        pairs.append((key, tokens[i + 1]))
        i += 2
    return pairs


def apply_delta(current: int, arg: str, low: int, high: int) -> int:
    """«+5» прибавить, «-3» вычесть, «=10» установить."""
    arg = arg.strip()
    if arg.startswith("="):
        number = _to_int(arg[1:], low, high)
        return number
    if arg[:1] in "+-" and arg[1:].isdigit():
        return max(low, min(high, current + int(arg)))
    raise FieldError("Формат: +5 (прибавить), -3 (вычесть) или =10 (установить)")
