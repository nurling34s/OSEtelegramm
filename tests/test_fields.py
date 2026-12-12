import pytest

from osebot.bot import fields
from osebot.db.models import Character


def make() -> Character:
    return Character(owner_id=1, name="Торин", char_class="Воин", level=1, hp_max=1, hp_cur=1)


def test_set_ability_and_hp():
    c = make()
    fields.apply_field(c, "str", "16")
    fields.apply_field(c, "ЛОВ", "12")
    fields.apply_field(c, "hp", "7")
    assert (c.strength, c.dexterity, c.hp_max, c.hp_cur) == (16, 12, 7, 7)


def test_set_validation():
    c = make()
    with pytest.raises(fields.FieldError):
        fields.apply_field(c, "str", "abc")
    with pytest.raises(fields.FieldError):
        fields.apply_field(c, "str", "99")
    with pytest.raises(fields.FieldError):
        fields.apply_field(c, "nope", "1")
    with pytest.raises(fields.FieldError):
        fields.apply_field(c, "listen", "7")


def test_parse_set_args_multiple_and_text_tail():
    assert fields.parse_set_args("str 16 hp 7 имя Торин Железный") == [
        ("str", "16"),
        ("hp", "7"),
        ("имя", "Торин Железный"),
    ]


def test_parse_set_args_missing_value():
    with pytest.raises(fields.FieldError):
        fields.parse_set_args("str")


def test_delta():
    assert fields.apply_delta(5, "-3", 0, 10) == 2
    assert fields.apply_delta(5, "+9", 0, 10) == 10
    assert fields.apply_delta(5, "-9", 0, 10) == 0
    assert fields.apply_delta(5, "=8", 0, 10) == 8
    with pytest.raises(fields.FieldError):
        fields.apply_delta(5, "3", 0, 10)


def test_hpmax_keeps_full_health_and_clamps():
    c = make()
    fields.apply_field(c, "hpmax", "7")
    assert (c.hp_cur, c.hp_max) == (7, 7)
    c.hp_cur = 3
    fields.apply_field(c, "hpmax", "9")
    assert (c.hp_cur, c.hp_max) == (3, 9)
    fields.apply_field(c, "hpmax", "2")
    assert (c.hp_cur, c.hp_max) == (2, 2)
