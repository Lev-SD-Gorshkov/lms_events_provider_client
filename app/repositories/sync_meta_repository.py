from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.sync_meta import SyncMeta
from app.statuses import SyncStatus

_SYNC_META_ID = 1
_SYNC_META_UPDATABLE = ('last_sync_time', 'last_changed_at', 'sync_status')


class SqlAlchemySyncMetaRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    def _sync_meta_values(
        self,
        last_sync_time: datetime,
        sync_status: SyncStatus,
        last_changed_at: datetime | None,
    ) -> dict[str, object]:
        values = {
            'id': _SYNC_META_ID,
            'last_sync_time': last_sync_time,
            'last_changed_at': last_changed_at,
            'sync_status': sync_status,
        }
        return values

    async def upsert(
        self,
        last_sync_time: datetime,
        last_changed_at: datetime | None,
        sync_status: SyncStatus,
    ) -> SyncMeta:
        """Вставить или обновить единственную строку синк-метаданных."""
        values = self._sync_meta_values(last_sync_time, sync_status, last_changed_at)
        stmt = (
            insert(SyncMeta)
            .values(values)
            .on_conflict_do_update(
                index_elements=[SyncMeta.id],
                set_={col: values[col] for col in _SYNC_META_UPDATABLE},
            )
        )
        async with self._session_factory() as session:
            await session.execute(stmt)
            await session.commit()
            result = await session.scalars(
                select(SyncMeta).where(SyncMeta.id == _SYNC_META_ID)
            )
            meta = result.first()
        assert meta is not None
        return meta

    async def get(self) -> SyncMeta | None:
        """Вернуть единственную строку синк-метаданных."""
        async with self._session_factory() as session:
            result = await session.scalars(
                select(SyncMeta).where(SyncMeta.id == _SYNC_META_ID)
            )
            return result.first()
