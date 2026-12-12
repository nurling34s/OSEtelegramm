"""Сквозные тесты: настоящий Dispatcher и БД (SQLite в памяти), Telegram API подменён."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.client.session.base import BaseSession
from aiogram.methods import SendMessage, TelegramMethod
from aiogram.types import Chat, Message, Update, User
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from osebot.bot.handlers import build_router, character, gm, help, rolls
from osebot.bot.middleware import AccessMiddleware, DbSessionMiddleware
from osebot.config import Settings
from osebot.db.models import Base
from osebot.db.session import make_sessionmaker

CHAT = -1001
GM = 111
PLAYER = 222


class FakeSession(BaseSession):
    def __init__(self) -> None:
        super().__init__()
        self.sent: list[str] = []

    async def make_request(self, bot, method: TelegramMethod, timeout=None):
        assert isinstance(method, SendMessage)
        self.sent.append(method.text)
        return Message(
            message_id=1, date=datetime.now(UTC), chat=Chat(id=method.chat_id, type="supergroup"),
            text=method.text,
        )  # fmt: skip

    async def stream_content(self, *a, **kw):  # pragma: no cover
        raise NotImplementedError

    async def close(self) -> None:
        pass


@pytest.fixture
async def env():
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    settings = Settings(
        "123:abc", "sqlite+aiosqlite://", frozenset({GM}), frozenset({CHAT}), None, None, 8080
    )
    dp = Dispatcher()
    dp["settings"] = settings
    dp.message.outer_middleware(AccessMiddleware(settings))
    dp.message.middleware(DbSessionMiddleware(make_sessionmaker(engine)))
    # Роутеры модулей создаются один раз на процесс; для нового Dispatcher отцепляем их.
    for module in (help, character, rolls, gm):
        module.router._parent_router = None
    main_router = build_router()
    dp.include_router(main_router)
    session = FakeSession()
    bot = Bot("123:abc", session=session)
    counter = iter(range(1, 10_000))

    async def say(user_id: int, text: str, chat: int = CHAT, reply_to: Message | None = None):
        session.sent.clear()
        msg = Message(
            message_id=next(counter), date=datetime.now(UTC),
            chat=Chat(id=chat, type="supergroup" if chat < 0 else "private"),
            from_user=User(id=user_id, is_bot=False, first_name=f"U{user_id}"),
            text=text, entities=[{"type": "bot_command", "offset": 0, "length": len(text.split()[0])}],
            reply_to_message=reply_to,
        )  # fmt: skip
        await dp.feed_update(bot, Update(update_id=next(counter), message=msg))
        return msg, "\n".join(session.sent)

    yield say
    await engine.dispose()


async def make_fighter(say):
    await say(PLAYER, "/newchar Торин, Воин, 1")
    await say(PLAYER, "/set str 16 dex 12 hp 7 ac 5 thac0 19 save_death 12")
    await say(PLAYER, "/weapon add Меч, 1d8, ближний")


async def test_no_character(env):
    _, out = await env(PLAYER, "/check сил")
    assert "/newchar" in out


async def test_create_and_sheet(env):
    await make_fighter(env)
    _, out = await env(PLAYER, "/me")
    assert "Торин" in out and "ХП 7/7" in out and "СИЛ 16" in out and "Меч" in out


async def test_second_newchar_refused(env):
    await make_fighter(env)
    _, out = await env(PLAYER, "/newchar Другой, Маг, 1")
    assert "уже есть" in out


async def test_rolls_produce_results(env):
    await make_fighter(env)
    for cmd, needle in [
        ("/check сил", "проверка СИЛ"),
        ("/save death", "спасбросок"),
        ("/attack меч 5", "атакует"),
        ("/attack", "атакует"),
        ("/damage", "Урон"),
        ("/doors", "выломать"),
        ("/roll 2d6+3", "2d6+3"),
    ]:
        _, out = await env(PLAYER, cmd)
        assert needle in out, (cmd, out)


async def test_attack_bad_weapon(env):
    await make_fighter(env)
    _, out = await env(PLAYER, "/attack топор 5")
    assert "Нет такого оружия" in out


async def test_hp_changes_and_clamps(env):
    await make_fighter(env)
    _, out = await env(PLAYER, "/hp -3")
    assert "4/7" in out
    _, out = await env(PLAYER, "/hp +99")
    assert "7/7" in out
    _, out = await env(PLAYER, "/hp -99")
    assert "0/7" in out


async def test_gm_only_commands(env):
    _, out = await env(PLAYER, "/init")
    assert "только для мастера" in out
    _, out = await env(GM, "/init")
    assert "Инициатива" in out
    _, out = await env(GM, "/morale 8")
    assert "Мораль" in out
    _, out = await env(GM, "/reaction +1")
    assert "Реакция" in out


async def test_gm_acts_on_reply(env):
    await make_fighter(env)
    player_msg, _ = await env(PLAYER, "/me")
    _, out = await env(GM, "/hp -2", reply_to=player_msg)
    assert "5/7" in out


async def test_foreign_chat_ignored(env):
    _, out = await env(PLAYER, "/help", chat=-999)
    assert out == ""


async def test_log(env):
    await make_fighter(env)
    await env(PLAYER, "/check сил")
    _, out = await env(PLAYER, "/log")
    assert "Торин" in out and "проверка СИЛ" in out


async def test_delchar_needs_confirmation(env):
    await make_fighter(env)
    _, out = await env(PLAYER, "/delchar")
    assert "Подтвердите" in out
    _, out = await env(PLAYER, "/delchar удалить")
    assert "удалён" in out
    _, out = await env(PLAYER, "/me")
    assert "/newchar" in out
