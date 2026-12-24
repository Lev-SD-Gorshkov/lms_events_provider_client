from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID

from app.provider.client import EventsProviderClient
from app.provider.dto import SeatsDTO
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
)
from app.repositories.protocols import EventRepository, TicketRepository
from app.services.cache import SeatsCacheProtocol
from app.services.exceptions import (
    EventNotFound,
    EventUnexpectedStatus,
    ProviderCommunicationError,
    ProviderUnavailableError,
    ValidationError,
)
from app.statuses import EventStatus


class CreateTicketUsecase:
    """Регистрация на событие: валидация, запись у провайдера, сохранение тикета."""

    def __init__(
        self,
        client: EventsProviderClient,
        event_repo: EventRepository,
        ticket_repo: TicketRepository,
        seats_cache: SeatsCacheProtocol,
    ) -> None:
        self._client = client
        self._event_repo = event_repo
        self._ticket_repo = ticket_repo
        self._seats_cache = seats_cache

    async def create(
        self,
        event_id: UUID,
        first_name: str,
        last_name: str,
        email: str,
        seat: str,
    ) -> str:
        event = await self._event_repo.get_by_id(event_id)
        if event is None:
            raise EventNotFound(f'Event {event_id} not found')

        if event.status != EventStatus.PUBLISHED:
            raise EventUnexpectedStatus(f'Event {event_id} is not published')

        if event.registration_deadline < datetime.now(UTC):
            raise EventUnexpectedStatus(
                f'Registration deadline passed for event {event_id}'
            )

        try:
            available = await self._seats_cache.get_or_fetch(
                str(event_id),
                lambda: self._fetch_available_seats(event_id),
            )
        except EventsProviderAuthError as exc:
            raise ProviderCommunicationError(
                f'Provider auth error while registering ticket: {exc}'
            ) from exc
        except EventsProviderError as exc:
            raise ProviderUnavailableError(
                f'Provider error while registering ticket: {exc}'
            ) from exc

        if seat not in available:
            raise ValidationError(
                f'Seat {seat!r} is not available for event {event_id}'
            )

        try:
            ticket = await self._client.register(
                str(event_id),
                first_name,
                last_name,
                email,
                seat,
            )
        except EventsProviderAuthError as exc:
            raise ProviderCommunicationError(
                f'Provider auth error while registering ticket: {exc}'
            ) from exc
        except EventsProviderError as exc:
            raise ProviderUnavailableError(
                f'Provider error while registering ticket: {exc}'
            ) from exc

        ticket_id = UUID(ticket.ticket_id)
        await self._ticket_repo.upsert_by_ticket_id(
            event_id=event_id,
            ticket_id=ticket_id,
            seat=seat,
            email=email,
            first_name=first_name,
            last_name=last_name,
        )
        return ticket.ticket_id

    async def _fetch_available_seats(self, event_id: UUID) -> list[str]:
        seats: SeatsDTO = await self._client.seats(str(event_id))
        return seats.seats
