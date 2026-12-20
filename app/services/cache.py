from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Protocol, runtime_checkable


@runtime_checkable
class SeatsCacheProtocol(Protocol):
    """Протокол для кэширования списка свободных мест.
    возвращает кэшированный список, при отсутствии — зовёт fetcher"""

    async def get_or_fetch(
        self,
        key: str,
        fetcher: Callable[[], Awaitable[list[str]]],
    ) -> list[str]: ...
