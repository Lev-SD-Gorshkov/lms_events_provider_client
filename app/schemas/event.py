from __future__ import annotations

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.statuses import EventStatus


class PlaceResponse(BaseModel):
    """Справочные данные места (в ответе списка событий)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    city: str
    address: str


class PlaceDetailResponse(PlaceResponse):
    """Данные места в детальном ответе события — с шаблоном мест."""

    seats_pattern: str | None = None


class EventResponse(BaseModel):
    """Событие в списке (GET /api/events)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    place: PlaceResponse
    event_time: datetime
    registration_deadline: datetime
    status: EventStatus
    number_of_visitors: int


class EventDetailsResponse(EventResponse):
    """Детальное описание события (GET /api/events/{event_id})."""

    place: PlaceDetailResponse


class EventsPageResponse(BaseModel):
    """Страница событий (GET /events). count — общее число, next/previous — курсоры."""

    count: int
    next: str | None
    previous: str | None
    results: list[EventResponse]
