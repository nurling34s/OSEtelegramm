"""Проверка подписи Telegram Mini App (initData) и контекст чата из start_param."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from urllib.parse import parse_qsl


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class WebAppUser:
    id: int
    name: str
    start_param: str | None


def validate_init_data(
    init_data: str, bot_token: str, max_age: int = 86400, now: float | None = None
) -> WebAppUser:
    """Проверяет подпись по документации Telegram и возвращает пользователя."""
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        raise AuthError("нет подписи")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, received_hash):
        raise AuthError("неверная подпись")
    try:
        auth_date = int(pairs.get("auth_date", "0"))
        user = json.loads(pairs["user"])
        user_id = int(user["id"])
    except (KeyError, ValueError, TypeError):
        raise AuthError("некорректные данные") from None
    if (now if now is not None else time.time()) - auth_date > max_age:
        raise AuthError("данные устарели, откройте приложение заново")
    name = " ".join(filter(None, [user.get("first_name"), user.get("last_name")])) or "Игрок"
    return WebAppUser(user_id, name, pairs.get("start_param"))


def encode_context(chat_id: int, reply_to: int) -> str:
    """Контекст для ссылки t.me/bot/app?startapp=...: чат и сообщение, под которым отвечать."""
    raw = f"{chat_id}:{reply_to}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_context(param: str | None) -> tuple[int, int] | None:
    if not param:
        return None
    try:
        raw = base64.urlsafe_b64decode(param + "=" * (-len(param) % 4)).decode()
        chat, reply = raw.split(":")
        return int(chat), int(reply)
    except (ValueError, UnicodeDecodeError):
        return None
