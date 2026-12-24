from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.statuses import EventStatus


class PlaceDTO(BaseModel):
    id: str
    name: str
    city: str
    address: str
    seats_pattern: str | None
    changed_at: datetime
    created_at: datetime


class EventDTO(BaseModel):
    id: str
    name: str
    place: PlaceDTO
    event_time: datetime
    registration_deadline: datetime
    status: EventStatus
    number_of_visitors: int
    changed_at: datetime
    created_at: datetime
    status_changed_at: datetime | None = None


class EventsPageDTO(BaseModel):
    next: str | None = None
    previous: str | None = None
    results: list[EventDTO]


class SeatsDTO(BaseModel):
    seats: list[str]


class TicketDTO(BaseModel):
    ticket_id: str


class UnregisterDTO(BaseModel):
    success: bool
