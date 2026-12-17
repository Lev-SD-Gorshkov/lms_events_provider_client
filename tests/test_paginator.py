from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock

import pytest

from app.provider.client import EventsProviderClient
from app.provider.dto import EventDTO, EventsPageDTO
from app.provider.paginator import EventsPaginator


def _make_event(
    event_id: str = 'ev-1',
    name: str = 'Test Event',
    status_changed_at: datetime | None = datetime(2026, 5, 15, tzinfo=UTC),
) -> EventDTO:
    return EventDTO.model_validate(
        {
            'id': event_id,
            'name': name,
            'place': {
                'id': 'place-1',
                'name': 'Venue',
                'city': 'City',
                'address': 'Address',
                'seats_pattern': None,
                'changed_at': '2026-01-01T00:00:00+00:00',
                'created_at': '2026-01-01T00:00:00+00:00',
            },
            'event_time': '2026-06-01T18:00:00+00:00',
            'registration_deadline': '2026-05-31T23:59:59+00:00',
            'status': 'published',
            'number_of_visitors': 50,
            'changed_at': '2026-05-15T12:00:00+00:00',
            'created_at': '2026-01-01T00:00:00+00:00',
            'status_changed_at': status_changed_at.isoformat()
            if status_changed_at
            else None,
        }
    )


def _make_page(event_ids: list[str], next_url: str | None = None) -> EventsPageDTO:
    return EventsPageDTO(
        next=next_url,
        previous=None,
        results=[_make_event(eid) for eid in event_ids],
    )


def test_paginator_aiter_returns_self() -> None:
    """aiter() возвращает сам объект."""
    client = EventsProviderClient('https://api.example.com', 'key')
    paginator = EventsPaginator(
        client, 'https://api.example.com/api/events/?changed_at=2026-01-01'
    )
    assert paginator.aiter() is paginator


@pytest.mark.asyncio
async def test_paginator_two_pages() -> None:
    """2 страницы: ходит по full URL из next, отдаёт все события."""
    client = EventsProviderClient('https://api.example.com', 'key')
    client.events_page = AsyncMock(
        side_effect=[
            _make_page(
                ['e1', 'e2'], next_url='https://api.example.com/api/events/?page=2'
            ),
            _make_page(['e3'], next_url=None),
        ]
    )

    paginator = EventsPaginator(
        client, 'https://api.example.com/api/events/?changed_at=2026-01-01'
    )

    events = []
    async for event in paginator:
        events.append(event.id)

    assert events == ['e1', 'e2', 'e3']
    assert client.events_page.call_count == 2

    # Ход по полному URL: первая итерация — first_url, вторая — next
    first_url = 'https://api.example.com/api/events/?changed_at=2026-01-01'
    next_url = 'https://api.example.com/api/events/?page=2'
    assert client.events_page.call_args_list[0].args[0] == first_url
    assert client.events_page.call_args_list[1].args[0] == next_url


@pytest.mark.asyncio
async def test_paginator_one_page() -> None:
    """1 страница: next=None, останавливается и не ходит в сеть повторно."""
    client = EventsProviderClient('https://api.example.com', 'key')
    client.events_page = AsyncMock(return_value=_make_page(['e1', 'e2'], next_url=None))

    paginator = EventsPaginator(
        client, 'https://api.example.com/api/events/?changed_at=2026-01-01'
    )

    events = [event.id async for event in paginator]
    assert events == ['e1', 'e2']
    client.events_page.assert_called_once()

    # повторное исчерпание — снова StopAsyncIteration, без нового запроса
    with pytest.raises(StopAsyncIteration):
        await paginator.anext()
    client.events_page.assert_called_once()


@pytest.mark.asyncio
async def test_paginator_zero_events() -> None:
    """0 событий: первая страница пустая, StopAsyncIteration сразу."""
    client = EventsProviderClient('https://api.example.com', 'key')
    client.events_page = AsyncMock(return_value=_make_page([], next_url=None))

    paginator = EventsPaginator(
        client, 'https://api.example.com/api/events/?changed_at=2026-01-01'
    )

    events = []
    async for event in paginator.aiter():
        events.append(event.id)

    assert events == []
    client.events_page.assert_called_once()


@pytest.mark.asyncio
async def test_paginator_empty_page_in_middle() -> None:
    """Пустая страница посередине: не бесит, дальше не ходит."""
    client = EventsProviderClient('https://api.example.com', 'key')
    client.events_page = AsyncMock(
        side_effect=[
            _make_page(['e1'], next_url='https://api.example.com/api/events/?page=2'),
            _make_page([], next_url=None),
        ]
    )

    paginator = EventsPaginator(
        client, 'https://api.example.com/api/events/?changed_at=2026-01-01'
    )

    events = []
    async for event in paginator.aiter():
        events.append(event.id)

    assert events == ['e1']
    assert client.events_page.call_count == 2
