"""JSON API для Mini App. Каждый запрос подписан initData из Telegram."""

from __future__ import annotations

import logging
from pathlib import Path

from aiogram import Bot
from aiogram.types import ReplyParameters
from aiohttp import web
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from ..bot import actions
from ..bot.context import plain
from ..bot.fields import (
    KINDS,
    FieldError,
    apply_delta,
    apply_field,
)
from ..config import Settings
from ..db import repo
from ..db.models import Character
from ..rules import abilities, dice
from .auth import AuthError, WebAppUser, decode_context, validate_init_data

log = logging.getLogger(__name__)

STATIC = Path(__file__).parent / "static"

SETTINGS = web.AppKey("settings", Settings)
BOT = web.AppKey("bot", Bot)
SESSIONMAKER = web.AppKey("sessionmaker", async_sessionmaker[AsyncSession])


def serialize(char: Character) -> dict:
    return {
        "id": char.id,
        "name": char.name,
        "char_class": char.char_class,
        "level": char.level,
        "xp": char.xp,
        "gold": char.gold,
        "abilities": {
            key: {
                "label": label,
                "score": getattr(char, attr),
                "mod": abilities.modifier(getattr(char, attr)),
            }
            for key, (attr, label) in abilities.ABILITIES.items()
        },
        "hp_cur": char.hp_cur,
        "hp_max": char.hp_max,
        "ac": char.ac,
        "thac0": char.thac0,
        "saves": {
            "death": char.save_death,
            "wands": char.save_wands,
            "paralysis": char.save_paralysis,
            "breath": char.save_breath,
            "spells": char.save_spells,
        },
        "listen": char.listen_chance,
        "search": char.search_chance,
        "doors": abilities.open_doors_chance(char.strength),
        "weapons": [
            {"id": w.id, "name": w.name, "damage": w.damage, "kind": w.kind, "bonus": w.bonus}
            for w in char.weapons
        ],
    }


def _json_error(status: int, message: str) -> web.Response:
    return web.json_response({"error": message}, status=status)


class Ctx:
    """Контекст одного запроса: пользователь, сессия БД, выбранный персонаж."""

    def __init__(self, request: web.Request, user: WebAppUser, session: AsyncSession) -> None:
        self.request = request
        self.user = user
        self.session = session
        self.settings: Settings = request.config_dict[SETTINGS]
        self.is_gm = user.id in self.settings.gm_ids

    async def character(self) -> Character | None:
        """Свой персонаж; мастер может выбрать любого через ?cid=."""
        cid = self.request.query.get("cid")
        if cid and self.is_gm:
            if not cid.isdigit():
                raise web.HTTPBadRequest(text="bad cid")
            return await self.session.get(Character, int(cid))
        return await repo.get_character(self.session, self.user.id)

    async def need_character(self) -> Character:
        char = await self.character()
        if not char:
            raise ApiError(404, "Персонаж не найден. Создайте его.")
        return char

    def chat_context(self) -> tuple[int, int] | None:
        found = decode_context(self.user.start_param)
        if not found:
            return None
        allowed = self.settings.allowed_chat_ids
        if allowed and found[0] not in allowed:
            return None
        return found


class ApiError(Exception):
    def __init__(self, status: int, message: str) -> None:
        self.status = status
        self.message = message


@web.middleware
async def errors(request: web.Request, handler):
    try:
        return await handler(request)
    except ApiError as err:
        return _json_error(err.status, err.message)
    except (FieldError, actions.ActionError) as err:
        return _json_error(400, str(err))
    except AuthError as err:
        return _json_error(401, f"Нет доступа: {err}")


def route(fn):
    """Оборачивает хендлер: проверка initData, сессия БД, коммит."""

    async def wrapper(request: web.Request) -> web.StreamResponse:
        init = request.headers.get("X-Init-Data", "")
        settings: Settings = request.config_dict[SETTINGS]
        user = validate_init_data(init, settings.bot_token)
        async with request.config_dict[SESSIONMAKER]() as session:
            ctx = Ctx(request, user, session)
            result = await fn(ctx)
            await session.commit()
            return result

    return wrapper


async def _body(ctx: Ctx) -> dict:
    try:
        data = await ctx.request.json()
    except ValueError:
        raise ApiError(400, "Некорректный JSON") from None
    if not isinstance(data, dict):
        raise ApiError(400, "Некорректный JSON")
    return data


@route
async def state(ctx: Ctx) -> web.Response:
    char = await ctx.character()
    party = []
    if ctx.is_gm:
        rows = await ctx.session.scalars(select(Character).order_by(Character.name))
        party = [
            {"id": c.id, "name": c.name, "char_class": c.char_class, "level": c.level,
             "hp_cur": c.hp_cur, "hp_max": c.hp_max, "ac": c.ac}
            for c in rows
        ]  # fmt: skip
    return web.json_response(
        {
            "user": {"id": ctx.user.id, "name": ctx.user.name},
            "is_gm": ctx.is_gm,
            "posts_to_chat": ctx.chat_context() is not None,
            "character": serialize(char) if char else None,
            "party": party,
        }
    )


@route
async def create_character(ctx: Ctx) -> web.Response:
    if await repo.get_character(ctx.session, ctx.user.id):
        raise ApiError(409, "Персонаж уже есть")
    data = await _body(ctx)
    name = str(data.get("name", "")).strip()[:64]
    char_class = str(data.get("char_class", "")).strip()[:64]
    try:
        level = int(data.get("level", 1))
    except (TypeError, ValueError):
        raise ApiError(400, "Уровень должен быть числом") from None
    if not name or not 1 <= level <= 14:
        raise ApiError(400, "Нужны имя и уровень от 1 до 14")
    char = await repo.create_character(ctx.session, ctx.user.id, name, char_class, level)
    await ctx.session.refresh(char, ["weapons"])
    return web.json_response(serialize(char))


