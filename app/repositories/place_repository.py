from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.place import Place
from app.provider.dto import PlaceDTO

_PLACE_UPDATABLE = ('name', 'city', 'address', 'seats_pattern', 'changed_at')


class SqlAlchemyPlaceRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def _place_values(self, dto: PlaceDTO) -> dict[str, object]:
        return {
            'id': UUID(dto.id),
            'name': dto.name,
            'city': dto.city,
            'address': dto.address,
            'seats_pattern': dto.seats_pattern,
            'changed_at': dto.changed_at,
            'created_at': dto.created_at,
        }

    async def upsert(self, dto: PlaceDTO) -> Place:
        """Вставить или обновить место по id."""
        values = self._place_values(dto)
        stmt = (
            insert(Place)
            .values(values)
            .on_conflict_do_update(
                index_elements=[Place.id],
                set_={col: values[col] for col in _PLACE_UPDATABLE},
            )
        )
        async with self._session_factory() as session:
            await session.execute(stmt)
            await session.commit()
            result = await session.scalars(
                select(Place).where(Place.id == UUID(dto.id))
            )
            place = result.first()
        assert place is not None
        return place
