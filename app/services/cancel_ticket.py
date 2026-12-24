from __future__ import annotations

from uuid import UUID

from app.provider.client import EventsProviderClient
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
    EventsProviderNotFound,
)
from app.repositories.protocols import TicketRepository
from app.services.exceptions import (
    ProviderCommunicationError,
    ProviderUnavailableError,
    TicketNotFound,
)


class CancelTicketUsecase:
    """Отмена регистрации: удаление у провайдера и из локальной БД."""

    def __init__(
        self,
        client: EventsProviderClient,
        ticket_repo: TicketRepository,
    ) -> None:
        self._client = client
        self._ticket_repo = ticket_repo

    async def cancel(self, ticket_id: UUID) -> dict[str, bool]:
        ticket = await self._ticket_repo.get_by_id(ticket_id)
        if ticket is None:
            raise TicketNotFound(f'Ticket {ticket_id} not found')

        try:
            await self._client.unregister(str(ticket.event_id), str(ticket_id))
        except EventsProviderNotFound as exc:
            raise TicketNotFound(f'Ticket {ticket_id} not found at provider') from exc
        except EventsProviderAuthError as exc:
            raise ProviderCommunicationError(
                f'Provider auth error while cancelling ticket: {exc}'
            ) from exc
        except EventsProviderError as exc:
            raise ProviderUnavailableError(
                f'Provider error while cancelling ticket: {exc}'
            ) from exc

        await self._ticket_repo.delete(ticket_id)
        return {'success': True}
