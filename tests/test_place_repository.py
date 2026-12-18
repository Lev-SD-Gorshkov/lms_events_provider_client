from __future__ import annotations

from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from app.provider.dto import PlaceDTO
from app.repositories.place_repository import SqlAlchemyPlaceRepository
from tests._repo_fixtures import (
    compile_params,
    compile_sql,
    extract_set_part,
    make_session_factory,
)


def _make_place_dto(
    place_id: str | None = None,
    seats_pattern: str | None = None,
) -> PlaceDTO:
    return PlaceDTO.model_validate(
        {
            'id': place_id or str(uuid4()),
            'name': 'Venue',
            'city': 'City',
            'address': 'Address',
            'seats_pattern': seats_pattern,
            'changed_at': '2026-01-15T10:00:00+00:00',
            'created_at': '2026-01-01T00:00:00+00:00',
        }
    )


@pytest.mark.asyncio
async def test_place_upsert_execute_commit_select() -> None:
    """Upsert: insert, commit, select по id."""
    factory, session = make_session_factory()
    repo = SqlAlchemyPlaceRepository(session_factory=factory)
    dto = _make_place_dto()

    mock_place = MagicMock()
    mock_place.id = UUID(dto.id)
    mock_place.name = dto.name
    session.scalars.return_value.first.return_value = mock_place

    result = await repo.upsert(dto)

    assert result is mock_place
    assert result.id == UUID(dto.id)
    assert result.name == dto.name

    assert session.execute.await_count == 1
    sql = compile_sql(session.execute.call_args_list[0].args[0]).lower()
    assert 'insert into places' in sql
    assert 'on conflict (id) do update' in sql
    set_part = extract_set_part(session.execute.call_args_list[0].args[0])
    assert 'name =' in set_part
    assert 'city =' in set_part
    assert 'address =' in set_part
    assert 'changed_at =' in set_part

    session.commit.assert_awaited_once()
    assert session.scalars.await_count == 1


@pytest.mark.asyncio
async def test_place_upsert_seats_pattern_in_sql() -> None:
    """Seats_pattern входит в INSERT VALUES."""
    factory, session = make_session_factory()
    repo = SqlAlchemyPlaceRepository(session_factory=factory)
    dto = _make_place_dto(seats_pattern='2-3-4')

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(dto)

    stmt = session.execute.call_args_list[0].args[0]
    params = compile_params(stmt)
    assert params['seats_pattern'] == '2-3-4'


@pytest.mark.asyncio
async def test_place_upsert_created_at_not_in_set() -> None:
    """created_at и id — только в VALUES, не в SET."""
    factory, session = make_session_factory()
    repo = SqlAlchemyPlaceRepository(session_factory=factory)
    dto = _make_place_dto()

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert(dto)

    stmt = session.execute.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    params = compile_params(stmt)

    # created_at передаётся в insert values
    assert 'created_at' in params
    # created_at не в SET
    assert 'set created_at' not in sql
    assert 'set id' not in sql


@pytest.mark.asyncio
async def test_place_upsert_asserts_not_none() -> None:
    """Если select вернёт None — AssertionError."""
    factory, session = make_session_factory()
    repo = SqlAlchemyPlaceRepository(session_factory=factory)
    dto = _make_place_dto()

    session.scalars.return_value.first.return_value = None

    with pytest.raises(AssertionError):
        await repo.upsert(dto)
