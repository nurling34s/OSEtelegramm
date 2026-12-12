import random

import pytest

from osebot.rules import abilities, checks, dice


class FixedRng(random.Random):
    """Выдаёт заданные значения по очереди."""

    def __init__(self, *values: int) -> None:
        super().__init__()
        self.values = list(values)

    def randint(self, a: int, b: int) -> int:
        return self.values.pop(0)


def test_parse_dice():
    assert dice.parse("d20") == dice.DiceExpr(1, 20, 0)
    assert dice.parse("2d6+3") == dice.DiceExpr(2, 6, 3)
    assert dice.parse("1d8 - 1") == dice.DiceExpr(1, 8, -1)
    assert dice.parse("2к6") == dice.DiceExpr(2, 6, 0)


@pytest.mark.parametrize("bad", ["", "abc", "0d6", "101d6", "1d1", "1d9999", "d6+"])
def test_parse_dice_errors(bad):
    with pytest.raises(dice.DiceError):
        dice.parse(bad)


def test_roll_total():
    res = dice.roll("2d6+3", FixedRng(4, 5))
    assert res.rolls == (4, 5) and res.total == 12


@pytest.mark.parametrize(
    ("score", "mod"),
    [(3, -3), (4, -2), (5, -2), (6, -1), (8, -1), (9, 0), (12, 0), (13, 1), (15, 1),
     (16, 2), (17, 2), (18, 3)],
)  # fmt: skip
def test_modifier(score, mod):
    assert abilities.modifier(score) == mod


@pytest.mark.parametrize(
    ("score", "mod"), [(3, -2), (4, -1), (8, -1), (9, 0), (12, 0), (13, 1), (17, 1), (18, 2)]
)
def test_small_modifier(score, mod):
    assert abilities.small_modifier(score) == mod


@pytest.mark.parametrize(
    ("strength", "chance"), [(3, 1), (8, 1), (9, 2), (12, 2), (13, 3), (16, 4), (18, 5)]
)
def test_open_doors(strength, chance):
    assert abilities.open_doors_chance(strength) == chance


def test_ability_check_roll_under_inclusive():
    assert checks.ability_check(14, FixedRng(14)).success
    assert not checks.ability_check(14, FixedRng(15)).success


def test_saving_throw_roll_over_inclusive():
    assert checks.saving_throw(12, 0, FixedRng(12)).success
    assert not checks.saving_throw(12, 0, FixedRng(11)).success
    assert checks.saving_throw(12, 1, FixedRng(11)).success


def test_attack_uses_thac0_minus_ac():
    # THAC0 19 против КД 5: нужно 14 и больше
    assert checks.attack(19, 5, 0, FixedRng(14)).success
    assert not checks.attack(19, 5, 0, FixedRng(13)).success
    assert checks.attack(19, 5, 1, FixedRng(13)).success
    res = checks.attack(19, 5, 0, FixedRng(10))
    assert res.target == 14


def test_x_in_6():
    assert checks.x_in_6(2, FixedRng(2)).success
    assert not checks.x_in_6(2, FixedRng(3)).success


def test_morale():
    assert checks.morale(7, FixedRng(3, 4)).holds
    assert not checks.morale(7, FixedRng(4, 4)).holds
    assert checks.morale(12).holds and checks.morale(12).automatic
    assert not checks.morale(2).holds


@pytest.mark.parametrize(
    ("dice_vals", "mod", "fragment"),
    [((1, 1), 0, "нападает"), ((2, 3), 0, "возможна атака"), ((4, 4), 0, "Неопределённо"),
     ((5, 5), 0, "уходит"), ((6, 6), 0, "дружбе"), ((1, 1), 2, "возможна атака")],
)  # fmt: skip
def test_reaction_table(dice_vals, mod, fragment):
    assert fragment in checks.reaction(mod, FixedRng(*dice_vals)).text


def test_initiative():
    res = checks.initiative(FixedRng(4, 2))
    assert res.winner == "players"
    assert checks.initiative(FixedRng(3, 3)).winner is None
