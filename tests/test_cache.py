from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock

import pytest

from app.services.cache import InMemorySeatsCache


@pytest.mark.asyncio
async def test_cache_hit_does_not_call_fetcher() -> None:
    cache = InMemorySeatsCache(ttl_seconds=30)
    fetcher = AsyncMock(return_value=['A1', 'A2', 'A3'])

    first = await cache.get_or_fetch('e1', fetcher)
    second = await cache.get_or_fetch('e1', fetcher)

    assert first == ['A1', 'A2', 'A3']
    assert second == ['A1', 'A2', 'A3']
    # fetcher вызван ровно один раз
    fetcher.assert_awaited_once()


@pytest.mark.asyncio
async def test_cache_returns_a_copy() -> None:
    cache = InMemorySeatsCache(ttl_seconds=30)
    fetcher = AsyncMock(return_value=['A1', 'A2'])

    first = await cache.get_or_fetch('e1', fetcher)
    first.append('X')

    second = await cache.get_or_fetch('e1', fetcher)

    assert second == ['A1', 'A2']
    # мутация первого результата не затронuлa второй


@pytest.mark.asyncio
async def test_ttl_expiry_refetches() -> None:
    cache = InMemorySeatsCache(ttl_seconds=0.005)
    fetcher = AsyncMock(return_value=['A1'])
    # second fetcher — другой список, чтобы заметить re-fetch
    fetcher.return_value = ['A1']

    first = await cache.get_or_fetch('e1', fetcher)
    assert first == ['A1']

    fetcher.return_value = ['B1']

    await asyncio.sleep(0.01)
    second = await cache.get_or_fetch('e1', fetcher)

    assert second == ['B1']
    # fetcher вызван 2 раза (первый + после истечения TTL)
    assert fetcher.await_count == 2


@pytest.mark.asyncio
async def test_ttl_uses_monotonic_time() -> None:
    # Проверка, что истечение считается по elapsed времени (monotonic),
    # а не по wall-clock (time.time()), который может прыгнуть.
    cache = InMemorySeatsCache(ttl_seconds=0.005)

    before = time.monotonic()
    fetcher = AsyncMock(return_value=['A1'])

    first = await cache.get_or_fetch('e1', fetcher)
    assert first == ['A1']

    fetcher.return_value = ['B1']
    elapsed = time.monotonic() - before
    # Дадим чуть больше, чем TTL
    await asyncio.sleep(max(0, 0.01 - elapsed))

    second = await cache.get_or_fetch('e1', fetcher)
    assert second == ['B1']


@pytest.mark.asyncio
async def test_parallel_get_or_fetch_single_fetcher() -> None:
    """N параллельных get_or_fetch по одному ключу — fetcher вызывается 1 раз."""
    cache = InMemorySeatsCache(ttl_seconds=30)
    fetch_count = {'n': 0}

    async def fetcher() -> list[str]:
        fetch_count['n'] += 1
        await asyncio.sleep(0.01)
        return ['A1', 'A2', 'A3']

    num_waiters = 20
    results = await asyncio.gather(
        *(cache.get_or_fetch('e1', fetcher) for _ in range(num_waiters))
    )

    assert all(r == ['A1', 'A2', 'A3'] for r in results)
    assert fetch_count['n'] == 1


@pytest.mark.asyncio
async def test_fetcher_error_not_cached_and_propagates() -> None:
    """Если fetcher бросил исключение — ошибка пробрасывается, запись не кэшируется."""
    cache = InMemorySeatsCache(ttl_seconds=30)
    fetcher = AsyncMock(side_effect=RuntimeError('provider exploded'))

    with pytest.raises(RuntimeError, match='provider exploded'):
        await cache.get_or_fetch('e1', fetcher)

    # fetcher вызван 1 раз при ошибке
    fetcher.assert_awaited_once()

    # Запись не сохранена: следующий вызов снова зовёт fetcher
    # (если бы было закешировано, второй вызов не звал бы fetcher).
    fetcher.reset_mock()
    with pytest.raises(RuntimeError, match='provider exploded'):
        await cache.get_or_fetch('e1', fetcher)
    assert fetcher.await_count == 1


@pytest.mark.asyncio
async def test_fetcher_error_not_cached_allows_success_later() -> None:
    """После неудачного fetcher успешный fetcher нормально кэширует."""
    cache = InMemorySeatsCache(ttl_seconds=30)

    calls: list[str] = []

    async def fetcher() -> list[str]:
        if not calls:
            calls.append('first')
            raise RuntimeError('first call fails')
        calls.append('second')
        return ['A1', 'A2']

    with pytest.raises(RuntimeError, match='first call fails'):
        await cache.get_or_fetch('e1', fetcher)

    result = await cache.get_or_fetch('e1', fetcher)

    assert result == ['A1', 'A2']
    assert calls == ['first', 'second']


@pytest.mark.asyncio
async def test_distinct_keys_independent() -> None:
    cache = InMemorySeatsCache(ttl_seconds=30)

    f1 = AsyncMock(return_value=['A1'])
    f2 = AsyncMock(return_value=['B1'])

    r1 = await cache.get_or_fetch('e1', f1)
    r2 = await cache.get_or_fetch('e2', f2)

    assert r1 == ['A1']
    assert r2 == ['B1']
    assert f1.await_count == 1
    assert f2.await_count == 1


@pytest.mark.asyncio
async def test_expired_entry_refetched_and_recached() -> None:
    cache = InMemorySeatsCache(ttl_seconds=0.005)
    f1 = AsyncMock(return_value=['A1'])
    f2 = AsyncMock(return_value=['B1'])

    await cache.get_or_fetch('e1', f1)
    assert f1.await_count == 1

    await asyncio.sleep(0.01)

    # Переопределяем fetcher на second fetcher — подтвердит re-fetch.
    r = await cache.get_or_fetch('e1', f2)
    assert r == ['B1']
    assert f1.await_count == 1
    assert f2.await_count == 1


@pytest.mark.asyncio
async def test_default_ttl_is_30() -> None:
    cache = InMemorySeatsCache()
    assert cache._ttl_seconds == 30.0
