"""add moderation fields to ads

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-09

"""

import hashlib
import json
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: Union[str, Sequence[str], None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "ads",
        sa.Column(
            "content_version",
            sa.Integer(),
            nullable=False,
            server_default="1",
        ),
    )
    op.add_column(
        "ads",
        sa.Column("content_hash", sa.String(length=64), nullable=True),
    )
    op.add_column("ads", sa.Column("reason", sa.Text(), nullable=True))
    op.add_column(
        "ads",
        sa.Column("moderated_at", sa.DateTime(timezone=True), nullable=True),
    )

    _backfill_content_hash()
    op.alter_column("ads", "content_hash", nullable=False)

    # Новые объявления создаются в pending; existing rows сохраняют свой статус.
    op.alter_column("ads", "status", server_default="pending")

    op.create_check_constraint(
        "ck_ads_status",
        "ads",
        "status IN ('pending', 'active', 'blocked', 'archived')",
    )
    op.create_check_constraint(
        "ck_ads_content_version",
        "ads",
        "content_version >= 1",
    )
    op.create_check_constraint(
        "ck_ads_blocked_reason",
        "ads",
        "(status = 'blocked' AND reason IS NOT NULL AND btrim(reason) <> '') "
        "OR (status <> 'blocked' AND reason IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_ads_blocked_reason", "ads", type_="check")
    op.drop_constraint("ck_ads_content_version", "ads", type_="check")
    op.drop_constraint("ck_ads_status", "ads", type_="check")
    op.alter_column("ads", "status", server_default="active")
    op.drop_column("ads", "moderated_at")
    op.drop_column("ads", "reason")
    op.drop_column("ads", "content_hash")
    op.drop_column("ads", "content_version")


def _backfill_content_hash() -> None:
    connection = op.get_bind()
    rows = connection.execute(
        sa.text(
            "SELECT id, title, description, price, category, city FROM ads"
        )
    ).fetchall()
    for row in rows:
        content_hash = _content_hash(
            title=row.title,
            description=row.description,
            price=row.price,
            category=row.category,
            city=row.city,
        )
        connection.execute(
            sa.text("UPDATE ads SET content_hash = :content_hash WHERE id = :id"),
            {"content_hash": content_hash, "id": row.id},
        )


def _content_hash(
    *,
    title: str,
    description: str,
    price: int,
    category: str,
    city: str,
) -> str:
    canonical = json.dumps(
        {
            "title": title,
            "description": description,
            "price": price,
            "category": category,
            "city": city,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
