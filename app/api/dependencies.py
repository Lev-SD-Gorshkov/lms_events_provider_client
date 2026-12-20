"""Зависимости для usecases (FastAPI-провайдеры).

Клиент (EventsProviderClient) и кэш мест берутся из request.app.state:
один httpx.AsyncClient и один SeatsCache на всё приложение.
Репозитории создаются из SessionMaker (app/db.py) на каждый запрос.
"""

from __future__ import annotations

from fastapi import Request

from app.db import SessionMaker
from app.provider.client import EventsProviderClient
from app.repositories.event_repository import SqlAlchemyEventRepository
from app.repositories.protocols import (
    EventRepository,
    TicketRepository,
)
from app.repositories.ticket_repository import SqlAlchemyTicketRepository
from app.services.cache import SeatsCacheProtocol
from app.services.cancel_ticket import CancelTicketUsecase
from app.services.create_ticket import CreateTicketUsecase
from app.services.get_event_details import GetEventDetailsUsecase
from app.services.get_events import GetEventsUsecase
from app.services.get_seats import GetSeatsUsecase

__all__ = [
    'get_cancel_ticket_usecase',
    'get_create_ticket_usecase',
    'get_get_event_details_usecase',
    'get_get_events_usecase',
    'get_get_seats_usecase',
]


def _event_repository() -> EventRepository:
    return SqlAlchemyEventRepository(session_factory=SessionMaker)


def _ticket_repository() -> TicketRepository:
    return SqlAlchemyTicketRepository(session_factory=SessionMaker)


def _provider_client(request: Request) -> EventsProviderClient:
    return request.app.state.client


def _seats_cache(request: Request) -> SeatsCacheProtocol:
    return request.app.state.seats_cache


def get_create_ticket_usecase(request: Request) -> CreateTicketUsecase:
    return CreateTicketUsecase(
        client=_provider_client(request),
        event_repo=_event_repository(),
        ticket_repo=_ticket_repository(),
        seats_cache=_seats_cache(request),
    )


def get_cancel_ticket_usecase(request: Request) -> CancelTicketUsecase:
    return CancelTicketUsecase(
        client=_provider_client(request),
        ticket_repo=_ticket_repository(),
    )


def get_get_events_usecase() -> GetEventsUsecase:
    return GetEventsUsecase(event_repo=_event_repository())


def get_get_event_details_usecase() -> GetEventDetailsUsecase:
    return GetEventDetailsUsecase(event_repo=_event_repository())


def get_get_seats_usecase(request: Request) -> GetSeatsUsecase:
    return GetSeatsUsecase(
        client=_provider_client(request),
        event_repo=_event_repository(),
        seats_cache=_seats_cache(request),
    )
