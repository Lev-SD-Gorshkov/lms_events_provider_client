from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.event import Event
from app.models.place import Place
from app.provider.dto import EventDTO

_EVENT_UPDATABLE = (
    'place_id',
    'name',
    'event_time',
    'registration_deadline',
    'status',
    'number_of_visitors',
    'changed_at',
    'status_changed_at',
)
_PLACE_UPDATABLE = ('name', 'city', 'address', 'seats_pattern', 'changed_at')


class SqlAlchemyEventRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def _event_values(self, dto: EventDTO) -> dict[str, object]:
        return {
            'id': UUID(dto.id),
            'place_id': UUID(dto.place.id),
            'name': dto.name,
            'event_time': dto.event_time,
            'registration_deadline': dto.registration_deadline,
            'status': dto.status,
            'number_of_visitors': dto.number_of_visitors,
            'changed_at': dto.changed_at,
            'created_at': dto.created_at,
            'status_changed_at': (
                dto.status_changed_at
                if dto.status_changed_at is not None
                else dto.changed_at
            ),
        }

    def _place_values(self, dto: EventDTO) -> dict[str, object]:
        place = dto.place
        return {
            'id': UUID(place.id),
            'name': place.name,
            'city': place.city,
            'address': place.address,
            'seats_pattern': place.seats_pattern,
            'changed_at': place.changed_at,
            'created_at': place.created_at,
        }

    def _upsert_place_stmt(self, dto: EventDTO):
        values = self._place_values(dto)
        return (
            insert(Place)
            .values(values)
            .on_conflict_do_update(
                index_elements=[Place.id],
                set_={col: values[col] for col in _PLACE_UPDATABLE},
            )
        )

    def _upsert_event_stmt(self, dto: EventDTO):
        values = self._event_values(dto)
        return (
            insert(Event)
            .values(values)
            .on_conflict_do_update(
                index_elements=[Event.id],
                set_={col: values[col] for col in _EVENT_UPDATABLE},
            )
        )

    async def upsert(self, dto: EventDTO) -> Event:
        """Вставить или обновить событие вместе со связанным местом."""
        async with self._session_factory() as session:
            await session.execute(self._upsert_place_stmt(dto))
            await session.execute(self._upsert_event_stmt(dto))
            await session.commit()
            result = await session.scalars(
                select(Event).where(Event.id == UUID(dto.id))
            )
            event = result.first()
        assert event is not None
        return event

    async def get_by_id(self, event_id: UUID) -> Event | None:
        async with self._session_factory() as session:
            result = await session.scalars(select(Event).where(Event.id == event_id))
            return result.first()

    async def count_filtered(self, date_from: str | None) -> int:
        async with self._session_factory() as session:
            query = select(func.count()).select_from(Event)
            if date_from is not None:
                query = query.where(
                    Event.event_time >= datetime.fromisoformat(date_from)
                )
            row = (await session.execute(query)).scalar_one()
        return int(row)

    async def get_page(
        self, date_from: str | None, offset: int, limit: int
    ) -> list[Event]:
        async with self._session_factory() as session:
            query = select(Event).order_by(Event.event_time, Event.id)
            if date_from is not None:
                query = query.where(
                    Event.event_time >= datetime.fromisoformat(date_from)
                )
            query = query.offset(offset).limit(limit)
            result = await session.scalars(query)
            return list(result)
