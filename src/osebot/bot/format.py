"""Оформление ответов бота (HTML для Telegram). Чистые функции."""

from __future__ import annotations

from html import escape

from ..db.models import Character
from ..rules import abilities
from ..rules.checks import CheckResult, InitiativeResult, MoraleResult, ReactionResult
from ..rules.dice import RollResult

OK = "✅"
FAIL = "❌"


def _d(rolls: tuple[int, ...], modifier: int = 0, total: int | None = None) -> str:
    """«14» или «14 +1 = 15» для одного d20/d6."""
    if modifier:
        return f"{rolls[0]} {modifier:+d} = <b>{total}</b>"
    return f"<b>{rolls[0]}</b>"


def check(actor: str, ability_label: str, res: CheckResult) -> str:
    verdict = f"{OK} успех" if res.success else f"{FAIL} провал"
    return (
        f"🎲 <b>{escape(actor)}</b>: проверка {ability_label} ({res.target})\n"
        f"d20 = {_d(res.rolls)} → {verdict} (нужно ≤ {res.target})"
    )


def save(actor: str, label: str, res: CheckResult) -> str:
    verdict = f"{OK} спасён" if res.success else f"{FAIL} провал"
    return (
        f"🛡 <b>{escape(actor)}</b>: спасбросок {label}\n"
        f"d20 = {_d(res.rolls, res.modifier, res.total)} → {verdict} (нужно ≥ {res.target})"
    )


def attack(
    actor: str,
    weapon: str,
    target_ac: int,
    res: CheckResult,
    damage: RollResult | None,
    damage_mod: int,
) -> str:
    verdict = f"{OK} попадание" if res.success else f"{FAIL} промах"
    lines = [
        f"⚔️ <b>{escape(actor)}</b> атакует: {escape(weapon)} (КД цели {target_ac})",
        f"d20 = {_d(res.rolls, res.modifier, res.total)} → {verdict} (нужно ≥ {res.target})",
    ]
    if damage is not None:
        lines.append(damage_line(damage, damage_mod))
    return "\n".join(lines)


def damage_line(damage: RollResult, extra_mod: int = 0) -> str:
    dice_part = "+".join(str(r) for r in damage.rolls)
    total = damage.total + extra_mod
    mods = damage.expr.modifier + extra_mod
    mod_part = f" {mods:+d}" if mods else ""
    return f"💥 Урон {damage.expr.count}d{damage.expr.sides}: {dice_part}{mod_part} = <b>{max(total, 1)}</b>"


def attack_no_target(actor: str, weapon: str, thac0: int, mod: int, roll: int) -> str:
    total = roll + mod
    return (
        f"⚔️ <b>{escape(actor)}</b> атакует: {escape(weapon)}\n"
        f"d20 = {_d((roll,), mod, total)}. Попадает по КД {thac0 - total} и выше (THAC0 {thac0})"
    )


def xin6(actor: str, label: str, res: CheckResult) -> str:
    verdict = f"{OK} успех" if res.success else f"{FAIL} неудача"
    return (
        f"🚪 <b>{escape(actor)}</b>: {label} ({res.target} из 6)\n"
        f"d6 = <b>{res.total}</b> → {verdict}"
    )


def morale(res: MoraleResult) -> str:
    if res.automatic:
        outcome = "держится (мораль 12 не проверяется)" if res.holds else "бежит (мораль 2)"
        return f"😨 Мораль {res.score}: {outcome}"
    verdict = f"{OK} держится" if res.holds else f"{FAIL} бежит"
    return f"😨 Мораль {res.score}: 2d6 = {res.rolls[0]}+{res.rolls[1]} = <b>{res.total}</b> → {verdict}"


def reaction(res: ReactionResult) -> str:
    mod = f" {res.modifier:+d}" if res.modifier else ""
    return f"🤝 Реакция: 2d6 = {res.rolls[0]}+{res.rolls[1]}{mod} = <b>{res.total}</b>\n{res.text}"


def initiative(res: InitiativeResult) -> str:
    if res.winner == "players":
        who = "Игроки ходят первыми"
    elif res.winner == "monsters":
        who = "Монстры ходят первыми"
    else:
        who = "Ничья: стороны действуют одновременно"
    return f"⏱ Инициатива: игроки <b>{res.players}</b> — монстры <b>{res.monsters}</b>\n{who}"


def free_roll(actor: str, res: RollResult) -> str:
    expr = res.expr
    parts = " + ".join(str(r) for r in res.rolls)
    mod = f" {expr.modifier:+d}" if expr.modifier else ""
    detail = f"[{parts}]{mod} = " if (len(res.rolls) > 1 or mod) else ""
    return f"🎲 <b>{escape(actor)}</b>: {expr}\n{detail}<b>{res.total}</b>"


def sheet(char: Character) -> str:
    stats = "  ".join(
        f"{label} {getattr(char, attr)}" for attr, label in abilities.ABILITIES.values()
    )
    lines = [
        f"<b>{escape(char.name)}</b> — {escape(char.char_class or 'класс не указан')}, "
        f"уровень {char.level}",
        f"❤️ ХП {char.hp_cur}/{char.hp_max}   🛡 КД {char.ac}   ⚔️ THAC0 {char.thac0}",
        stats,
        f"Спасброски: смерть {char.save_death}, палочки {char.save_wands}, "
        f"паралич {char.save_paralysis}, дыхание {char.save_breath}, заклинания {char.save_spells}",
        f"Слух {char.listen_chance} из 6, поиск {char.search_chance} из 6",
        f"💰 {char.gold} зм   ✨ опыт {char.xp}",
    ]
    if char.weapons:
        lines.append("Оружие:")
        for w in char.weapons:
            kind = "дальнее" if w.kind == "missile" else "ближнее"
            bonus = f" {w.bonus:+d}" if w.bonus else ""
            lines.append(f"  • {escape(w.name)}{bonus}: {w.damage}, {kind}")
    return "\n".join(lines)
