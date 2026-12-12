"""Модели БД. Источник правды для листов персонажей и состояния игры."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class Character(Base):
    __tablename__ = "characters"

    id: Mapped[int] = mapped_column(primary_key=True)
    # Один персонаж на игрока (пока): уникальный Telegram ID владельца.
    owner_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(64))
    char_class: Mapped[str] = mapped_column(String(64), default="")
    level: Mapped[int] = mapped_column(Integer, default=1)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    gold: Mapped[int] = mapped_column(Integer, default=0)

    strength: Mapped[int] = mapped_column(Integer, default=10)
    intelligence: Mapped[int] = mapped_column(Integer, default=10)
    wisdom: Mapped[int] = mapped_column(Integer, default=10)
    dexterity: Mapped[int] = mapped_column(Integer, default=10)
    constitution: Mapped[int] = mapped_column(Integer, default=10)
    charisma: Mapped[int] = mapped_column(Integer, default=10)

    hp_max: Mapped[int] = mapped_column(Integer, default=1)
    hp_cur: Mapped[int] = mapped_column(Integer, default=1)
    ac: Mapped[int] = mapped_column(Integer, default=9)
    thac0: Mapped[int] = mapped_column(Integer, default=19)

    save_death: Mapped[int] = mapped_column(Integer, default=14)
    save_wands: Mapped[int] = mapped_column(Integer, default=15)
    save_paralysis: Mapped[int] = mapped_column(Integer, default=16)
    save_breath: Mapped[int] = mapped_column(Integer, default=17)
    save_spells: Mapped[int] = mapped_column(Integer, default=18)

    # Шансы «X из 6» для слуха и поиска секретных дверей (у многих классов — 1 из 6).
    listen_chance: Mapped[int] = mapped_column(Integer, default=1)
    search_chance: Mapped[int] = mapped_column(Integer, default=1)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)

    weapons: Mapped[list[Weapon]] = relationship(
        back_populates="character",
        cascade="all, delete-orphan",
        order_by="Weapon.id",
        lazy="selectin",
    )


class Weapon(Base):
    __tablename__ = "weapons"

    id: Mapped[int] = mapped_column(primary_key=True)
    character_id: Mapped[int] = mapped_column(ForeignKey("characters.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(64))
    damage: Mapped[str] = mapped_column(String(16))
    kind: Mapped[str] = mapped_column(String(8), default="melee")  # melee | missile
    bonus: Mapped[int] = mapped_column(Integer, default=0)  # магический бонус к атаке и урону

    character: Mapped[Character] = relationship(back_populates="weapons")


class RollLog(Base):
    __tablename__ = "roll_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)
    chat_id: Mapped[int] = mapped_column(BigInteger, index=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    actor: Mapped[str] = mapped_column(String(64))
    kind: Mapped[str] = mapped_column(String(16))
    text: Mapped[str] = mapped_column(Text)
