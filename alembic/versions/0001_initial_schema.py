"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-15 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # ── Enums ────────────────────────────────────────────────────────────────
    skill_level_enum = postgresql.ENUM(
        "new", "casual", "competitive", name="skill_level_enum", create_type=True
    )
    skill_level_enum.create(op.get_bind(), checkfirst=True)

    deck_format_enum = postgresql.ENUM(
        "standard", "pioneer", "modern", "legacy", "vintage",
        "commander", "pauper", "draft", "sealed",
        name="deck_format_enum", create_type=True,
    )
    deck_format_enum.create(op.get_bind(), checkfirst=True)

    card_board_enum = postgresql.ENUM(
        "main", "sideboard", "commander", name="card_board_enum", create_type=True
    )
    card_board_enum.create(op.get_bind(), checkfirst=True)

    # ── users ────────────────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.Text, nullable=False),
        sa.Column(
            "skill_level",
            postgresql.ENUM(
                "new", "casual", "competitive",
                name="skill_level_enum", create_type=False,
            ),
            nullable=False,
            server_default="new",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # ── user_preferences ─────────────────────────────────────────────────────
    op.create_table(
        "user_preferences",
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "preferred_formats",
            postgresql.JSONB,
            nullable=False,
            server_default="[]",
        ),
        sa.Column(
            "building_style",
            postgresql.JSONB,
            nullable=False,
            server_default="{}",
        ),
    )

    # ── conversations ─────────────────────────────────────────────────────────
    op.create_table(
        "conversations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("thread_id", sa.String(36), nullable=False, unique=True),
        sa.Column("title", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_conversations_user_id", "conversations", ["user_id"])

    # ── decks ─────────────────────────────────────────────────────────────────
    op.create_table(
        "decks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column(
            "format",
            postgresql.ENUM(
                "standard", "pioneer", "modern", "legacy", "vintage",
                "commander", "pauper", "draft", "sealed",
                name="deck_format_enum", create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("description", sa.String(1000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_decks_user_id", "decks", ["user_id"])

    # ── deck_cards ────────────────────────────────────────────────────────────
    op.create_table(
        "deck_cards",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "deck_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("decks.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("scryfall_id", sa.String(36), nullable=False),
        sa.Column("card_name", sa.String(255), nullable=False),
        sa.Column("quantity", sa.Integer, nullable=False, server_default="1"),
        sa.Column(
            "board",
            postgresql.ENUM(
                "main", "sideboard", "commander",
                name="card_board_enum", create_type=False,
            ),
            nullable=False,
            server_default="main",
        ),
    )
    op.create_index("ix_deck_cards_deck_id", "deck_cards", ["deck_id"])

    # ── cards (Scryfall cache) ────────────────────────────────────────────────
    op.create_table(
        "cards",
        sa.Column("scryfall_id", sa.String(36), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("oracle_text", sa.Text, nullable=True),
        sa.Column("mana_cost", sa.String(100), nullable=True),
        sa.Column("cmc", sa.Float, nullable=True),
        sa.Column("type_line", sa.String(255), nullable=True),
        sa.Column("power", sa.String(10), nullable=True),
        sa.Column("toughness", sa.String(10), nullable=True),
        sa.Column("colors", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("color_identity", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("legalities", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("keywords", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("image_uri", sa.Text, nullable=True),
        sa.Column(
            "cached_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_cards_name", "cards", ["name"])

    # ── card_embeddings ───────────────────────────────────────────────────────
    op.create_table(
        "card_embeddings",
        sa.Column(
            "scryfall_id",
            sa.String(36),
            sa.ForeignKey("cards.scryfall_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("embedding", Vector(1536), nullable=False),
    )

    # ── cr_embeddings ─────────────────────────────────────────────────────────
    op.create_table(
        "cr_embeddings",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("rule_number", sa.String(20), nullable=False),
        sa.Column("rule_text", sa.Text, nullable=False),
        sa.Column("embedding", Vector(1536), nullable=False),
    )
    op.create_index("ix_cr_rule_number", "cr_embeddings", ["rule_number"])
    op.create_unique_constraint("uq_cr_rule_number", "cr_embeddings", ["rule_number"])

    # ── meta_snapshots ────────────────────────────────────────────────────────
    op.create_table(
        "meta_snapshots",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=True),
        sa.Column("format", sa.String(50), nullable=False),
        sa.Column("source", sa.String(100), nullable=False),
        sa.Column("data", postgresql.JSONB, nullable=False),
        sa.Column(
            "fetched_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_index("ix_meta_snapshots_format", "meta_snapshots", ["format"])
    op.create_index("ix_meta_snapshots_fetched_at", "meta_snapshots", ["fetched_at"])

    # Vector similarity search indexes (IVFFlat — built after data is loaded)
    # These are intentionally left out of the initial migration.
    # Run the following after seeding:
    #   CREATE INDEX ON card_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);
    #   CREATE INDEX ON cr_embeddings   USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);


def downgrade() -> None:
    op.drop_table("meta_snapshots")
    op.drop_table("cr_embeddings")
    op.drop_table("card_embeddings")
    op.drop_table("cards")
    op.drop_table("deck_cards")
    op.drop_table("decks")
    op.drop_table("conversations")
    op.drop_table("user_preferences")
    op.drop_table("users")

    op.execute("DROP TYPE IF EXISTS card_board_enum")
    op.execute("DROP TYPE IF EXISTS deck_format_enum")
    op.execute("DROP TYPE IF EXISTS skill_level_enum")
    op.execute("DROP EXTENSION IF EXISTS vector")
