from __future__ import annotations

from uuid import UUID

from pydantic import BaseModel, Field

EMAIL_PATTERN = r'^[^@\s]+@[^@\s]+\.[^@\s]+$'


class TicketCreateRequest(BaseModel):
    """Запрос на регистрацию (POST /api/tickets)."""

    event_id: UUID
    first_name: str = Field(min_length=1)
    last_name: str = Field(min_length=1)
    email: str = Field(pattern=EMAIL_PATTERN)
    seat: str = Field(min_length=1)


class TicketCreateResponse(BaseModel):
    """Ответ на создание билета (POST /api/tickets)."""

    ticket_id: str


class CancelTicketResponse(BaseModel):
    """Ответ на отмену регистрации (DELETE /api/tickets/{ticket_id})."""

    success: bool


class SeatsResponse(BaseModel):
    """Свободные места события (GET /api/events/{event_id}/seats).

    available_seats — имя ключа ровно по ТЗ; в отличие от провайдера,
    в ответе всегда есть event_id (эхо id из пути).
    """

    event_id: str
    available_seats: list[str]
