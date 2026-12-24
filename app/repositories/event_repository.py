from __future__ import annotations

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.event import Event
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

    async def upsert(self, dto: EventDTO) -> Event:
        """Вставить или обновить событие вместе со связанным местом."""
        stmt = (
            insert(Event)
            .values(self._event_values(dto))
            .on_conflict_do_update(
                index_elements=[Event.id],
                set_={col: self._event_values(dto)[col] for col in _EVENT_UPDATABLE},
            )
            .returning(Event)
        )
        async with self._session_factory() as session:
            result = await session.scalars(stmt)
            event = result.one()
            await session.commit()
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
