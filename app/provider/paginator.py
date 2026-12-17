from __future__ import annotations

from collections import deque

from app.provider.client import EventsProviderClient
from app.provider.dto import EventDTO


class EventsPaginator:
    def __init__(self, client: EventsProviderClient, first_url: str) -> None:
        self._client = client
        self._current_url: str | None = first_url
        self._buffer: deque[EventDTO] = deque()

    def aiter(self) -> EventsPaginator:
        return self

    def __aiter__(self) -> EventsPaginator:
        return self

    async def anext(self) -> EventDTO:
        if not self._buffer:
            if self._current_url is None:
                raise StopAsyncIteration
            page = await self._client.events_page(self._current_url)
            self._buffer = deque(page.results)
            self._current_url = page.next
        if not self._buffer:
            raise StopAsyncIteration
        return self._buffer.popleft()

    async def __anext__(self) -> EventDTO:
        return await self.anext()
