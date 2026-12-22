from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.provider.client import EventsProviderClient
from app.provider.dto import EventsPageDTO, SeatsDTO, TicketDTO
from app.provider.errors import (
    EventsProviderAuthError,
    EventsProviderError,
    EventsProviderNotFound,
)


class FakeTransport(httpx.AsyncBaseTransport):
    """Мок-транспорт: хранит запрошенные URL и отдаёт заранее заданные ответы.

    Подменяет реальный транспорт httpx, чтобы httpx сам мог обрабатывать
    редиректы (3xx с Location) в рамках одного запроса клиента.
    """

    def __init__(self, responses: dict[str, httpx.Response]) -> None:
        self._responses = responses
        self.requests: list[str] = []

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        response = self._responses.get(url)
        if response is None:
            return httpx.Response(404)
        return response


@pytest.fixture
def client() -> EventsProviderClient:
    return EventsProviderClient(
        base_url='https://api.example.com', api_key='my-secret-key'
    )


def _make_response(
    status_code: int, json_body: dict | None = None, text: str = ''
) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.text = text
    if json_body is not None:
        response.json = MagicMock(return_value=json_body)
    return response


@pytest.mark.asyncio
async def test_events_page_success(client: EventsProviderClient) -> None:
    """Успешный запрос: 200, возвращает EventsPageDTO."""
    mock_response = _make_response(
        200,
        {'next': None, 'previous': None, 'results': []},
    )
    with patch.object(
        client._client, 'request', return_value=mock_response
    ) as mock_req:
        result = await client.events_page(
            'https://api.example.com/api/events/?changed_at=2026-12-17'
        )

    assert isinstance(result, EventsPageDTO)
    assert result.next is None
    assert len(result.results) == 0
    mock_req.assert_called_once_with(
        'GET',
        'https://api.example.com/api/events/?changed_at=2026-12-17',
        json=None,
    )


@pytest.mark.asyncio
async def test_events_page_follows_http_to_https_redirect(
    client: EventsProviderClient,
) -> None:
    """Проверка follow_redirects=True: 308 с Location на http-URL,
    валидный EventsPageDTO на целевом https-URL → события возвращаются
    без исключений."""
    base = 'http://api.example.com/api/events/?changed_at=2026-12-17'
    target = 'https://api.example.com/api/events/?changed_at=2026-12-17'
    page = {'next': None, 'previous': None, 'results': []}

    transport = FakeTransport(
        {
            base: httpx.Response(
                308,
                headers={'location': target},
            ),
            target: httpx.Response(200, json=page),
        }
    )
    client._client._transport = transport

    result = await client.events_page(base)

    assert isinstance(result, EventsPageDTO)
    assert result.next is None
    assert len(result.results) == 0
    # httpx должен сначала зайти на http-URL, а затем на целевой https-URL.
    assert transport.requests == [base, target]


@pytest.mark.asyncio
async def test_seats_success(client: EventsProviderClient) -> None:
    """Успешный запрос seats: возвращаетSeatsDTO с ключом seats."""
    mock_response = _make_response(200, {'seats': ['A1', 'A2', 'B1']})
    with patch.object(client._client, 'request', return_value=mock_response):
        result = await client.seats('event-123')

    assert isinstance(result, SeatsDTO)
    assert result.seats == ['A1', 'A2', 'B1']


@pytest.mark.asyncio
async def test_register_success(client: EventsProviderClient) -> None:
    """Успешная регистрация: 201, возвращает ticket_id."""
    mock_response = _make_response(201, {'ticket_id': 'tk-456'})
    with patch.object(
        client._client, 'request', return_value=mock_response
    ) as mock_req:
        result = await client.register('ev-1', 'John', 'Doe', 'j@example.com', 'A1')

    assert isinstance(result, TicketDTO)
    assert result.ticket_id == 'tk-456'
    mock_req.assert_called_once_with(
        'POST',
        '/api/events/ev-1/register/',
        json={
            'first_name': 'John',
            'last_name': 'Doe',
            'email': 'j@example.com',
            'seat': 'A1',
        },
    )


@pytest.mark.asyncio
async def test_unregister_success(client: EventsProviderClient) -> None:
    """Успешный unregister: 200, success=True."""
    mock_response = _make_response(200, {'success': True})
    with patch.object(client._client, 'request', return_value=mock_response):
        result = await client.unregister('ev-1', 'tk-456')

    assert result.success is True


@pytest.mark.asyncio
async def test_auth_error_401(client: EventsProviderClient) -> None:
    """HTTP 401 → EventsProviderAuthError, без retry."""
    mock_response = _make_response(401, text='Unauthorized')
    with patch.object(
        client._client, 'request', return_value=mock_response
    ) as mock_req:
        with pytest.raises(EventsProviderAuthError):
            await client.events_page(
                'https://api.example.com/api/events/?changed_at=2026-01-01'
            )

    mock_req.assert_called_once()


@pytest.mark.asyncio
async def test_auth_error_403(client: EventsProviderClient) -> None:
    """HTTP 403 → EventsProviderAuthError."""
    mock_response = _make_response(403, text='Forbidden')
    with patch.object(client._client, 'request', return_value=mock_response):
        with pytest.raises(EventsProviderAuthError):
            await client.seats('ev-1')


