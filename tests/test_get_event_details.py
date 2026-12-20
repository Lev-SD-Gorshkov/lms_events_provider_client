from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock
from uuid import UUID

import pytest

from app.models.event import Event
from app.repositories.protocols import EventRepository
from app.services.exceptions import EventNotFound
from app.services.get_event_details import GetEventDetailsUsecase


def _event(event_id: UUID | None = None) -> MagicMock:
    event = MagicMock(spec=Event)
    if event_id is not None:
        event.id = event_id
    return event


@pytest.mark.asyncio
async def test_get_event_details_success() -> None:
    event_id = UUID('11111111-1111-1111-1111-111111111111')
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=_event(event_id))

    usecase = GetEventDetailsUsecase(event_repo)
    event = await usecase.get_event_details(event_id)

    assert event.id == event_id
    event_repo.get_by_id.assert_called_once_with(event_id)


@pytest.mark.asyncio
async def test_get_event_details_not_found_raises() -> None:
    event_id = UUID('22222222-2222-2222-2222-222222222222')
    event_repo = MagicMock(spec=EventRepository)
    event_repo.get_by_id = AsyncMock(return_value=None)

    usecase = GetEventDetailsUsecase(event_repo)

    with pytest.raises(
        EventNotFound, match='Event 22222222-2222-2222-2222-222222222222 not found'
    ):
        await usecase.get_event_details(event_id)

    event_repo.get_by_id.assert_called_once_with(event_id)
