from __future__ import annotations

from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from app.models.event import Event
from app.models.place import Place
from app.models.sync_meta import SyncMeta
from app.models.ticket import Ticket
from app.provider.dto import EventDTO, PlaceDTO
from app.statuses import SyncStatus


@runtime_checkable
class EventRepository(Protocol):
    async def upsert(self, dto: EventDTO) -> Event: ...

    async def get_by_id(self, event_id: UUID) -> Event | None: ...

    async def count_filtered(self, date_from: str | None) -> int: ...

    async def get_page(
        self, date_from: str | None, offset: int, limit: int
    ) -> list[Event]: ...


@runtime_checkable
class PlaceRepository(Protocol):
    async def upsert(self, dto: PlaceDTO) -> Place: ...


@runtime_checkable
class TicketRepository(Protocol):
    async def upsert_by_ticket_id(
        self,
        event_id: UUID,
        ticket_id: UUID,
        seat: str,
        email: str,
        first_name: str,
        last_name: str,
    ) -> Ticket: ...

    async def get_by_id(self, ticket_id: UUID) -> Ticket | None: ...

    async def delete(self, ticket_id: UUID) -> int: ...


@runtime_checkable
class SyncMetadataRepository(Protocol):
    async def get(self) -> SyncMeta | None: ...

    async def upsert(
        self,
        last_sync_time: datetime,
        last_changed_at: datetime | None,
        sync_status: SyncStatus,
    ) -> SyncMeta: ...


__all__ = [
    'EventRepository',
    'PlaceRepository',
    'TicketRepository',
    'SyncMetadataRepository',
]
