from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest

from app.repositories.sync_meta_repository import SqlAlchemySyncMetaRepository
from tests._repo_fixtures import (
    compile_params,
    compile_sql,
    extract_set_part,
    make_session_factory,
)


@pytest.mark.asyncio
async def test_sync_meta_upsert_execute_commit_select() -> None:
    """Upsert: insert, commit, select по id=1; значения уходят в нужные колонки."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    sync_time = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)
    last_changed = datetime(2026, 6, 1, 11, 55, 0, tzinfo=UTC)

    mock_meta = MagicMock()
    mock_meta.id = 1
    session.scalars.return_value.first.return_value = mock_meta

    result = await repo.upsert(sync_time, last_changed, 'success')

    assert result is mock_meta
    assert result.id == 1

    assert session.execute.await_count == 1
    stmt = session.execute.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    assert 'insert into sync_meta' in sql
    assert 'on conflict (id) do update' in sql
    set_part = extract_set_part(stmt)
    assert 'last_sync_time =' in set_part
    assert 'last_changed_at =' in set_part
    assert 'sync_status =' in set_part

    params = compile_params(stmt)
    assert params['last_sync_time'] == sync_time
    assert params['last_changed_at'] == last_changed
    assert params['sync_status'] == 'success'

    session.commit.assert_awaited_once()
    assert session.scalars.await_count == 1


@pytest.mark.asyncio
async def test_sync_meta_upsert_id_is_fixed() -> None:
    """id всегда 1, не входит в SET."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    sync_time = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(sync_time, None, 'running')

    stmt = session.execute.call_args_list[0].args[0]
    params = compile_params(stmt)
    sql = compile_sql(stmt).lower()

    assert params['id'] == 1
    assert 'set id' not in sql


@pytest.mark.asyncio
async def test_sync_meta_upsert_status_and_null_watermark() -> None:
    """sync_status передаётся как есть; last_changed_at может быть None."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    sync_time = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(sync_time, None, 'error')

    params = compile_params(session.execute.call_args_list[0].args[0])
    assert params['sync_status'] == 'error'
    assert params['last_changed_at'] is None


@pytest.mark.asyncio
async def test_sync_meta_get_returns_row() -> None:
    """get() возвращает строку meta."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    mock_meta = MagicMock()
    mock_meta.id = 1
    session.scalars.return_value.first.return_value = mock_meta

    result = await repo.get()
    assert result is not None
    assert result is mock_meta
    assert result.id == 1
    assert session.scalars.await_count == 1


@pytest.mark.asyncio
async def test_sync_meta_get_returns_none() -> None:
    """get(): строка не найдена → None."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    session.scalars.return_value.first.return_value = None

    assert await repo.get() is None


@pytest.mark.asyncio
async def test_sync_meta_upsert_asserts_not_none() -> None:
    """Если select вернёт None — AssertionError."""
    factory, session = make_session_factory()
    repo = SqlAlchemySyncMetaRepository(session_factory=factory)

    sync_time = datetime(2026, 6, 1, 12, 0, 0, tzinfo=UTC)

    session.scalars.return_value.first.return_value = None

    with pytest.raises(AssertionError):
        await repo.upsert(sync_time, None, 'success')
