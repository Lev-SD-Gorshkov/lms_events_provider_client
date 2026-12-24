from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock
from uuid import UUID, uuid4

import pytest

from app.provider.dto import SeatsDTO, TicketDTO
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
)
from app.repositories.protocols import EventRepository, TicketRepository
from app.services.cache import SeatsCacheProtocol
from app.services.create_ticket import CreateTicketUsecase
from app.services.exceptions import (
    EventNotFound,
    EventUnexpectedStatus,
    ProviderCommunicationError,
    ProviderUnavailableError,
    ValidationError,
)


def _event(**overrides: object) -> MagicMock:
    event = MagicMock()
    event.status = 'published'
    event.registration_deadline = datetime(2027, 1, 1, tzinfo=UTC)
    for key, value in overrides.items():
        setattr(event, key, value)
    return event


def _ticket_id() -> str:
    return str(uuid4())


@pytest.mark.asyncio
async def test_create_ticket_success() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    ticket_id = _ticket_id()

    client = MagicMock()
    client.register = AsyncMock(return_value=TicketDTO(ticket_id=ticket_id))

    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())

    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.upsert_by_ticket_id = AsyncMock()

    cache = MagicMock(spec=SeatsCacheProtocol)
    cache.get_or_fetch = AsyncMock(return_value=['A1', 'A2'])

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    result = await usecase.create(
        event_id=event_id,
        first_name='Ivan',
        last_name='Petrov',
        email='ivan@example.com',
        seat='A1',
    )

    assert result == ticket_id
    event_repo.get_by_id.assert_called_once_with(event_id)
    cache.get_or_fetch.assert_called_once()
    client.register.assert_called_once_with(
        str(event_id), 'Ivan', 'Petrov', 'ivan@example.com', 'A1'
    )
    ticket_repo.upsert_by_ticket_id.assert_called_once_with(
        event_id=event_id,
        ticket_id=UUID(ticket_id),
        seat='A1',
        email='ivan@example.com',
        first_name='Ivan',
        last_name='Petrov',
    )


@pytest.mark.asyncio
async def test_create_ticket_event_not_found() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=None)
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(EventNotFound):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    client.register.assert_not_called()
    assert ticket_repo.upsert_by_ticket_id.call_count == 0
    cache.get_or_fetch.assert_not_called()


@pytest.mark.asyncio
async def test_create_ticket_event_not_published() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event(status='new'))
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(EventUnexpectedStatus):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    client.register.assert_not_called()
    assert ticket_repo.upsert_by_ticket_id.call_count == 0
    cache.get_or_fetch.assert_not_called()


@pytest.mark.asyncio
async def test_create_ticket_registration_deadline_passed() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(
        return_value=_event(registration_deadline=datetime(2020, 1, 1, tzinfo=UTC))
    )
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(EventUnexpectedStatus):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    client.register.assert_not_called()
    assert ticket_repo.upsert_by_ticket_id.call_count == 0
    cache.get_or_fetch.assert_not_called()


@pytest.mark.asyncio
async def test_create_ticket_seat_not_available() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)
    cache.get_or_fetch = AsyncMock(return_value=['A1', 'A2'])

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(ValidationError):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='B1',
        )
    client.register.assert_not_called()
    assert ticket_repo.upsert_by_ticket_id.call_count == 0


@pytest.mark.asyncio
async def test_create_ticket_provider_error_on_register() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    client.register = AsyncMock(side_effect=EventsProviderError('provider exploded'))
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)
    cache.get_or_fetch = AsyncMock(return_value=['A1'])

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(ProviderUnavailableError, match='provider exploded'):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    assert ticket_repo.upsert_by_ticket_id.call_count == 0


@pytest.mark.asyncio
async def test_create_ticket_unexpected_error_propagates() -> None:
    """Неизвестная ошибка пробрасывается как есть — не маскируется под 5xx."""
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    client.register = AsyncMock(side_effect=RuntimeError('unexpected'))
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)
    cache.get_or_fetch = AsyncMock(return_value=['A1'])

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(RuntimeError, match='unexpected'):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    assert ticket_repo.upsert_by_ticket_id.call_count == 0


@pytest.mark.asyncio
async def test_create_ticket_provider_auth_error_on_register() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    client.register = AsyncMock(side_effect=EventsProviderAuthError('auth failed'))
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)
    cache = MagicMock(spec=SeatsCacheProtocol)
    cache.get_or_fetch = AsyncMock(return_value=['A1'])

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(ProviderCommunicationError):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    assert ticket_repo.upsert_by_ticket_id.call_count == 0


@pytest.mark.asyncio
async def test_create_ticket_provider_error_on_fetch_seats() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    client.seats = AsyncMock(side_effect=EventsProviderError('seats unavailable'))

    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)

    cache = MagicMock(spec=SeatsCacheProtocol)

    async def get_or_fetch(key, fetcher):
        return await fetcher()

    cache.get_or_fetch = AsyncMock(side_effect=get_or_fetch)

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    with pytest.raises(ProviderUnavailableError):
        await usecase.create(
            event_id=event_id,
            first_name='Ivan',
            last_name='Petrov',
            email='ivan@example.com',
            seat='A1',
        )
    client.register.assert_not_called()
    assert ticket_repo.upsert_by_ticket_id.call_count == 0


@pytest.mark.asyncio
async def test_create_ticket_fetcher_calls_client_seats() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client = MagicMock()
    ticket_id = _ticket_id()
    client.register = AsyncMock(return_value=TicketDTO(ticket_id=ticket_id))
    client.seats = AsyncMock(return_value=SeatsDTO(seats=['A1', 'A2']))

    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event())
    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.upsert_by_ticket_id = AsyncMock()

    cache = MagicMock(spec=SeatsCacheProtocol)

    async def get_or_fetch(key, fetcher):
        return await fetcher()

    cache.get_or_fetch = AsyncMock(side_effect=get_or_fetch)

    usecase = CreateTicketUsecase(client, event_repo, ticket_repo, cache)
    result = await usecase.create(
        event_id=event_id,
        first_name='Ivan',
        last_name='Petrov',
        email='ivan@example.com',
        seat='A1',
    )

    client.seats.assert_called_once_with(str(event_id))
    assert result == ticket_id
