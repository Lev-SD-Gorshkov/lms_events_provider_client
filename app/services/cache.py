from __future__ import annotations

import asyncio
import time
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


class InMemorySeatsCache:
    """In-memory кэш списков свободных мест с TTL и per-key блокировкой.

    Хранилище — словарь {event_id: (seats, expires_at)}. Значение считается
    валидным, пока time.monotonic() < expires_at; в противном случае вызывается
    fetcher и запись перезаписывается. Записанное значение не кэшируется, если
    fetcher бросил исключение (исключение пробрасывается дальше).
    """

    def __init__(self, ttl_seconds: float = 30.0) -> None:
        self._ttl_seconds = ttl_seconds
        self._entries: dict[str, tuple[list[str], float]] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, key: str) -> asyncio.Lock:
        lock = self._locks.get(key)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[key] = lock
        return lock

    async def get_or_fetch(
        self,
        key: str,
        fetcher: Callable[[], Awaitable[list[str]]],
    ) -> list[str]:
        """Возвращает список мест по ключу; при отсутствии/истечении TTL — fetcher."""
        lock = self._get_lock(key)
        async with lock:
            now = time.monotonic()
            entry = self._entries.get(key)
            if entry is not None and now < entry[1]:
                return list(entry[0])

            seats = await fetcher()
            self._entries[key] = (seats, time.monotonic() + self._ttl_seconds)
            return list(seats)
