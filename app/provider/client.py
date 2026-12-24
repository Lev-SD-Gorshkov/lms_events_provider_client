from __future__ import annotations

import asyncio
import logging
from typing import TypeVar
from urllib.parse import urlencode, urljoin

import httpx
from pydantic import BaseModel

from app.provider.dto import EventsPageDTO, SeatsDTO, TicketDTO, UnregisterDTO
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
    EventsProviderNotFound,
)

logger = logging.getLogger(__name__)

ModelT = TypeVar('ModelT', bound=BaseModel)

RETRYABLE_STATUSES = {429}


class EventsProviderClient:
    def __init__(self, base_url: str, api_key: str) -> None:
        self._base_url = base_url.rstrip('/')
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=httpx.Timeout(10.0),
            headers={'x-api-key': api_key},
            follow_redirects=True,
        )
        self._max_attempts = 3

    async def aclose(self) -> None:
        await self._client.aclose()

    def first_events_url(self, changed_at: str) -> str:
        params = urlencode({'changed_at': changed_at})
        return urljoin(
            f'{self._base_url}/',
            f'api/events/?{params}',
        )

    async def events_page(self, url: str) -> EventsPageDTO:
        return await self._request('GET', url, EventsPageDTO)

    async def seats(self, event_id: str) -> SeatsDTO:
        return await self._request('GET', f'/api/events/{event_id}/seats/', SeatsDTO)

    async def register(
        self, event_id: str, first_name: str, last_name: str, email: str, seat: str
    ) -> TicketDTO:
        payload = {
            'first_name': first_name,
            'last_name': last_name,
            'email': email,
            'seat': seat,
        }
        return await self._request(
            'POST', f'/api/events/{event_id}/register/', TicketDTO, payload=payload
        )

    async def unregister(self, event_id: str, ticket_id: str) -> UnregisterDTO:
        return await self._request(
            'DELETE',
            f'/api/events/{event_id}/unregister/',
            UnregisterDTO,
            payload={'ticket_id': ticket_id},
        )

    async def _request(
        self,
        method: str,
        path: str,
        response_model: type[ModelT],
        payload: dict | None = None,
    ) -> ModelT:
        for attempt in range(1, self._max_attempts + 1):
            try:
                response = await self._client.request(method, path, json=payload)
            except httpx.TransportError as exc:
                if attempt < self._max_attempts:
                    backoff = 2 ** (attempt - 1)
                    logger.warning(
                        'TransportError (%s), retry %d/%d in %ds',
                        exc,
                        attempt,
                        self._max_attempts,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
                    continue
                raise EventsProviderError(
                    f'TransportError after {attempt} attempts: {exc}'
                ) from exc
            if response.status_code in (401, 403):
                raise EventsProviderAuthError(
                    f'Auth error: {response.status_code} {response.text}'
                )
            if response.status_code == 404:
                raise EventsProviderNotFound(
                    f'Resource not found: {response.status_code} {response.text}'
                )
            if (
                response.status_code in RETRYABLE_STATUSES
                or response.status_code >= 500
            ):
                if attempt < self._max_attempts:
                    backoff = 2 ** (attempt - 1)
                    logger.warning(
                        'Server error %s, retry %d/%d in %ds',
                        response.status_code,
                        attempt,
                        self._max_attempts,
                        backoff,
                    )
                    await asyncio.sleep(backoff)
                    continue
                raise EventsProviderError(
                    f'Server error after {self._max_attempts} attempts: '
                    f'{response.status_code} {response.text}'
                )
            if response.status_code >= 400:
                raise EventsProviderError(
                    f'Client error: {response.status_code} {response.text}'
                )
            return response_model.model_validate(response.json())

        raise EventsProviderError('Unreachable state in retry loop')
