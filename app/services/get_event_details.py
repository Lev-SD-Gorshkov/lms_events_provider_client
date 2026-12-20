from __future__ import annotations

from uuid import UUID

from app.models.event import Event
from app.repositories.protocols import EventRepository
from app.services.exceptions import EventNotFound


class GetEventDetailsUsecase:
    """Получение подробностей события из локальной БД."""

    def __init__(self, event_repo: EventRepository) -> None:
        self._event_repo = event_repo

    async def get_event_details(self, event_id: UUID) -> Event:
        """Возвращает Event по id или бросает EventNotFound."""
        event = await self._event_repo.get_by_id(event_id)
        if event is None:
            raise EventNotFound(f'Event {event_id} not found')
        return event
