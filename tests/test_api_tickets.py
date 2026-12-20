"""Тесты API тикетов.

Покрыты: POST /api/tickets, DELETE /api/tickets/{ticket_id}.

Юзкейсы заменяются через app.dependency_overrides на моки (unittest.mock).
Реальная БД не используется. Лайфспан не выполняется (ASGITransport) —
это норма, app.state наполнять не нужно: через overrides до него не
доходят.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import httpx
import pytest

from app.api.dependencies import (
    get_cancel_ticket_usecase,
    get_create_ticket_usecase,
)
from app.main import app
from app.services.exceptions import (
    BadRequestError,
    TicketNotFound,
    ValidationError,
)

TEST_HOST = 'test.local'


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
def create_usecase_mock(client) -> MagicMock:
    usecase = MagicMock()
    app.dependency_overrides[get_create_ticket_usecase] = lambda: usecase
    return usecase


@pytest.fixture
def cancel_usecase_mock(client) -> MagicMock:
    usecase = MagicMock()
    app.dependency_overrides[get_cancel_ticket_usecase] = lambda: usecase
    return usecase


def _valid_body(event_id: UUID | None = None) -> dict:
    if event_id is None:
        event_id = uuid4()
    return {
        'event_id': str(event_id),
        'first_name': 'Ivan',
        'last_name': 'Petrov',
        'email': 'ivan@example.co',
        'seat': 'A-1',
    }


@pytest.mark.asyncio
async def test_post_tickets_happy_path(client, create_usecase_mock) -> None:
    event_id = uuid4()
    returned_ticket_id = 'ticket-123'
    body = _valid_body(event_id=event_id)
    create_usecase_mock.create = AsyncMock(return_value=returned_ticket_id)

    response = await client.post('/api/tickets', json=body)
    assert response.status_code == 201
    assert response.json() == {'ticket_id': returned_ticket_id}
    create_usecase_mock.create.assert_called_once_with(
        event_id=event_id,
        first_name='Ivan',
        last_name='Petrov',
        email='ivan@example.co',
        seat='A-1',
    )


@pytest.mark.asyncio
async def test_post_tickets_empty_first_name_422(client, create_usecase_mock) -> None:
    body = {
        'event_id': str(uuid4()),
        'first_name': '',
        'last_name': 'Petrov',
        'email': 'ivan@example.co',
        'seat': 'A-1',
    }
    response = await client.post('/api/tickets', json=body)
    assert response.status_code == 422
    create_usecase_mock.create.assert_not_called()
    assert isinstance(response.json()['detail'], list)


@pytest.mark.asyncio
async def test_post_tickets_invalid_uuid_event_id_422(
    client, create_usecase_mock
) -> None:
    body = {
        'event_id': 'not-a-uuid',
        'first_name': 'Ivan',
        'last_name': 'Petrov',
        'email': 'ivan@example.co',
        'seat': 'A-1',
    }
    response = await client.post('/api/tickets', json=body)
    assert response.status_code == 422
    create_usecase_mock.create.assert_not_called()
    assert isinstance(response.json()['detail'], list)


@pytest.mark.asyncio
async def test_post_tickets_usecase_validation_error_422(
    client, create_usecase_mock
) -> None:
    create_usecase_mock.create = AsyncMock(side_effect=ValidationError('bad seat'))

    response = await client.post('/api/tickets', json=_valid_body())
    assert response.status_code == 422
    assert 'detail' in response.json()
    assert isinstance(response.json()['detail'], str)


@pytest.mark.asyncio
async def test_post_tickets_usecase_bad_request_error_400(
    client, create_usecase_mock
) -> None:
    create_usecase_mock.create = AsyncMock(side_effect=BadRequestError('bad provider'))

    response = await client.post('/api/tickets', json=_valid_body())
    assert response.status_code == 400
    assert 'detail' in response.json()
    assert isinstance(response.json()['detail'], str)


@pytest.mark.asyncio
async def test_delete_tickets_not_found_404(client, cancel_usecase_mock) -> None:
    ticket_id = uuid4()
    cancel_usecase_mock.cancel = AsyncMock(side_effect=TicketNotFound())

    response = await client.delete(f'/api/tickets/{ticket_id}')
    assert response.status_code == 404
    assert 'detail' in response.json()


@pytest.mark.asyncio
async def test_delete_tickets_success_200(client, cancel_usecase_mock) -> None:
    ticket_id = uuid4()
    cancel_usecase_mock.cancel = AsyncMock(return_value={'success': True})

    response = await client.delete(f'/api/tickets/{ticket_id}')
    assert response.status_code == 200
    assert response.json() == {'success': True}
    cancel_usecase_mock.cancel.assert_called_once_with(ticket_id)
