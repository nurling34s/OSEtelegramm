from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from ...config import Settings
from ...webapp.auth import encode_context

router = Router()

HELP = """<b>Бот для OSE (Classic Fantasy)</b>

<b>Персонаж</b>
/sheet — открыть лист с кнопками бросков (Mini App)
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
/whoami — показать ваш ID и ID чата (для настройки)

<b>Мастер</b>
/init — инициатива сторон (d6)
/morale N — проверка морали монстров
/reaction [+N] — реакция монстров
Ответом на сообщение игрока мастер действует за его персонажа."""


@router.message(CommandStart())
@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.reply(HELP)


@router.message(Command("sheet"))
async def cmd_sheet(message: Message, settings: Settings) -> None:
    if not settings.bot_app_name:
        await message.reply("Mini App не настроен (нет BOT_APP_NAME). Пока работают команды: /help")
        return
    me = await message.bot.me()
    # Результаты бросков из Mini App придут ответом на это сообщение — в ту же ветку комментариев.
    param = encode_context(message.chat.id, message.message_thread_id or message.message_id)
    url = f"https://t.me/{me.username}/{settings.bot_app_name}?startapp={param}"
    await message.reply(
        "Лист персонажа:",
        reply_markup=InlineKeyboardMarkup(
            inline_keyboard=[[InlineKeyboardButton(text="📜 Открыть лист", url=url)]]
        ),
    )


@router.message(Command("whoami"))
async def cmd_whoami(message: Message, settings: Settings) -> None:
    """Подсказка для настройки: GM_TELEGRAM_ID и ALLOWED_CHAT_IDS."""
    user_id = message.from_user.id if message.from_user else None
    lines = [
        f"Ваш ID: <code>{user_id}</code>",
        f"ID чата: <code>{message.chat.id}</code> ({message.chat.type})",
    ]
    if message.message_thread_id:
        lines.append(f"Ветка: <code>{message.message_thread_id}</code>")
    lines.append("Мастер: " + ("да" if user_id in settings.gm_ids else "нет"))
    if settings.allowed_chat_ids:
        allowed = message.chat.id in settings.allowed_chat_ids
        lines.append("Чат в ALLOWED_CHAT_IDS: " + ("да" if allowed else "нет"))
    else:
        lines.append("ALLOWED_CHAT_IDS не задан: бот отвечает в любых чатах")
    await message.reply("\n".join(lines))
