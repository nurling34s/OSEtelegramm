"""Настройки из переменных окружения."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _ids(raw: str) -> frozenset[int]:
    return frozenset(int(x) for x in raw.replace(" ", "").split(",") if x)


def normalize_db_url(url: str) -> str:
    """Приводит ссылки Supabase/Render к async-драйверам SQLAlchemy."""
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        url = "postgresql+asyncpg://" + url[len("postgresql://") :]
    return url


@dataclass(frozen=True)
class Settings:
    bot_token: str
    database_url: str
    gm_ids: frozenset[int]
    allowed_chat_ids: frozenset[int]
    webhook_url: str | None
    webhook_secret: str | None
    port: int
    bot_app_name: str | None = None

    @classmethod
    def from_env(cls) -> Settings:
        env = os.environ
        token = env.get("BOT_TOKEN", "")
        if not token:
            raise RuntimeError("Не задана переменная окружения BOT_TOKEN")
        return cls(
            bot_token=token,
            database_url=normalize_db_url(env.get("DATABASE_URL", "sqlite+aiosqlite:///./ose.db")),
            gm_ids=_ids(env.get("GM_TELEGRAM_ID", "")),
            allowed_chat_ids=_ids(env.get("ALLOWED_CHAT_IDS", "")),
            webhook_url=(env.get("WEBHOOK_URL") or "").rstrip("/") or None,
            webhook_secret=env.get("WEBHOOK_SECRET") or None,
            port=int(env.get("PORT", "8080")),
            bot_app_name=env.get("BOT_APP_NAME") or None,
        )
