from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

router = Router()

HELP = """<b>Бот для OSE (Classic Fantasy)</b>

<b>Персонаж</b>
/newchar Имя, Класс, Уровень — создать
/set str 16 dex 12 hp 7 ac 5 thac0 19 — заполнить лист
  поля: str int wis dex con cha · hp hpmax ac thac0 level xp gold
  save_death save_wands save_paralysis save_breath save_spells
  listen search · name class (имя и класс — в конце команды)
/me — лист персонажа
/hp [+N | -N | =N] — ХП
/gold, /xp [+N | -N | =N]
/weapon add Меч, 1d8, ближний[, +1] — оружие
/weapon del Меч
/delchar удалить — удалить персонажа

<b>Броски</b>
/roll 2d6+3 — любые кубики
/check сил — проверка характеристики (d20 ≤ значения)
/save death [+N] — спасбросок: death wands paralysis breath spells
/attack [оружие] [КД цели] [+бонус] — атака (при попадании сразу урон)
/damage [оружие] — только урон
/doors — выломать дверь (X из 6)
/listen — слух · /search — поиск секретных дверей
/log — последние броски

<b>Мастер</b>
/init — инициатива сторон (d6)
/morale N — проверка морали монстров
/reaction [+N] — реакция монстров
Ответом на сообщение игрока мастер действует за его персонажа."""


@router.message(CommandStart())
@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.reply(HELP)
