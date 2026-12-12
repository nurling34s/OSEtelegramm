"""Разбор и бросок кубиков вида ``2d6+3``."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

MAX_DICE = 100
MAX_SIDES = 1000

_EXPR = re.compile(r"^\s*(\d*)\s*[dDкК]\s*(\d+)\s*(?:([+-])\s*(\d+))?\s*$")

# Один общий источник случайности. SystemRandom — честный ОС-генератор.
default_rng = random.SystemRandom()


class DiceError(ValueError):
    """Некорректное выражение с кубиками."""


@dataclass(frozen=True)
class DiceExpr:
    count: int
    sides: int
    modifier: int = 0

    def __str__(self) -> str:
        text = f"{self.count}d{self.sides}"
        if self.modifier:
            text += f"{self.modifier:+d}"
        return text


@dataclass(frozen=True)
class RollResult:
    expr: DiceExpr
    rolls: tuple[int, ...]

    @property
    def total(self) -> int:
        return sum(self.rolls) + self.expr.modifier


def parse(text: str) -> DiceExpr:
    """``d20``, ``2d6+3``, ``1d8-1``. Допустима и русская «к»: ``2к6``."""
    match = _EXPR.match(text)
    if not match:
        raise DiceError(f"Не понимаю выражение «{text}». Пример: 2d6+3")
    count = int(match.group(1)) if match.group(1) else 1
    sides = int(match.group(2))
    modifier = 0
    if match.group(3):
        modifier = int(match.group(4))
        if match.group(3) == "-":
            modifier = -modifier
    if not 1 <= count <= MAX_DICE:
        raise DiceError(f"Количество кубиков должно быть от 1 до {MAX_DICE}")
    if not 2 <= sides <= MAX_SIDES:
        raise DiceError(f"Граней должно быть от 2 до {MAX_SIDES}")
    return DiceExpr(count, sides, modifier)


def roll(expr: DiceExpr | str, rng: random.Random | None = None) -> RollResult:
    if isinstance(expr, str):
        expr = parse(expr)
    rng = rng or default_rng
    return RollResult(expr, tuple(rng.randint(1, expr.sides) for _ in range(expr.count)))
