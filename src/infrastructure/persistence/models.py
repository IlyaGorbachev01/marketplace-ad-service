from datetime import datetime
from typing import Any

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Index,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from src.domain.entities import AdStatus


class Base(DeclarativeBase):
    pass


class AdModel(Base):
    __tablename__ = "ads"
    __table_args__ = (
        Index("ix_ads_user_id", "user_id"),
        Index("ix_ads_category", "category"),
        Index("ix_ads_city", "city"),
        Index("ix_ads_status", "status"),
        CheckConstraint(
            "status IN ('pending', 'active', 'blocked', 'archived')",
            name="ck_ads_status",
        ),
        CheckConstraint("content_version >= 1", name="ck_ads_content_version"),
        CheckConstraint(
            "(status = 'blocked' AND reason IS NOT NULL AND btrim(reason) <> '') "
            "OR (status <> 'blocked' AND reason IS NULL)",
            name="ck_ads_blocked_reason",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column()
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[int] = mapped_column()
    category: Mapped[str] = mapped_column(String(100))
    city: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(32), default=AdStatus.PENDING.value)
    views: Mapped[int] = mapped_column(default=0)
    content_version: Mapped[int] = mapped_column(default=1)
    content_hash: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    moderated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


class OutboxModel(Base):
    __tablename__ = "outbox"
    __table_args__ = (Index("ix_outbox_unpublished", "published_at"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    trace_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=None
    )
