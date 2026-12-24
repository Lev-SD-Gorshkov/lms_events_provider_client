from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.provider.dto import UnregisterDTO
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
    EventsProviderNotFound,
)
from app.repositories.protocols import TicketRepository
from app.services.cancel_ticket import CancelTicketUsecase
from app.services.exceptions import (
    ProviderCommunicationError,
    ProviderUnavailableError,
    TicketNotFound,
)


def _ticket(**overrides: object) -> MagicMock:
    ticket = MagicMock()
    ticket.event_id = UUID('11111111-1111-1111-1111-111111111111')
    for key, value in overrides.items():
        setattr(ticket, key, value)
    return ticket


@pytest.mark.asyncio
async def test_cancel_ticket_success() -> None:
    ticket_id = UUID('22222222-2222-2222-2222-222222222222')
    event_id = UUID('11111111-1111-1111-1111-111111111111')

    client = MagicMock()
    client.unregister = AsyncMock(return_value=UnregisterDTO(success=True))

    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.get_by_id = AsyncMock(return_value=_ticket(event_id=event_id))
    ticket_repo.delete = AsyncMock(return_value=1)

    usecase = CancelTicketUsecase(client, ticket_repo)
    result = await usecase.cancel(ticket_id)

    assert result == {'success': True}
    ticket_repo.get_by_id.assert_called_once_with(ticket_id)
    client.unregister.assert_called_once_with(str(event_id), str(ticket_id))
    ticket_repo.delete.assert_called_once_with(ticket_id)


@pytest.mark.asyncio
async def test_cancel_ticket_not_found() -> None:
    ticket_id = UUID('22222222-2222-2222-2222-222222222222')

    client = MagicMock()
    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.get_by_id = AsyncMock(return_value=None)

    usecase = CancelTicketUsecase(client, ticket_repo)
    with pytest.raises(TicketNotFound):
        await usecase.cancel(ticket_id)

    client.unregister.assert_not_called()
    assert ticket_repo.delete.call_count == 0


@pytest.mark.asyncio
async def test_cancel_ticket_provider_not_found() -> None:
    ticket_id = UUID('22222222-2222-2222-2222-222222222222')

    client = MagicMock()
    client.unregister = AsyncMock(side_effect=EventsProviderNotFound('not found'))

    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.get_by_id = AsyncMock(return_value=_ticket())

    usecase = CancelTicketUsecase(client, ticket_repo)
    with pytest.raises(TicketNotFound):
        await usecase.cancel(ticket_id)

    assert ticket_repo.delete.call_count == 0


@pytest.mark.asyncio
async def test_cancel_ticket_provider_auth_error() -> None:
    ticket_id = UUID('22222222-2222-2222-2222-222222222222')

    client = MagicMock()
    client.unregister = AsyncMock(side_effect=EventsProviderAuthError('auth failed'))

    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.get_by_id = AsyncMock(return_value=_ticket())

    usecase = CancelTicketUsecase(client, ticket_repo)
    with pytest.raises(ProviderCommunicationError):
        await usecase.cancel(ticket_id)

    assert ticket_repo.delete.call_count == 0


@pytest.mark.asyncio
async def test_cancel_ticket_provider_error() -> None:
    ticket_id = UUID('22222222-2222-2222-2222-222222222222')

    client = MagicMock()
    client.unregister = AsyncMock(side_effect=EventsProviderError('provider exploded'))

    ticket_repo = MagicMock(spec=TicketRepository)
    ticket_repo.get_by_id = AsyncMock(return_value=_ticket())

    usecase = CancelTicketUsecase(client, ticket_repo)
    with pytest.raises(ProviderUnavailableError):
        await usecase.cancel(ticket_id)

    assert ticket_repo.delete.call_count == 0
