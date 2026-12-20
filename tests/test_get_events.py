from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.models.event import Event
from app.repositories.protocols import EventRepository
from app.services.exceptions import ValidationError
from app.services.get_events import GetEventsUsecase


def _event(event_id: UUID | None = None) -> MagicMock:
    event = MagicMock(spec=Event)
    if event_id is not None:
        event.id = event_id
    return event


@pytest.mark.asyncio
async def test_get_events_success_first_page() -> None:
    event_repo = MagicMock(spec=EventRepository)
    event_repo.count_filtered = AsyncMock(return_value=42)
    event_repo.get_page = AsyncMock(return_value=[_event(), _event()])

    usecase = GetEventsUsecase(event_repo)
    events, count = await usecase.get_events(page=1, page_size=10, date_from=None)

    assert len(events) == 2
    assert count == 42
    event_repo.count_filtered.assert_called_once_with(None)
    event_repo.get_page.assert_called_once_with(None, 0, 10)


@pytest.mark.asyncio
async def test_get_events_success_second_page_offset() -> None:
    event_repo = MagicMock(spec=EventRepository)
    event_repo.count_filtered = AsyncMock(return_value=100)
    event_repo.get_page = AsyncMock(return_value=[_event(), _event(), _event()])

    usecase = GetEventsUsecase(event_repo)
    events, count = await usecase.get_events(page=2, page_size=10, date_from=None)

    assert len(events) == 3
    assert count == 100
    event_repo.get_page.assert_called_once_with(None, 10, 10)


@pytest.mark.asyncio
async def test_get_events_with_date_from() -> None:
    date_from = '2025-01-15'
    event_repo = MagicMock(spec=EventRepository)
    event_repo.count_filtered = AsyncMock(return_value=5)
    event_repo.get_page = AsyncMock(return_value=[_event()])

    usecase = GetEventsUsecase(event_repo)
    events, count = await usecase.get_events(page=3, page_size=20, date_from=date_from)

    assert len(events) == 1
    assert count == 5
    event_repo.count_filtered.assert_called_once_with(date_from)
    event_repo.get_page.assert_called_once_with(date_from, 40, 20)


@pytest.mark.asyncio
async def test_get_events_page_less_than_one_raises() -> None:
    event_repo = MagicMock(spec=EventRepository)
    usecase = GetEventsUsecase(event_repo)

    with pytest.raises(ValidationError, match='page must be >= 1'):
        await usecase.get_events(page=0, page_size=10, date_from=None)
    event_repo.count_filtered.assert_not_called()
    event_repo.get_page.assert_not_called()


@pytest.mark.asyncio
async def test_get_events_page_size_less_than_one_raises() -> None:
    event_repo = MagicMock(spec=EventRepository)
    usecase = GetEventsUsecase(event_repo)

    with pytest.raises(ValidationError, match='page_size must be >= 1'):
        await usecase.get_events(page=1, page_size=0, date_from=None)
    event_repo.count_filtered.assert_not_called()
    event_repo.get_page.assert_not_called()


@pytest.mark.asyncio
async def test_get_events_empty_results() -> None:
    event_repo = MagicMock(spec=EventRepository)
    event_repo.count_filtered = AsyncMock(return_value=0)
    event_repo.get_page = AsyncMock(return_value=[])

    usecase = GetEventsUsecase(event_repo)
    events, count = await usecase.get_events(page=1, page_size=20, date_from=None)

    assert events == []
    assert count == 0
    event_repo.get_page.assert_called_once_with(None, 0, 20)
