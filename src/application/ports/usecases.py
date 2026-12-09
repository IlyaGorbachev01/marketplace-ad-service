from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Sequence

from src.domain.entities import (
    Ad,
    AdStatus,
    ModerationApplyResult,
    ModerationDecision,
)


@dataclass(frozen=True)
class AdView:
    ad: Ad
    user_name: str | None


@dataclass(frozen=True)
class ModerationApplication:
    ad_id: int
    decision: ModerationDecision
    reason: str | None
    expected_content_version: int
    expected_content_hash: str
    check_id: str


@dataclass(frozen=True)
class ModerationOutcome:
    applied: bool
    status: AdStatus
    reason: str | None
    result: ModerationApplyResult


class CreateAdPort(ABC):
    @abstractmethod
    async def execute(
        self,
        user_id: int,
        title: str,
        description: str,
        price: int,
        category: str,
        city: str,
    ) -> Ad: ...


class UpdateAdPort(ABC):
    @abstractmethod
    async def execute(
        self,
        ad_id: int,
        user_id: int,
        title: str | None,
        description: str | None,
        price: int | None,
        category: str | None,
        city: str | None,
    ) -> Ad: ...


class DeleteAdPort(ABC):
    @abstractmethod
    async def execute(
        self,
        ad_id: int,
        user_id: int,
    ) -> None: ...


class GetAdPort(ABC):
    @abstractmethod
    async def execute(
        self,
        ad_id: int,
        viewer_id: int | None = None,
    ) -> AdView: ...


class IncrementAdViewsPort(ABC):
    @abstractmethod
    async def execute(
        self,
        ad_id: int,
    ) -> Ad: ...


class GetAdInternalPort(ABC):
    @abstractmethod
    async def execute(
        self,
        ad_id: int,
    ) -> Ad: ...


class ListAdsPort(ABC):
    @abstractmethod
    async def execute(
        self,
        user_id: int | None,
        limit: int,
        offset: int,
        statuses: Sequence[AdStatus],
    ) -> tuple[list[AdView], int]: ...


class ApplyModerationPort(ABC):
    @abstractmethod
    async def execute(
        self,
        application: ModerationApplication,
    ) -> ModerationOutcome: ...


class ArchiveUserAdsPort(ABC):
    @abstractmethod
    async def execute(
        self,
        user_id: int,
    ) -> int: ...
