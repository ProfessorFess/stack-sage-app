import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class DeckFormat(str, enum.Enum):
    standard = "standard"
    pioneer = "pioneer"
    modern = "modern"
    legacy = "legacy"
    vintage = "vintage"
    commander = "commander"
    pauper = "pauper"
    draft = "draft"
    sealed = "sealed"


class CardBoard(str, enum.Enum):
    main = "main"
    sideboard = "sideboard"
    commander = "commander"


class Deck(Base, TimestampMixin):
    __tablename__ = "decks"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    format: Mapped[DeckFormat] = mapped_column(
        Enum(DeckFormat, name="deck_format_enum"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(String(1000), nullable=True)

    user: Mapped["User"] = relationship(back_populates="decks")
    cards: Mapped[list["DeckCard"]] = relationship(
        back_populates="deck", cascade="all, delete-orphan"
    )


class DeckCard(Base):
    __tablename__ = "deck_cards"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    deck_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("decks.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    scryfall_id: Mapped[str] = mapped_column(String(36), nullable=False)
    card_name: Mapped[str] = mapped_column(String(255), nullable=False)
    quantity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    board: Mapped[CardBoard] = mapped_column(
        Enum(CardBoard, name="card_board_enum"), nullable=False, default=CardBoard.main
    )

    deck: Mapped["Deck"] = relationship(back_populates="cards")
