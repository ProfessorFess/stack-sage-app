from datetime import datetime, timezone

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base


class Card(Base):
    """
    Local cache of Scryfall card data. Seeded from bulk data, refreshed per-card on TTL miss.
    """

    __tablename__ = "cards"

    scryfall_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    oracle_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    mana_cost: Mapped[str | None] = mapped_column(String(100), nullable=True)
    cmc: Mapped[float | None] = mapped_column(nullable=True)
    type_line: Mapped[str | None] = mapped_column(String(255), nullable=True)
    power: Mapped[str | None] = mapped_column(String(10), nullable=True)
    toughness: Mapped[str | None] = mapped_column(String(10), nullable=True)
    colors: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    color_identity: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    legalities: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    keywords: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    image_uri: Mapped[str | None] = mapped_column(Text, nullable=True)
    prices_usd: Mapped[str | None] = mapped_column(String(20), nullable=True)
    prices_usd_foil: Mapped[str | None] = mapped_column(String(20), nullable=True)
    cached_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    embedding: Mapped["CardEmbedding"] = relationship(
        back_populates="card", uselist=False, cascade="all, delete-orphan"
    )


class CardEmbedding(Base):
    """Oracle text embeddings for synergy scoring (text-embedding-3-small → 1536 dims)."""

    __tablename__ = "card_embeddings"

    scryfall_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("cards.scryfall_id", ondelete="CASCADE"),
        primary_key=True,
    )
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)

    card: Mapped["Card"] = relationship(back_populates="embedding")


class CRPassage(Base):
    """
    Comprehensive Rules corpus chunks, one row per rule number.
    Used by rules_judge RAG pipeline.
    """

    __tablename__ = "cr_embeddings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    # A rule number ("702.19b") or a glossary id ("glossary:Mana Value")
    rule_number: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    rule_text: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(1536), nullable=False)

    __table_args__ = (UniqueConstraint("rule_number", name="uq_cr_rule_number"),)


class AppMeta(Base):
    """Small key/value facts about the data, e.g. which CR version the embeddings were built from."""

    __tablename__ = "app_meta"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)


class MetaSnapshot(Base):
    """Cached meta data per format, written by APScheduler sync job."""

    __tablename__ = "meta_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    format: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    data: Mapped[dict] = mapped_column(JSONB, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
