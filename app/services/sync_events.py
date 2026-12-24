from __future__ import annotations

import logging
from datetime import UTC, datetime

from app.provider.client import EventsProviderClient
from app.provider.paginator import EventsPaginator
from app.repositories.protocols import (
    EventRepository,
    PlaceRepository,
    SyncMetadataRepository,
)
from app.statuses import SyncStatus

logger = logging.getLogger(__name__)

DEFAULT_LAST_CHANGED_AT = datetime(2000, 1, 1, tzinfo=UTC)


class SyncEventsUsecase:
    """Синхронизация событий и мест из внешнего провайдера в локальную БД.

    Забирает список изменённых событий через EventsPaginator,
    апсёрсит места и события, обновляет метку sync_meta.
    """

    def __init__(
        self,
        client: EventsProviderClient,
        event_repo: EventRepository,
        place_repo: PlaceRepository,
        sync_meta_repo: SyncMetadataRepository,
    ) -> None:
        self._client = client
        self._event_repo = event_repo
        self._place_repo = place_repo
        self._sync_meta_repo = sync_meta_repo

    async def run(self) -> None:
        meta = await self._sync_meta_repo.get()
        changed_at = DEFAULT_LAST_CHANGED_AT

        if meta is not None and meta.last_changed_at is not None:
            changed_at = meta.last_changed_at

        await self._sync_meta_repo.upsert(
            last_sync_time=datetime.now(UTC),
            last_changed_at=changed_at,
            sync_status=SyncStatus.RUNNING,
        )

        try:
            max_changed_at = await self._sync_events(changed_at)
        except Exception:
            await self._sync_meta_repo.upsert(
                last_sync_time=datetime.now(UTC),
                last_changed_at=changed_at,
                sync_status=SyncStatus.ERROR,
            )
            logger.exception('Sync failed, last changed at %s', changed_at)
            raise

        await self._sync_meta_repo.upsert(
            last_sync_time=datetime.now(UTC),
            last_changed_at=(
                max_changed_at if max_changed_at is not None else changed_at
            ),
            sync_status=SyncStatus.SUCCESS,
        )

    async def _sync_events(self, changed_at: datetime) -> datetime | None:
        max_changed_at = None

        paginator = EventsPaginator(
            client=self._client,
            first_url=self._client.first_events_url(changed_at.strftime('%Y-%m-%d')),
        )
        async for event in paginator:
            await self._place_repo.upsert(event.place)
            await self._event_repo.upsert(event)

            if event.changed_at is not None:
                if max_changed_at is None or event.changed_at > max_changed_at:
                    max_changed_at = event.changed_at

        return max_changed_at
