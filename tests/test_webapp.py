from __future__ import annotations

import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from aiogram import Bot
from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer
from fakes import FakeSession
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import StaticPool

from osebot.config import Settings
from osebot.db.models import Base
from osebot.db.session import make_sessionmaker
from osebot.webapp import api
from osebot.webapp.auth import AuthError, decode_context, encode_context, validate_init_data

TOKEN = "123:abc"
GM, PLAYER, OTHER = 111, 222, 333
CHAT = -1001


def sign(
    user_id: int, start_param: str | None = None, auth_date: int | None = None, token: str = TOKEN
) -> str:
    fields = {
        "auth_date": str(auth_date or int(time.time())),
        "user": json.dumps({"id": user_id, "first_name": f"U{user_id}"}),
    }
    if start_param:
        fields["start_param"] = start_param
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_validate_ok():
    user = validate_init_data(sign(PLAYER, "abc"), TOKEN)
    assert user.id == PLAYER and user.start_param == "abc"


def test_validate_bad_signature():
    with pytest.raises(AuthError):
        validate_init_data(sign(PLAYER, token="999:other"), TOKEN)
    with pytest.raises(AuthError):
        validate_init_data(sign(PLAYER).replace("U222", "U223"), TOKEN)
    with pytest.raises(AuthError):
        validate_init_data("", TOKEN)


def test_validate_expired():
    with pytest.raises(AuthError):
        validate_init_data(sign(PLAYER, auth_date=int(time.time()) - 90_000), TOKEN)


def test_context_roundtrip():
    assert decode_context(encode_context(-1001234567890, 42)) == (-1001234567890, 42)
    assert decode_context("!!!") is None
    assert decode_context(None) is None


@pytest.fixture
async def client():
    engine = create_async_engine(
        "sqlite+aiosqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    settings = Settings(
        TOKEN, "sqlite+aiosqlite://", frozenset({GM}), frozenset({CHAT}), None, None, 8080
    )
    fake = FakeSession()
    app = web.Application()
    api.register(app, settings, Bot(TOKEN, session=fake), make_sessionmaker(engine))
    async with TestClient(TestServer(app)) as c:
        c.fake = fake
        yield c
    await engine.dispose()


def h(user_id: int, start_param: str | None = None) -> dict:
    return {"X-Init-Data": sign(user_id, start_param)}


async def create(client, user=PLAYER):
    r = await client.post(
        "/api/character", json={"name": "Торин", "char_class": "Воин", "level": 1}, headers=h(user)
    )
    assert r.status == 200, await r.text()
    r = await client.post(
        "/api/character/set",
        json={"fields": {"str": 16, "hpmax": 7, "ac": 5, "thac0": 19}},
        headers=h(user),
    )
    assert r.status == 200
    return await r.json()


async def test_requires_auth(client):
    assert (await client.get("/api/state")).status == 401
    r = await client.get("/api/state", headers={"X-Init-Data": sign(PLAYER, token="1:bad")})
    assert r.status == 401


async def test_index_served(client):
    r = await client.get("/app/")
    assert r.status == 200 and "app.js" in await r.text()
    assert (await client.get("/app/static/app.js")).status == 200


async def test_create_and_state(client):
    data = await (await client.get("/api/state", headers=h(PLAYER))).json()
    assert data["character"] is None and not data["is_gm"]
    char = await create(client)
    assert char["abilities"]["str"]["score"] == 16 and char["abilities"]["str"]["mod"] == 2
    assert char["hp_max"] == 7
    again = await client.post("/api/character", json={"name": "X", "level": 1}, headers=h(PLAYER))
    assert again.status == 409


async def test_set_validation(client):
    await create(client)
    r = await client.post("/api/character/set", json={"fields": {"str": 99}}, headers=h(PLAYER))
    assert r.status == 400


async def test_counter_hp(client):
    await create(client)
    await client.post(
        "/api/character/counter", json={"name": "hp", "arg": "+99"}, headers=h(PLAYER)
    )
    r = await client.post(
        "/api/character/counter", json={"name": "hp", "arg": "-3"}, headers=h(PLAYER)
    )
    assert (await r.json())["hp_cur"] == 4


async def test_weapons_and_attack(client):
    await create(client)
    r = await client.post(
        "/api/weapons",
        json={"name": "Меч", "damage": "1d8", "kind": "melee", "bonus": 0},
        headers=h(PLAYER),
    )
    char = await r.json()
    assert char["weapons"][0]["name"] == "Меч"
    r = await client.post(
        "/api/roll", json={"action": "attack", "weapon": "меч", "ac": "5"}, headers=h(PLAYER)
    )
    body = await r.json()
    assert "атакует" in body["text"] and body["posted"] is False
    r = await client.delete(f"/api/weapons/{char['weapons'][0]['id']}", headers=h(PLAYER))
    assert (await r.json())["weapons"] == []


async def test_roll_posts_to_chat_thread(client):
    await create(client)
    ctx = encode_context(CHAT, 55)
    r = await client.post(
        "/api/roll", json={"action": "check", "ability": "str"}, headers=h(PLAYER, ctx)
    )
    assert (await r.json())["posted"] is True
    assert any("проверка СИЛ" in t for t in client.fake.sent)


async def test_roll_not_posted_to_foreign_chat(client):
    await create(client)
    ctx = encode_context(-999, 55)
    r = await client.post("/api/roll", json={"action": "doors"}, headers=h(PLAYER, ctx))
    assert (await r.json())["posted"] is False
    assert client.fake.sent == []


async def test_roll_errors(client):
    r = await client.post(
        "/api/roll", json={"action": "check", "ability": "str"}, headers=h(PLAYER)
    )
    assert r.status == 404
    await create(client)
    r = await client.post(
        "/api/roll", json={"action": "check", "ability": "xyz"}, headers=h(PLAYER)
    )
    assert r.status == 400
    r = await client.post("/api/roll", json={"action": "roll", "expr": "abc"}, headers=h(PLAYER))
    assert r.status == 400


async def test_players_cannot_see_others(client):
    await create(client)
    r = await client.get("/api/state?cid=1", headers=h(OTHER))
    assert (await r.json())["character"] is None
    assert (await (await client.get("/api/state", headers=h(OTHER))).json())["party"] == []


async def test_gm_party_and_edit_other(client):
    await create(client)
    state = await (await client.get("/api/state", headers=h(GM))).json()
    assert state["is_gm"] and state["party"][0]["name"] == "Торин"
    cid = state["party"][0]["id"]
    r = await client.post(
        f"/api/character/counter?cid={cid}", json={"name": "hp", "arg": "-2"}, headers=h(GM)
    )
    assert (await r.json())["hp_cur"] == 5
