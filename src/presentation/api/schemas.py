from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from src.application.ports.usecases import AdView, ModerationOutcome
from src.domain.entities import Ad, AdStatus


class CreateAdRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    price: int = Field(ge=0)
    category: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)


class UpdateAdRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, min_length=1)
    price: int | None = Field(default=None, ge=0)
    category: str | None = Field(default=None, min_length=1, max_length=100)
    city: str | None = Field(default=None, min_length=1, max_length=100)


class AdResponse(BaseModel):
    id: int
    user_id: int
    user_name: str | None = None
    title: str
    description: str
    price: int
    category: str
    city: str
    status: AdStatus
    reason: str | None
    content_version: int
    views: int
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, ad: Ad, user_name: str | None = None) -> "AdResponse":
        return cls(
            id=ad.id,
            user_id=ad.user_id,
            user_name=user_name,
            title=ad.title,
            description=ad.description,
            price=ad.price,
            category=ad.category,
            city=ad.city,
            status=ad.status,
            reason=ad.reason,
            content_version=ad.content_version,
            views=ad.views,
            created_at=ad.created_at,
            updated_at=ad.updated_at,
        )

    @classmethod
    def from_view(cls, view: AdView) -> "AdResponse":
        return cls.from_entity(view.ad, view.user_name)


class InternalAdResponse(BaseModel):
    id: int
    user_id: int
    title: str
    description: str
    price: int
    category: str
    city: str
    status: AdStatus
    reason: str | None
    content_version: int
    content_hash: str
    views: int
    moderated_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_entity(cls, ad: Ad) -> "InternalAdResponse":
        return cls(
            id=ad.id,
            user_id=ad.user_id,
            title=ad.title,
            description=ad.description,
            price=ad.price,
            category=ad.category,
            city=ad.city,
            status=ad.status,
            reason=ad.reason,
            content_version=ad.content_version,
            content_hash=ad.content_hash,
            views=ad.views,
            moderated_at=ad.moderated_at,
            created_at=ad.created_at,
            updated_at=ad.updated_at,
        )


class ModerationRequest(BaseModel):
    decision: Literal["active", "blocked"]
    categories: list[str] = Field(default_factory=list)
    reason: str | None = None
    check_id: str = Field(min_length=1)
    expected_content_version: int = Field(ge=1)
    expected_content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def _validate_blocked(self) -> "ModerationRequest":
        if self.decision == "blocked":
            if self.reason is None or not self.reason.strip():
                raise ValueError("blocked decision requires a non-empty reason")
            if not self.categories:
                raise ValueError("blocked decision requires at least one category")
        return self


class ModerationResponse(BaseModel):
    applied: bool
    status: AdStatus
    reason: str | None
    result: str

    @classmethod
    def from_outcome(cls, outcome: ModerationOutcome) -> "ModerationResponse":
        return cls(
            applied=outcome.applied,
            status=outcome.status,
            reason=outcome.reason,
            result=outcome.result.value,
        )


class ArchiveAdsResponse(BaseModel):
    archived: int


class AdListResponse(BaseModel):
    items: list[AdResponse]
    total: int
    limit: int
    offset: int


class MyAdsResponse(BaseModel):
    items: list[AdResponse]
    total: int
