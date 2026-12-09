from abc import ABC, abstractmethod
from typing import Any


class MessageBroker(ABC):
    @abstractmethod
    async def send(
        self,
        payload: dict[str, Any],
        headers: dict[str, str],
        key: str | None = None,
    ) -> None: ...