@route
async def set_fields(ctx: Ctx) -> web.Response:
    char = await ctx.need_character()
    fields = (await _body(ctx)).get("fields")
    if not isinstance(fields, dict) or not fields:
        raise ApiError(400, "Нет полей для изменения")
    for key, value in fields.items():
        apply_field(char, str(key), str(value))
    return web.json_response(serialize(char))


COUNTERS = {"hp": ("hp_cur", None), "gold": ("gold", 10_000_000), "xp": ("xp", 10_000_000)}


@route
async def counter(ctx: Ctx) -> web.Response:
    char = await ctx.need_character()
    data = await _body(ctx)
    name = str(data.get("name", ""))
    if name not in COUNTERS:
        raise ApiError(400, "Неизвестный счётчик")
    attr, high = COUNTERS[name]
    high = char.hp_max if name == "hp" else high
    setattr(char, attr, apply_delta(getattr(char, attr), str(data.get("arg", "")), 0, high))
    return web.json_response(serialize(char))


@route
async def add_weapon(ctx: Ctx) -> web.Response:
    char = await ctx.need_character()
    data = await _body(ctx)
    name = str(data.get("name", "")).strip()[:64]
    kind = KINDS.get(str(data.get("kind", "")).lower())
    try:
        expr = dice.parse(str(data.get("damage", "")))
        bonus = int(data.get("bonus", 0) or 0)
    except (dice.DiceError, ValueError):
        raise ApiError(400, "Урон вида 1d8 или 1d6+1, бонус — целое число") from None
    if not name or kind is None:
        raise ApiError(400, "Нужны название и тип оружия")
    await repo.add_weapon(ctx.session, char, name, str(expr), kind, bonus)
    return web.json_response(serialize(char))


@route
async def delete_weapon(ctx: Ctx) -> web.Response:
    char = await ctx.need_character()
    wid = ctx.request.match_info["wid"]
    found = next((w for w in char.weapons if str(w.id) == wid), None)
    if not found:
        raise ApiError(404, "Нет такого оружия")
    await repo.remove_weapon(ctx.session, char, found)
    return web.json_response(serialize(char))


@route
async def delete_character(ctx: Ctx) -> web.Response:
    char = await repo.get_character(ctx.session, ctx.user.id)
    if not char:
        raise ApiError(404, "Персонаж не найден")
    await repo.delete_character(ctx.session, char)
    return web.json_response({"ok": True})


@route
async def roll(ctx: Ctx) -> web.Response:
    data = await _body(ctx)
    kind = str(data.get("action", ""))
    if kind == "roll":
        char = await ctx.character()
        actor = char.name if char else ctx.user.name
        result = actions.free_roll(actor, str(data.get("expr", "")))
    else:
        char = await ctx.need_character()
        if kind == "check":
            result = actions.check(char, str(data.get("ability", "")))
        elif kind == "save":
            result = actions.save(char, str(data.get("save", "")), _small_int(data.get("mod")))
        elif kind == "attack":
            ac = data.get("ac")
            ac = None if ac in (None, "") else _small_int(ac)
            result = actions.attack(
                char, str(data.get("weapon", "")), ac, _small_int(data.get("mod"))
            )
        elif kind == "damage":
            result = actions.damage(char, str(data.get("weapon", "")))
        else:
            result = actions.x_in_6(char, kind)
    rolled_kind, text = result
    posted = await _publish(ctx, char.name if char else ctx.user.name, rolled_kind, text)
    return web.json_response({"text": text, "posted": posted})


def _small_int(value) -> int:
    try:
        number = int(value or 0)
    except (TypeError, ValueError):
        raise ApiError(400, "Модификатор должен быть целым числом") from None
    if abs(number) > 50:
        raise ApiError(400, "Слишком большой модификатор")
    return number


async def _publish(ctx: Ctx, actor: str, kind: str, text: str) -> bool:
    """Пишет бросок в журнал и в ветку комментариев, откуда открыли Mini App."""
    where = ctx.chat_context()
    if where is None:
        return False
    chat_id, reply_to = where
    await repo.log_roll(ctx.session, chat_id, ctx.user.id, actor, kind, plain(text))
    bot: Bot = ctx.request.config_dict[BOT]
    try:
        await bot.send_message(
            chat_id,
            text,
            reply_parameters=ReplyParameters(message_id=reply_to, allow_sending_without_reply=True),
        )
    except Exception:
        log.exception("Не удалось отправить бросок в чат")
        return False
    return True


async def index(_: web.Request) -> web.FileResponse:
    return web.FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-cache"})


@web.middleware
async def no_cache(request: web.Request, handler):
    response = await handler(request)
    response.headers.setdefault("Cache-Control", "no-cache")
    return response


def register(app: web.Application, settings: Settings, bot: Bot, sm) -> None:
    app[SETTINGS] = settings
    app[BOT] = bot
    app[SESSIONMAKER] = sm
    api = web.Application(middlewares=[errors, no_cache])
    api.add_routes(
        [
            web.get("/state", state),
            web.post("/character", create_character),
            web.delete("/character", delete_character),
            web.post("/character/set", set_fields),
            web.post("/character/counter", counter),
            web.post("/weapons", add_weapon),
            web.delete("/weapons/{wid}", delete_weapon),
            web.post("/roll", roll),
        ]
    )
    app.add_subapp("/api", api)
    app.router.add_get("/app", index)
    app.router.add_get("/app/", index)
    app.router.add_static("/app/static", STATIC)
