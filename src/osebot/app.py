"""Сборка и запуск бота: webhook (Render) или long polling (локально)."""

from __future__ import annotations

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.types import BotCommand
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from aiohttp import web

from .bot.handlers import build_router
from .bot.middleware import AccessMiddleware, DbSessionMiddleware
from .config import Settings
from .db.session import make_engine, make_sessionmaker
from .webapp import api

log = logging.getLogger("osebot")

WEBHOOK_PATH = "/webhook"

COMMANDS = [
    ("help", "Справка"),
    ("me", "Лист персонажа"),
    ("roll", "Бросок кубиков: /roll 2d6+3"),
    ("check", "Проверка характеристики"),
    ("save", "Спасбросок"),
    ("attack", "Атака"),
    ("damage", "Урон"),
    ("hp", "Здоровье"),
    ("doors", "Выломать дверь"),
    ("listen", "Слушать у двери"),
    ("search", "Искать секретные двери"),
    ("sheet", "Открыть лист персонажа"),
    ("whoami", "Показать ID пользователя и чата"),
    ("log", "Последние броски"),
]


def build(settings: Settings):
    bot = Bot(settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    engine = make_engine(settings.database_url)
    dp = Dispatcher()
    dp["settings"] = settings
    dp.message.outer_middleware(AccessMiddleware(settings))
    sm = make_sessionmaker(engine)
    dp.message.middleware(DbSessionMiddleware(sm))
    dp.include_router(build_router())
    dp.shutdown.register(engine.dispose)
    return bot, dp, sm


async def _set_commands(bot: Bot) -> None:
    await bot.set_my_commands([BotCommand(command=c, description=d) for c, d in COMMANDS])


def run_webhook(settings: Settings) -> None:
    bot, dp, sm = build(settings)
    assert settings.webhook_url

    async def on_startup(_: Bot) -> None:
        await _set_commands(bot)
        await bot.set_webhook(
            settings.webhook_url + WEBHOOK_PATH,
            secret_token=settings.webhook_secret,
            allowed_updates=["message"],
            drop_pending_updates=False,
        )

    dp.startup.register(on_startup)
    app = web.Application()
    app.router.add_get("/healthz", lambda _: web.Response(text="ok"))
    SimpleRequestHandler(dp, bot, secret_token=settings.webhook_secret).register(
        app, path=WEBHOOK_PATH
    )
    api.register(app, settings, bot, sm)
    setup_application(app, dp, bot=bot)
    web.run_app(app, host="0.0.0.0", port=settings.port)


async def _polling(settings: Settings) -> None:
    bot, dp, _ = build(settings)
    await bot.delete_webhook()
    await _set_commands(bot)
    await dp.start_polling(bot, allowed_updates=["message"])


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    settings = Settings.from_env()
    if settings.webhook_url:
        run_webhook(settings)
    else:
        asyncio.run(_polling(settings))
