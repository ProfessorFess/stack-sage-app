import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Conversation(Base, TimestampMixin):
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    # LangGraph uses this as the thread_id config key for AsyncPostgresSaver
    thread_id: Mapped[str] = mapped_column(
        String(36), unique=True, nullable=False, default=lambda: str(uuid.uuid4())
    )
    title: Mapped[str | None] = mapped_column(Text, nullable=True)
    # "chat" for the general assistant, "judge" for rules-judge conversations
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="chat", server_default="chat")

    user: Mapped["User"] = relationship(back_populates="conversations")
