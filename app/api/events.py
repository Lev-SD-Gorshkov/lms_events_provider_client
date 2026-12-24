"""Роутер событий."""

from __future__ import annotations

from datetime import date
from typing import Annotated
from urllib.parse import urlencode, urljoin
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request

from app.api.dependencies import (
    get_get_event_details_usecase,
    get_get_events_usecase,
    get_get_seats_usecase,
)
from app.schemas import (
    EventDetailsResponse,
    EventResponse,
    EventsPageResponse,
    SeatsResponse,
)
from app.services.get_event_details import GetEventDetailsUsecase
from app.services.get_events import GetEventsUsecase
from app.services.get_seats import GetSeatsUsecase

GetEventsUsecaseDep = Annotated[GetEventsUsecase, Depends(get_get_events_usecase)]
GetEventDetailsUsecaseDep = Annotated[
    GetEventDetailsUsecase, Depends(get_get_event_details_usecase)
]
GetSeatsUsecaseDep = Annotated[GetSeatsUsecase, Depends(get_get_seats_usecase)]

router = APIRouter(prefix='/api')

EVENTS_PATH = '/api/events/'


def _page_url(
    base: str, page: int, page_size: int, date_from: date | None = None
) -> str:
    params: dict[str, int | str] = {'page': page, 'page_size': page_size}
    if date_from is not None:
        params['date_from'] = date_from.isoformat()
    return urljoin(f'{base}/', f'{EVENTS_PATH}?{urlencode(params)}')


@router.get('/events', response_model=EventsPageResponse)
async def get_events(
    usecase: GetEventsUsecaseDep,
    request: Request,
    page: int = Query(ge=1, default=1),
    page_size: int = Query(ge=1, default=20),
    date_from: date | None = None,
) -> EventsPageResponse:
    events, count = await usecase.get_events(
        page,
        page_size,
        date_from.isoformat() if date_from is not None else None,
    )

    offset = (page - 1) * page_size
    base = str(request.base_url).rstrip('/')
    next_url = None
    if offset + page_size < count:
        next_url = _page_url(base, page + 1, page_size, date_from)
    previous_url = None
    if page > 1:
        previous_url = _page_url(base, page - 1, page_size, date_from)

    return EventsPageResponse(
        count=count,
        next=next_url,
        previous=previous_url,
        results=[EventResponse.model_validate(event) for event in events],
    )


@router.get('/events/{event_id}', response_model=EventDetailsResponse)
async def get_event_details(
    event_id: UUID,
    usecase: GetEventDetailsUsecaseDep,
) -> EventDetailsResponse:
    event = await usecase.get_event_details(event_id)
    return EventDetailsResponse.model_validate(event)


@router.get('/events/{event_id}/seats', response_model=SeatsResponse)
async def get_seats(
    event_id: UUID,
    usecase: GetSeatsUsecaseDep,
) -> SeatsResponse:
    available_seats = await usecase.get_seats(event_id)
    return SeatsResponse(event_id=str(event_id), available_seats=available_seats)
