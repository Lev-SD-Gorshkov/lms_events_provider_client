from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from app.provider.dto import EventDTO
from app.repositories.event_repository import SqlAlchemyEventRepository
from tests._repo_fixtures import (
    compile_params,
    compile_sql,
    extract_set_part,
    make_session_factory,
)


def _make_event_dto(
    event_id: str | None = None,
    place_id: str | None = None,
    event_time: str = '2026-06-01T18:00:00+00:00',
    registration_deadline: str = '2026-05-31T23:59:59+00:00',
    changed_at: str = '2026-05-15T12:00:00+00:00',
    created_at: str = '2026-01-01T00:00:00+00:00',
) -> EventDTO:
    return EventDTO.model_validate(
        {
            'id': event_id or str(uuid4()),
            'name': 'Test Event',
            'place': {
                'id': place_id or str(uuid4()),
                'name': 'Venue',
                'city': 'City',
                'address': 'Address',
                'seats_pattern': None,
                'changed_at': '2026-01-01T00:00:00+00:00',
                'created_at': '2026-01-01T00:00:00+00:00',
            },
            'event_time': event_time,
            'registration_deadline': registration_deadline,
            'status': 'published',
            'number_of_visitors': 50,
            'changed_at': changed_at,
            'created_at': created_at,
            'status_changed_at': changed_at,
        }
    )


@pytest.mark.asyncio
async def test_event_upsert_execute_commit_select() -> None:
    """Upsert: place upsert, event upsert, commit, select по id."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    dto = _make_event_dto()

    mock_event = MagicMock()
    mock_event.id = UUID(dto.id)
    mock_event.name = dto.name
    session.scalars.return_value.first.return_value = mock_event

    result = await repo.upsert(dto)

    assert result is mock_event
    assert result.id == UUID(dto.id)
    assert result.name == dto.name

    place_sql = compile_sql(session.execute.call_args_list[0].args[0]).lower()
    event_sql = compile_sql(session.execute.call_args_list[1].args[0]).lower()

    assert 'insert into places' in place_sql
    assert 'on conflict (id) do update' in place_sql
    assert 'insert into events' in event_sql
    assert 'on conflict (id) do update' in event_sql

    assert session.execute.await_count == 2
    session.commit.assert_awaited_once()
    assert session.scalars.await_count == 1


@pytest.mark.asyncio
async def test_event_upsert_updatable_columns_only() -> None:
    """Upsert места: все обновляемые колонки в set."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    dto = _make_event_dto()

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(dto)

    place_stmt = session.execute.call_args_list[0].args[0]
    event_stmt = session.execute.call_args_list[1].args[0]
    place_params = compile_params(place_stmt)
    event_params = compile_params(event_stmt)

    # place: обновляемые колонки есть, идентичность — нет
    place_set = extract_set_part(place_stmt)
    assert 'name =' in place_set
    assert 'city =' in place_set
    assert 'changed_at =' in place_set
    assert 'id =' not in place_set
    assert 'created_at =' not in place_set

    # event: status_changed_at в set, created_at в values, но не в set
    event_set = extract_set_part(event_stmt)
    assert 'status_changed_at =' in event_set
    assert 'created_at =' not in event_set
    assert 'created_at' in place_params  # values содержит created_at
    assert 'status_changed_at' in event_params


@pytest.mark.asyncio
async def test_event_upsert_status_changed_at_null_falls_back_to_changed_at() -> None:
    """status_changed_at=None → подставляется changed_at."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    dto = _make_event_dto()
    dto.status_changed_at = None

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(dto)

    event_stmt = session.execute.call_args_list[1].args[0]
    params = compile_params(event_stmt)
    assert params['status_changed_at'] == datetime.fromisoformat(
        '2026-05-15T12:00:00+00:00'
    )


@pytest.mark.asyncio
async def test_event_upsert_place_id_is_uuid() -> None:
    """Upsert места: id передан как UUID."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    dto = _make_event_dto()

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(dto)

    place_params = compile_params(session.execute.call_args_list[0].args[0])
    event_params = compile_params(session.execute.call_args_list[1].args[0])
    assert place_params['id'] == UUID(dto.place.id)
    assert isinstance(place_params['id'], UUID)
    assert event_params['place_id'] == UUID(dto.place.id)


@pytest.mark.asyncio
async def test_event_get_by_id_returns_event() -> None:
    """get_by_id возвращает объект события или None."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    event_id = uuid4()

    mock_event = MagicMock()
    mock_event.id = event_id
    session.scalars.return_value.first.return_value = mock_event

    result = await repo.get_by_id(event_id)
    assert result is not None
    assert result.id == event_id
    assert session.scalars.call_count == 1
    assert session.commit.call_count == 0


@pytest.mark.asyncio
async def test_event_get_by_id_returns_none() -> None:
    """get_by_id: событие не найдено → None."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)

    session.scalars.return_value.first.return_value = None

    assert await repo.get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_event_count_filtered_no_date_from() -> None:
    """count_filtered(None) — COUNT без WHERE."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)

    row_mock = MagicMock()
    row_mock.scalar_one.return_value = 100
    session.execute.return_value = row_mock

    count = await repo.count_filtered(None)
    assert count == 100
    assert session.execute.await_count == 1

    sql = compile_sql(session.execute.call_args_list[0].args[0]).lower()
    assert 'count(' in sql
    assert 'from events' in sql
    assert 'where' not in sql


@pytest.mark.asyncio
async def test_event_count_filtered_with_date_from() -> None:
    """count_filtered(date_from) — WHERE event_time >= date_from."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)

    row_mock = MagicMock()
    row_mock.scalar_one.return_value = 7
    session.execute.return_value = row_mock

    count = await repo.count_filtered('2026-06-01')
    assert count == 7

    stmt = session.execute.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    assert 'where' in sql
    assert 'event_time' in sql
    assert datetime.fromisoformat('2026-06-01') in compile_params(stmt).values()


@pytest.mark.asyncio
async def test_event_get_page_no_date_from() -> None:
    """get_page(None, 0, 20) — ORDER BY, OFFSET 0, LIMIT 20, без WHERE."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)

    mock_events = [MagicMock(), MagicMock()]
    session.scalars.return_value = mock_events

    result = await repo.get_page(None, offset=0, limit=20)
    assert result == mock_events
    assert len(result) == 2
    assert session.scalars.await_count == 1

    stmt = session.scalars.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    params = compile_params(stmt)
    assert 'order by' in sql
    assert 'events.event_time' in sql
    assert 'events.id' in sql
    assert 'offset' in sql
    assert 'limit' in sql
    assert 'where' not in sql
    assert 20 in params.values() and 0 in params.values()


@pytest.mark.asyncio
async def test_event_get_page_with_date_from() -> None:
    """get_page(date_from, offset, limit) — WHERE event_time >=."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)

    session.scalars.return_value = []
    await repo.get_page('2026-06-01', offset=20, limit=10)

    stmt = session.scalars.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    params = compile_params(stmt)
    assert 'where' in sql
    assert 'event_time' in sql
    assert 'offset' in sql
    assert 'limit' in sql
    assert 10 in params.values() and 20 in params.values()
    assert datetime.fromisoformat('2026-06-01') in compile_params(stmt).values()


@pytest.mark.asyncio
async def test_event_upsert_asserts_not_none() -> None:
    """Если select вернёт None — упёрётся в AssertionError."""
    factory, session = make_session_factory()
    repo = SqlAlchemyEventRepository(session_factory=factory)
    dto = _make_event_dto()

    session.scalars.return_value.first.return_value = None

    with pytest.raises(AssertionError):
        await repo.upsert(dto)
