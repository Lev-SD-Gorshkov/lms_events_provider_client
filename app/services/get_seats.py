from __future__ import annotations

from uuid import UUID

from app.provider.client import EventsProviderClient
from app.provider.dto import SeatsDTO
from app.repositories.protocols import EventRepository
from app.services.cache import SeatsCacheProtocol
from app.services.exceptions import EventNotFound, EventUnexpectedStatus
from app.statuses import EventStatus


class GetSeatsUsecase:
    """Список свободных мест события через кэш (get_or_fetch)."""

    def __init__(
        self,
        client: EventsProviderClient,
        event_repo: EventRepository,
        seats_cache: SeatsCacheProtocol,
    ) -> None:
        self._client = client
        self._event_repo = event_repo
        self._seats_cache = seats_cache

    async def get_seats(self, event_id: UUID) -> list[str]:
        """Возвращает список свободных мест события (через кэш)."""
        event = await self._event_repo.get_by_id(event_id)
        if event is None:
            raise EventNotFound(f'Event {event_id} not found')

        if event.status != EventStatus.PUBLISHED:
            raise EventUnexpectedStatus(f'Event {event_id} is not published')

        return await self._seats_cache.get_or_fetch(
            str(event_id),
            lambda: self._fetch_available_seats(event_id),
        )

    async def _fetch_available_seats(self, event_id: UUID) -> list[str]:
        seats: SeatsDTO = await self._client.seats(str(event_id))
        return seats.seats
