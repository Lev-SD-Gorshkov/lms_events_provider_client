from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.provider.dto import SeatsDTO
from app.repositories.protocols import EventRepository
from app.services.cache import SeatsCacheProtocol
from app.services.exceptions import EventNotFound, EventUnexpectedStatus
from app.services.get_seats import GetSeatsUsecase


def _event(status: str = 'published') -> MagicMock:
    event = MagicMock()
    event.status = status
    return event


def _make_mocks(status: str = 'published') -> tuple[MagicMock, MagicMock, MagicMock]:
    client = MagicMock()
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event(status))
    cache = MagicMock(spec=SeatsCacheProtocol)
    return client, event_repo, cache


@pytest.mark.asyncio
async def test_get_seats_success() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client, event_repo, cache = _make_mocks()
    cache.get_or_fetch = AsyncMock(return_value=['A1', 'A3'])

    usecase = GetSeatsUsecase(client, event_repo, cache)
    result = await usecase.get_seats(event_id)

    assert result == ['A1', 'A3']
    event_repo.get_by_id.assert_awaited_once_with(event_id)
    cache.get_or_fetch.assert_awaited_once()
    args = cache.get_or_fetch.await_args.args
    assert args[0] == str(event_id)
    assert callable(args[1])
    client.seats.assert_not_called()


@pytest.mark.asyncio
async def test_get_seats_event_not_found() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client, event_repo, cache = _make_mocks()
    event_repo.get_by_id = AsyncMock(return_value=None)

    usecase = GetSeatsUsecase(client, event_repo, cache)
    with pytest.raises(EventNotFound, match=str(event_id)):
        await usecase.get_seats(event_id)

    cache.get_or_fetch.assert_not_called()
    client.seats.assert_not_called()


@pytest.mark.asyncio
async def test_get_seats_not_published() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client, event_repo, cache = _make_mocks(status='new')

    usecase = GetSeatsUsecase(client, event_repo, cache)
    with pytest.raises(EventUnexpectedStatus):
        await usecase.get_seats(event_id)

    cache.get_or_fetch.assert_not_called()
    client.seats.assert_not_called()


@pytest.mark.asyncio
async def test_get_seats_fetcher_calls_client_seats() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client, event_repo, cache = _make_mocks()
    client.seats = AsyncMock(return_value=SeatsDTO(seats=['A1', 'A2']))

    async def get_or_fetch(key, fetcher):
        return await fetcher()

    cache.get_or_fetch = AsyncMock(side_effect=get_or_fetch)

    usecase = GetSeatsUsecase(client, event_repo, cache)
    result = await usecase.get_seats(event_id)

    client.seats.assert_awaited_once_with(str(event_id))
    assert result == ['A1', 'A2']


@pytest.mark.asyncio
async def test_get_seats_provider_error_propagates() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    client, event_repo, cache = _make_mocks()
    client.seats = AsyncMock(side_effect=RuntimeError('provider exploded'))

    async def get_or_fetch(key, fetcher):
        return await fetcher()

    cache.get_or_fetch = AsyncMock(side_effect=get_or_fetch)

    usecase = GetSeatsUsecase(client, event_repo, cache)
    with pytest.raises(RuntimeError, match='provider exploded'):
        await usecase.get_seats(event_id)
