from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

from src.domain.content import compute_content_hash
from src.domain.exceptions import (
    AdAlreadyArchivedError,
    AdArchivedError,
    AdNotActiveError,
    InvalidAdError,
    StaleModerationResultError,
)


class AdStatus(StrEnum):
    PENDING = "pending"
    ACTIVE = "active"
    BLOCKED = "blocked"
    ARCHIVED = "archived"


class ModerationDecision(StrEnum):
    ACTIVE = "active"
    BLOCKED = "blocked"


class ModerationApplyResult(StrEnum):
    APPLIED = "applied"
    ALREADY_ACTIVE = "already_active"
    ALREADY_BLOCKED = "already_blocked"
    BLOCKED_REQUIRES_EDIT = "blocked_requires_edit"


@dataclass
class Ad:
    id: int
    user_id: int
    title: str
    description: str
    price: int
    category: str
    city: str
    status: AdStatus
    views: int
    content_version: int
    content_hash: str
    created_at: datetime
    updated_at: datetime
    reason: str | None = None
    moderated_at: datetime | None = None

    def __post_init__(self) -> None:
        _validate_fields(
            title=self.title,
            description=self.description,
            price=self.price,
            category=self.category,
            city=self.city,
        )
        if self.content_version < 1:
            raise InvalidAdError("content_version must be positive")
        _validate_content_hash(self.content_hash)
        _validate_moderation_state(self.status, self.reason)

    def edit(
        self,
        title: str,
        description: str,
        price: int,
        category: str,
        city: str,
    ) -> bool:
        """Применяет изменение содержимого.

        Возвращает ``True``, если содержимое фактически изменилось. Неизменный
        ``PUT`` не увеличивает версию и не сбрасывает результат модерации.
        """
        if self.status == AdStatus.ARCHIVED:
            raise AdAlreadyArchivedError
        _validate_fields(
            title=title,
            description=description,
            price=price,
            category=category,
            city=city,
        )
        new_hash = compute_content_hash(
            title=title,
            description=description,
            price=price,
            category=category,
            city=city,
        )
        if new_hash == self.content_hash:
            return False

        self.title = title
        self.description = description
        self.price = price
        self.category = category
        self.city = city
        self.content_version += 1
        self.content_hash = new_hash
        self.status = AdStatus.PENDING
        self.reason = None
        self.moderated_at = None
        self.updated_at = datetime.now(UTC)
        return True

    def apply_moderation(
        self,
        decision: ModerationDecision,
        *,
        reason: str | None,
        expected_content_version: int,
        expected_content_hash: str,
    ) -> ModerationApplyResult:
        if self.status == AdStatus.ARCHIVED:
            raise AdArchivedError
        if (
            expected_content_version != self.content_version
            or expected_content_hash != self.content_hash
        ):
            raise StaleModerationResultError
        if decision == ModerationDecision.BLOCKED and not (reason and reason.strip()):
            raise InvalidAdError("blocked ad requires a non-empty reason")

        if self.status == AdStatus.PENDING:
            next_status = (
                AdStatus.ACTIVE
                if decision == ModerationDecision.ACTIVE
                else AdStatus.BLOCKED
            )
            reason_value = None if decision == ModerationDecision.ACTIVE else reason
            self._set_status(next_status, reason=reason_value)
            return ModerationApplyResult.APPLIED

        if self.status == AdStatus.ACTIVE:
            if decision == ModerationDecision.ACTIVE:
                return ModerationApplyResult.ALREADY_ACTIVE
            self._set_status(AdStatus.BLOCKED, reason=reason)
            return ModerationApplyResult.APPLIED

        if decision == ModerationDecision.BLOCKED:
            return ModerationApplyResult.ALREADY_BLOCKED
        return ModerationApplyResult.BLOCKED_REQUIRES_EDIT

    def archive(self) -> None:
        if self.status == AdStatus.ARCHIVED:
            raise AdAlreadyArchivedError
        self.status = AdStatus.ARCHIVED
        self.reason = None
        self.updated_at = datetime.now(UTC)

    def increment_views(self) -> None:
        if self.status == AdStatus.ARCHIVED:
            raise AdAlreadyArchivedError
        if self.status != AdStatus.ACTIVE:
            raise AdNotActiveError
        self.views += 1

    def _set_status(self, status: AdStatus, *, reason: str | None) -> None:
        now = datetime.now(UTC)
        self.status = status
        self.reason = reason
        self.moderated_at = now
        self.updated_at = now


def _validate_fields(
    *,
    title: str,
    description: str,
    price: int,
    category: str,
    city: str,
) -> None:
    if not title.strip():
        raise InvalidAdError("title must not be empty")
    if not description.strip():
        raise InvalidAdError("description must not be empty")
    if price < 0:
        raise InvalidAdError("price must be non-negative")
    if not category.strip():
        raise InvalidAdError("category must not be empty")
    if not city.strip():
        raise InvalidAdError("city must not be empty")


def _validate_content_hash(content_hash: str) -> None:
    if len(content_hash) != 64 or any(
        char not in "0123456789abcdef" for char in content_hash
    ):
        raise InvalidAdError("content_hash must be a lowercase sha256 hex digest")


def _validate_moderation_state(status: AdStatus, reason: str | None) -> None:
    if status == AdStatus.BLOCKED:
        if reason is None or not reason.strip():
            raise InvalidAdError("blocked ad requires a non-empty reason")
    elif reason is not None:
        raise InvalidAdError("only blocked ads may have a reason")
