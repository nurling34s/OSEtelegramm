"""Броски по правилам OSE Classic Fantasy."""

from __future__ import annotations

import random
from dataclasses import dataclass

from . import dice


@dataclass(frozen=True)
class CheckResult:
    """Результат броска против целевого числа."""

    rolls: tuple[int, ...]
    modifier: int
    total: int
    target: int
    success: bool


def ability_check(score: int, rng: random.Random | None = None) -> CheckResult:
    """Проверка характеристики: d20 не больше значения характеристики."""
    d20 = dice.roll("1d20", rng)
    return CheckResult(d20.rolls, 0, d20.total, score, d20.total <= score)


def saving_throw(target: int, modifier: int = 0, rng: random.Random | None = None) -> CheckResult:
    """Спасбросок: d20 (+ модификатор) не меньше значения спасброска."""
    d20 = dice.roll("1d20", rng)
    total = d20.total + modifier
    return CheckResult(d20.rolls, modifier, total, target, total >= target)


def attack_target_number(thac0: int, target_ac: int) -> int:
    """Нужное значение на d20 для попадания: THAC0 − КД цели (КД по убыванию)."""
    return thac0 - target_ac


def attack(
    thac0: int, target_ac: int, modifier: int = 0, rng: random.Random | None = None
) -> CheckResult:
    """Бросок атаки: d20 + модификатор не меньше THAC0 − КД."""
    d20 = dice.roll("1d20", rng)
    total = d20.total + modifier
    need = attack_target_number(thac0, target_ac)
    return CheckResult(d20.rolls, modifier, total, need, total >= need)


def x_in_6(chance: int, rng: random.Random | None = None) -> CheckResult:
    """Бросок «X из 6»: d6 не больше X (двери, слух, секретные двери)."""
    d6 = dice.roll("1d6", rng)
    return CheckResult(d6.rolls, 0, d6.total, chance, d6.total <= chance)


@dataclass(frozen=True)
class MoraleResult:
    rolls: tuple[int, ...]
    total: int
    score: int
    holds: bool
    automatic: bool


def morale(score: int, rng: random.Random | None = None) -> MoraleResult:
    """Проверка морали: 2d6 не больше значения морали. 12 — не бежит, 2 — бежит всегда."""
    if score >= 12:
        return MoraleResult((), 0, score, True, True)
    if score <= 2:
        return MoraleResult((), 0, score, False, True)
    r = dice.roll("2d6", rng)
    return MoraleResult(r.rolls, r.total, score, r.total <= score, False)


REACTIONS = (
    (2, "Враждебно: нападает"),
    (5, "Враждебно: возможна атака"),
    (8, "Неопределённо: озадачен, может вести переговоры"),
    (11, "Без атаки: уходит или рассматривает предложения"),
    (12, "Доброжелательно: готов к дружбе"),
)


@dataclass(frozen=True)
class ReactionResult:
    rolls: tuple[int, ...]
    modifier: int
    total: int
    text: str


def reaction(modifier: int = 0, rng: random.Random | None = None) -> ReactionResult:
    """Реакция монстра или NPC: 2d6 (+ модификатор от ХАР)."""
    r = dice.roll("2d6", rng)
    total = r.total + modifier
    for limit, text in REACTIONS:
        if total <= limit:
            return ReactionResult(r.rolls, modifier, total, text)
    return ReactionResult(r.rolls, modifier, total, REACTIONS[-1][1])


@dataclass(frozen=True)
class InitiativeResult:
    players: int
    monsters: int

    @property
    def winner(self) -> str | None:
        if self.players == self.monsters:
            return None
        return "players" if self.players > self.monsters else "monsters"


def initiative(rng: random.Random | None = None) -> InitiativeResult:
    """Групповая инициатива: d6 за каждую сторону, ничья — повтор не нужен, ходят одновременно."""
    return InitiativeResult(dice.roll("1d6", rng).total, dice.roll("1d6", rng).total)
