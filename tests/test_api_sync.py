"""Тесты POST /api/sync/trigger.

Юзкейс подменяется через app.dependency_overrides на mock
(spec=SyncEventsUsecase), run — AsyncMock.

Lifespan не выполняется (ASGITransport) — поэтому app.state.sync_tasks
заполняется вручную в фикстуре. Без этой строки хендлер упадёт с
AttributeError.
"""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import httpx
import pytest

from app.api.dependencies import get_sync_events_usecase
from app.main import app
from app.services.sync_events import SyncEventsUsecase

TEST_HOST = 'test.local'


@pytest.fixture
def client():
    """Клиент ASGI-приложения без выполнения лайфспана.

    app.state.sync_tasks заполняется вручную: без этой строки
    хендлер упадёт с AttributeError.
    """
    app.state.sync_tasks = set()
    c = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url=f'http://{TEST_HOST}',
    )
    yield c
    asyncio.run(c.aclose())
    app.dependency_overrides.clear()


@pytest.fixture
def sync_mock(client) -> MagicMock:
    """Mock-юзкейс синхронизации с dependency_overrides."""
    usecase = MagicMock(spec=SyncEventsUsecase)
    usecase.run = AsyncMock()
    app.dependency_overrides[get_sync_events_usecase] = lambda: usecase
    return usecase


async def _drain_tasks() -> None:
    """Дождать все задачи из app.state.sync_tasks."""
    tasks = list(app.state.sync_tasks)
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.asyncio
async def test_trigger_sync_returns_started(client, sync_mock) -> None:
    response = await client.post('/api/sync/trigger')
    assert response.status_code == 200
    assert response.json() == {'status': 'started'}
    await _drain_tasks()


@pytest.mark.asyncio
async def test_trigger_sync_calls_run_once(client, sync_mock) -> None:
    await client.post('/api/sync/trigger')
    await _drain_tasks()
    sync_mock.run.assert_called_once_with()


@pytest.mark.asyncio
async def test_trigger_sync_adds_task_to_state(client, sync_mock) -> None:
    await client.post('/api/sync/trigger')
    assert len(app.state.sync_tasks) == 1
    await _drain_tasks()


@pytest.mark.asyncio
async def test_trigger_sync_run_failure_still_200(client, sync_mock) -> None:
    sync_mock.run.side_effect = RuntimeError('boom')
    response = await client.post('/api/sync/trigger')
    assert response.status_code == 200
    assert response.json() == {'status': 'started'}
    await _drain_tasks()
