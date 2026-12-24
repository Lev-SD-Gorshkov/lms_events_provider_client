"""Тесты API событий.

Покрыты: GET /api/events, GET /api/events/{event_id},
GET /api/events/{event_id}/seats.

Юзкейсы заменяются через app.dependency_overrides на моки (unittest.mock).
Реальная БД не используется. Лайфспан не выполняется (ASGITransport) —
это норма, app.state наполнять не нужно: через overrides до него не
доходят.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest

from app.api.dependencies import (
    get_get_event_details_usecase,
    get_get_events_usecase,
    get_get_seats_usecase,
)
from app.main import app
from app.services.exceptions import (
    EventNotFound,
    EventUnexpectedStatus,
    ValidationError,
)

TEST_HOST = 'test.local'


def _place(seats_pattern: str | None = None) -> SimpleNamespace:
    return SimpleNamespace(
        id=str(uuid4()),
        name='Venue',
        city='City',
        address='1 Street',
        seats_pattern=seats_pattern,
    )


def _event() -> SimpleNamespace:
    return SimpleNamespace(
        id=str(uuid4()),
        name='Event',
        place=_place(),
        event_time=datetime(2026, 2, 1, 18, 0, tzinfo=UTC),
        registration_deadline=datetime(2026, 1, 25, 23, 59, tzinfo=UTC),
        status='published',
        number_of_visitors=42,
    )


def _details_event(seats_pattern: str = 'A') -> SimpleNamespace:
    event = _event()
    event.place = _place(seats_pattern=seats_pattern)
    return event


@pytest.fixture
def client():
    """Клиент ASGI-приложения без выполнения лайфспана."""
    c = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=f'http://{TEST_HOST}',
    )
    yield c
    asyncio.run(c.aclose())
    app.dependency_overrides.clear()


@pytest.fixture
def get_events_mock(client) -> MagicMock:
    usecase = MagicMock()
    app.dependency_overrides[get_get_events_usecase] = lambda: usecase
    return usecase


@pytest.fixture
def get_event_details_mock(client) -> MagicMock:
    usecase = MagicMock()
    app.dependency_overrides[get_get_event_details_usecase] = lambda: usecase
    return usecase


@pytest.fixture
def get_seats_mock(client) -> MagicMock:
    usecase = MagicMock()
    app.dependency_overrides[get_get_seats_usecase] = lambda: usecase
    return usecase


@pytest.mark.asyncio
async def test_get_events_happy_path(client, get_events_mock) -> None:
    events = [_event()]
    count = 1
    get_events_mock.get_events = AsyncMock(return_value=(events, count))

    response = await client.get('/api/events')
    assert response.status_code == 200

    body = response.json()
    assert {'count', 'next', 'previous', 'results'}.issubset(body.keys())
    assert body['count'] == 1
    assert body['count'] >= len(body['results'])
    assert body['next'] is None
    assert body['previous'] is None

    result = body['results'][0]
    assert result['id'] == events[0].id
    assert result['name'] == events[0].name
    assert result['place'] == {
        'id': events[0].place.id,
        'name': events[0].place.name,
        'city': events[0].place.city,
        'address': events[0].place.address,
    }
    assert result['event_time'] == '2026-02-01T18:00:00Z'
    assert result['registration_deadline'] == '2026-01-25T23:59:00Z'
    assert result['status'] == events[0].status
    assert result['number_of_visitors'] == events[0].number_of_visitors


@pytest.mark.asyncio
async def test_get_events_page2_previous_contains_page1(
    client, get_events_mock
) -> None:
    get_events_mock.get_events = AsyncMock(return_value=([_event()], 3))

    response = await client.get('/api/events?page=2&page_size=1')
    assert response.status_code == 200

    body = response.json()
    assert body['count'] == 3
    assert body['previous'] is not None
    assert 'page=1' in body['previous']
    assert 'page_size=1' in body['previous']
    assert body['next'] is not None
    assert 'page=3' in body['next']
    assert 'page_size=1' in body['next']


@pytest.mark.asyncio
async def test_get_events_last_page_next_is_none(client, get_events_mock) -> None:
    # offset = 2, page_size = 2, count = 3: offset + page_size >= count.
    get_events_mock.get_events = AsyncMock(return_value=([_event(), _event()], 3))

    response = await client.get('/api/events?page=2&page_size=2')
    assert response.status_code == 200

    body = response.json()
    assert body['next'] is None
    assert body['previous'] is not None


@pytest.mark.asyncio
async def test_get_events_first_page_previous_is_none_next_exists(
    client, get_events_mock
) -> None:
    # count > page_size (20), offset = 0: offset + page_size < count → next есть.
    get_events_mock.get_events = AsyncMock(return_value=([_event()], 25))

    response = await client.get('/api/events')
    assert response.status_code == 200

    body = response.json()
    assert body['previous'] is None
    assert body['next'] is not None


@pytest.mark.asyncio
async def test_get_events_date_from_passed_to_usecase(client, get_events_mock) -> None:
    get_events_mock.get_events = AsyncMock(return_value=([_event()], 1))

    response = await client.get('/api/events?date_from=2026-01-01')
    assert response.status_code == 200
    get_events_mock.get_events.assert_called_once_with(1, 20, '2026-01-01')


@pytest.mark.asyncio
async def test_get_event_details_not_found_404(client, get_event_details_mock) -> None:
    get_event_details_mock.get_event_details = AsyncMock(side_effect=EventNotFound())

    response = await client.get(f'/api/events/{uuid4()}')
    assert response.status_code == 404
    assert 'detail' in response.json()
    assert isinstance(response.json()['detail'], str)


@pytest.mark.asyncio
async def test_get_event_details_success_place_has_seats_pattern(
    client, get_event_details_mock
) -> None:
    event = _details_event(seats_pattern='1,2,3')
    get_event_details_mock.get_event_details = AsyncMock(return_value=event)

    response = await client.get(f'/api/events/{uuid4()}')
    assert response.status_code == 200
    body = response.json()
    assert body['place']['seats_pattern'] == '1,2,3'
    assert body['id'] == event.id


@pytest.mark.asyncio
async def test_get_seats_success(client, get_seats_mock) -> None:
    event_id = uuid4()
    get_seats_mock.get_seats = AsyncMock(return_value=['A-1', 'B-2'])

    response = await client.get(f'/api/events/{event_id}/seats')
    assert response.status_code == 200

    body = response.json()
    assert body['event_id'] == str(event_id)
    assert body['available_seats'] == ['A-1', 'B-2']


@pytest.mark.asyncio
async def test_get_seats_unexpected_status_409(client, get_seats_mock) -> None:
    get_seats_mock.get_seats = AsyncMock(side_effect=EventUnexpectedStatus())

    response = await client.get(f'/api/events/{uuid4()}/seats')
    assert response.status_code == 409
    assert 'detail' in response.json()
    assert isinstance(response.json()['detail'], str)


@pytest.mark.asyncio
async def test_get_events_domain_validation_error_422(client, get_events_mock) -> None:
    # Доменное ValidationError из юзкейса — хендлер мапит в 422.
    get_events_mock.get_events = AsyncMock(side_effect=ValidationError('bad'))

    response = await client.get('/api/events')
    assert response.status_code == 422
    assert 'detail' in response.json()
    assert isinstance(response.json()['detail'], str)


@pytest.mark.asyncio
async def test_get_events_page_zero_request_validation_422(
    client, get_events_mock
) -> None:
    # Штатный RequestValidationError от FastAPI, юзкейс не вызван.
    response = await client.get('/api/events?page=0')
    assert response.status_code == 422
    get_events_mock.get_events.assert_not_called()
    assert isinstance(response.json()['detail'], list)


@pytest.mark.asyncio
async def test_get_events_invalid_date_from_request_validation_422(
    client, get_events_mock
) -> None:
    response = await client.get('/api/events?date_from=not-a-date')
    assert response.status_code == 422
    get_events_mock.get_events.assert_not_called()
    assert isinstance(response.json()['detail'], list)


@pytest.mark.asyncio
async def test_get_event_details_invalid_uuid_path_422(
    client, get_event_details_mock
) -> None:
    response = await client.get('/api/events/not-a-uuid')
    assert response.status_code == 422
    get_event_details_mock.get_event_details.assert_not_called()
    assert isinstance(response.json()['detail'], list)


@pytest.mark.asyncio
async def test_get_seats_invalid_uuid_path_422(client, get_seats_mock) -> None:
    response = await client.get('/api/events/not-a-uuid/seats')
    assert response.status_code == 422
    get_seats_mock.get_seats.assert_not_called()
    assert isinstance(response.json()['detail'], list)
