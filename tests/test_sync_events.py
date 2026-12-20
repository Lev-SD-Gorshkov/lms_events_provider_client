from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.provider.dto import EventDTO, EventsPageDTO
from app.repositories.protocols import (
    EventRepository,
    PlaceRepository,
    SyncMetadataRepository,
)
from app.services.sync_events import DEFAULT_LAST_CHANGED_AT, SyncEventsUsecase


def _make_event(
    id: str = 'e1',
    changed_at: datetime | None = None,
) -> EventDTO:
    changed_at = changed_at or datetime(2026, 1, 1, tzinfo=UTC)
    return EventDTO.model_validate(
        {
            'id': id,
            'name': f'Event {id}',
            'place': {
                'id': 'p1',
                'name': 'Venue',
                'city': 'City',
                'address': 'Address',
                'seats_pattern': None,
                'changed_at': '2026-01-01T00:00:00+00:00',
                'created_at': '2026-01-01T00:00:00+00:00',
            },
            'event_time': '2026-06-01T18:00:00+00:00',
            'registration_deadline': '2026-06-01T23:59:59+00:00',
            'status': 'published',
            'number_of_visitors': 50,
            'changed_at': changed_at.isoformat() if changed_at else None,
            'created_at': '2026-01-01T00:00:00+00:00',
            'status_changed_at': changed_at.isoformat() if changed_at else None,
        }
    )


def _make_page(results: list[EventDTO], next_url: str | None) -> EventsPageDTO:
    return EventsPageDTO(
        results=results,
        next=next_url,
        previous=None,
    )


def _make_client(
    pages: list[EventsPageDTO],
    first_url: str = 'http://example.com/api/events/?changed_at=2000-01-01',
) -> MagicMock:
    client = MagicMock()
    client.first_events_url.return_value = first_url
    page_iterator = iter(pages)
    page_end = EventsPageDTO(results=[], next=None)

    def side_effect(_url: str) -> EventsPageDTO:
        return next(page_iterator, page_end)

    client.events_page = AsyncMock(side_effect=side_effect)
    return client


@pytest.mark.asyncio
async def test_sync_empty_meta_and_no_events() -> None:
    client = _make_client(pages=[])
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=None)
    meta_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    assert event_repo.upsert.await_count == 0
    assert place_repo.upsert.await_count == 0

    statuses = [c.kwargs['sync_status'] for c in meta_repo.upsert.call_args_list]
    assert statuses == ['running', 'success']
    assert (
        meta_repo.upsert.call_args_list[1].kwargs['last_changed_at']
        == DEFAULT_LAST_CHANGED_AT
    )


@pytest.mark.asyncio
async def test_sync_uses_meta_last_changed_at() -> None:
    meta_last = datetime(2026, 5, 1, tzinfo=UTC)
    meta = MagicMock()
    meta.last_changed_at = meta_last
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=meta)
    meta_repo.upsert = AsyncMock()

    client = _make_client(
        pages=[], first_url='http://example.com/api/events/?changed_at=2026-05-01'
    )
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    client.first_events_url.assert_called_once_with('2026-05-01')
    running_call = meta_repo.upsert.call_args_list[0].kwargs
    assert running_call['last_changed_at'] == meta_last


@pytest.mark.asyncio
async def test_sync_upserts_place_before_event_per_event() -> None:
    e1 = _make_event(id='e1')
    e2 = _make_event(id='e2')
    pages = [_make_page([e1, e2], None)]
    client = _make_client(pages=pages)
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=None)
    meta_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    assert event_repo.upsert.await_count == 2
    assert place_repo.upsert.await_count == 2
    assert event_repo.upsert.call_args_list[0].args[0] is e1
    assert event_repo.upsert.call_args_list[1].args[0] is e2


@pytest.mark.asyncio
async def test_sync_max_changed_at_across_events() -> None:
    early = datetime(2026, 1, 1, tzinfo=UTC)
    late = datetime(2026, 6, 1, tzinfo=UTC)
    e1 = _make_event(id='e1', changed_at=early)
    e2 = _make_event(id='e2', changed_at=late)
    pages = [_make_page([e1, e2], None)]
    client = _make_client(pages=pages)
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=None)
    meta_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    success_call = meta_repo.upsert.call_args_list[1].kwargs
    assert success_call['last_changed_at'] == late


@pytest.mark.asyncio
async def test_sync_empty_iter_keeps_old_changed_at() -> None:
    meta_last = datetime(2026, 5, 1, tzinfo=UTC)
    meta = MagicMock()
    meta.last_changed_at = meta_last
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=meta)
    meta_repo.upsert = AsyncMock()

    client = _make_client(pages=[])
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    success_call = meta_repo.upsert.call_args_list[1].kwargs
    assert success_call['last_changed_at'] == meta_last


@pytest.mark.asyncio
async def test_sync_provider_error_sets_error_and_raises() -> None:
    client = MagicMock()
    client.first_events_url.return_value = 'base'

    def fail(_url: str) -> None:
        raise RuntimeError('provider exploded')

    client.events_page = AsyncMock(side_effect=fail)
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=None)
    meta_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)

    with pytest.raises(RuntimeError, match='provider exploded'):
        await usecase.run()

    error_call = meta_repo.upsert.call_args_list[1].kwargs
    assert error_call['sync_status'] == 'error'
    assert error_call['last_changed_at'] == DEFAULT_LAST_CHANGED_AT


@pytest.mark.asyncio
async def test_sync_meta_with_none_last_changed_at_uses_default() -> None:
    meta = MagicMock()
    meta.last_changed_at = None
    meta_repo = MagicMock(spec=SyncMetadataRepository)
    meta_repo.get = AsyncMock(return_value=meta)
    meta_repo.upsert = AsyncMock()

    client = _make_client(pages=[])
    event_repo = MagicMock(spec=EventRepository)
    event_repo.upsert = AsyncMock()
    place_repo = MagicMock(spec=PlaceRepository)
    place_repo.upsert = AsyncMock()

    usecase = SyncEventsUsecase(client, event_repo, place_repo, meta_repo)
    await usecase.run()

    client.first_events_url.assert_called_once_with('2000-01-01')
    running_call = meta_repo.upsert.call_args_list[0].kwargs
    assert running_call['last_changed_at'] == DEFAULT_LAST_CHANGED_AT
