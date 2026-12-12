import asyncio
import os

from alembic import context

from osebot.config import normalize_db_url
from osebot.db.models import Base
from osebot.db.session import make_engine

target_metadata = Base.metadata


def _url() -> str:
    return normalize_db_url(os.environ.get("DATABASE_URL", "sqlite+aiosqlite:///./ose.db"))


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def _do_run(connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    engine = make_engine(_url())
    async with engine.connect() as connection:
        await connection.run_sync(_do_run)
    await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
