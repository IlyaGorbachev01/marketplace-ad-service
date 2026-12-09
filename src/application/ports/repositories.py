from abc import ABC, abstractmethod
from typing import List, Sequence

from src.domain.entities import Ad, AdStatus


class AdRepository(ABC):
    @abstractmethod
    async def create(
        self,
        user_id: int,
        title: str,
        description: str,
        price: int,
        category: str,
        city: str,
    ) -> Ad: ...

    @abstractmethod
    async def get_by_id(
        self,
        ad_id: int,
    ) -> Ad | None: ...

    @abstractmethod
    async def get_by_id_for_update(
        self,
        ad_id: int,
    ) -> Ad | None: ...

    @abstractmethod
    async def list(
        self,
        user_id: int | None,
        statuses: Sequence[AdStatus],
        limit: int,
        offset: int,
    ) -> tuple[List[Ad], int]: ...

    @abstractmethod
    async def list_non_archived_by_user_for_update(
        self,
        user_id: int,
    ) -> List[Ad]: ...

    @abstractmethod
    async def save(
        self,
        ad: Ad,
    ) -> None: ...