@pytest.mark.asyncio
async def test_not_found_404(client: EventsProviderClient) -> None:
    """HTTP 404 → EventsProviderNotFound, без retry."""
    mock_response = _make_response(404, text='Not Found')
    with patch.object(
        client._client, 'request', return_value=mock_response
    ) as mock_req:
        with pytest.raises(EventsProviderNotFound):
            await client.seats('nonexistent')

    mock_req.assert_called_once()


@pytest.mark.asyncio
async def test_retry_on_500_then_success(
    client: EventsProviderClient, no_sleep: None
) -> None:
    """500, затем 200 → retry работает, вернёт результат."""
    r500 = _make_response(500, text='Internal Server Error')
    r200 = _make_response(200, {'seats': ['A1']})
    with patch.object(client._client, 'request', side_effect=[r500, r200]) as mock_req:
        result = await client.seats('ev-1')

    assert result.seats == ['A1']
    assert mock_req.call_count == 2


@pytest.mark.asyncio
async def test_retry_on_429_then_success(
    client: EventsProviderClient, no_sleep: None
) -> None:
    """429, затем 200 → retry на rate limit."""
    r429 = _make_response(429, text='Too Many Requests')
    r200 = _make_response(200, {'seats': ['A1']})
    with patch.object(client._client, 'request', side_effect=[r429, r200]) as mock_req:
        result = await client.seats('ev-1')

    assert result.seats == ['A1']
    assert mock_req.call_count == 2


@pytest.mark.asyncio
async def test_retry_exhausted_5xx(
    client: EventsProviderClient,
    no_sleep: None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """500 трижды → EventsProviderError после исчерпания retry."""
    r500 = _make_response(500, text='Internal Server Error')
    sleep_mock = AsyncMock()
    monkeypatch.setattr(asyncio, 'sleep', sleep_mock)
    with patch.object(client._client, 'request', side_effect=[r500, r500, r500]):
        with pytest.raises(EventsProviderError, match='Server error after 3 attempts'):
            await client.seats('ev-1')
    assert sleep_mock.await_count == 2


@pytest.mark.asyncio
async def test_transport_error_retry_then_success(
    client: EventsProviderClient, no_sleep: None
) -> None:
    """httpx.TransportError, затем 200 → retry."""
    r200 = _make_response(200, {'seats': ['A1']})
    with patch.object(
        client._client, 'request', side_effect=[httpx.ConnectTimeout('timeout'), r200]
    ) as mock_req:
        result = await client.seats('ev-1')

    assert result.seats == ['A1']
    assert mock_req.call_count == 2


@pytest.mark.asyncio
async def test_transport_error_exhausted(client: EventsProviderClient) -> None:
    """httpx.TransportError трижды → EventsProviderError."""
    with patch.object(
        client._client,
        'request',
        side_effect=[
            httpx.ConnectTimeout('timeout'),
            httpx.ConnectTimeout('timeout'),
            httpx.ConnectTimeout('timeout'),
        ],
    ):
        with pytest.raises(
            EventsProviderError, match='TransportError after 3 attempts'
        ):
            await client.seats('ev-1')


@pytest.mark.asyncio
async def test_other_4xx_no_retry(client: EventsProviderClient) -> None:
    """Прочие 4xx (400, 405) → EventsProviderError, без retry."""
    for bad_code in (400, 405, 410):
        mock_response = _make_response(bad_code, text=f'Error {bad_code}')
        with patch.object(
            client._client, 'request', return_value=mock_response
        ) as mock_req:
            with pytest.raises(EventsProviderError):
                await client.seats('ev-1')
        mock_req.assert_called_once()


def test_api_key_header_in_client_init() -> None:
    """Заголовок x-api-key передаётся при инициализации клиента."""
    client = EventsProviderClient(
        base_url='https://api.example.com', api_key='secret-key'
    )
    assert client._client.headers['x-api-key'] == 'secret-key'


def test_base_url_stripped(client: EventsProviderClient) -> None:
    """base_url без trailing slash."""
    assert client._base_url == 'https://api.example.com'


def test_first_events_url_format(client: EventsProviderClient) -> None:
    """Формат даты %Y-%m-%d в first_events_url."""
    url = client.first_events_url('2026-12-17')
    assert url == 'https://api.example.com/api/events/?changed_at=2026-12-17'
    # Строгий формат: только YYYY-MM-DD
    assert '/api/events/?changed_at=' in url
    assert len(url.rsplit('=', 1)[1]) == 10
    year, month, day = url.rsplit('=', 1)[1].split('-')
    assert len(year) == 4
    assert len(month) == 2
    assert len(day) == 2


@pytest.mark.asyncio
async def test_aclose_closes_httpx_client(client: EventsProviderClient) -> None:
    """aclose() закрывает httpx.AsyncClient."""
    mock_aclose = AsyncMock()
    client._client.aclose = mock_aclose
    await client.aclose()
    mock_aclose.assert_called_once()
