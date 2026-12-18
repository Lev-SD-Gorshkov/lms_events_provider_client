from __future__ import annotations

from unittest.mock import MagicMock
from uuid import UUID, uuid4

import pytest

from app.repositories.ticket_repository import SqlAlchemyTicketRepository
from tests._repo_fixtures import (
    compile_params,
    compile_sql,
    extract_set_part,
    make_session_factory,
)


def _ticket_ids() -> tuple[UUID, UUID]:
    event_id = UUID('11111111-1111-4111-8111-111111111111')
    ticket_id = UUID('22222222-2222-4222-8222-222222222222')
    return event_id, ticket_id


@pytest.mark.asyncio
async def test_ticket_upsert_by_id_execute_commit_select() -> None:
    """Upsert: insert, commit, select по ticket_id."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)
    event_id, ticket_id = _ticket_ids()

    mock_ticket = MagicMock()
    mock_ticket.ticket_id = ticket_id
    session.scalars.return_value.first.return_value = mock_ticket

    result = await repo.upsert_by_ticket_id(
        event_id=event_id,
        ticket_id=ticket_id,
        seat='A1',
        email='a@b.c',
        first_name='Ivan',
        last_name='Petrov',
    )

    assert result is mock_ticket
    assert result.ticket_id == ticket_id

    assert session.execute.await_count == 1
    stmt = session.execute.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    assert 'insert into tickets' in sql
    assert 'on conflict (ticket_id) do update' in sql
    set_part = extract_set_part(stmt)
    assert 'seat =' in set_part
    assert 'email =' in set_part
    assert 'first_name =' in set_part
    assert 'last_name =' in set_part

    params = compile_params(stmt)
    assert params['event_id'] == event_id
    assert params['ticket_id'] == ticket_id
    assert params['seat'] == 'A1'
    assert params['email'] == 'a@b.c'
    assert params['first_name'] == 'Ivan'
    assert params['last_name'] == 'Petrov'

    session.commit.assert_awaited_once()
    assert session.scalars.await_count == 1


@pytest.mark.asyncio
async def test_ticket_upsert_only_updatable_columns_in_set() -> None:
    """ticket_id и event_id — только в VALUES, не в SET."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)
    _, ticket_id = _ticket_ids()
    other_event_id = UUID('33333333-3333-4333-8333-333333333333')

    session.scalars.return_value.first.return_value = MagicMock()
    await repo.upsert_by_ticket_id(
        event_id=other_event_id,
        ticket_id=ticket_id,
        seat='B2',
        email='x@y.z',
        first_name='Semyon',
        last_name='Sokolov',
    )

    stmt = session.execute.call_args_list[0].args[0]
    params = compile_params(stmt)
    sql = compile_sql(stmt).lower()

    assert params['ticket_id'] == ticket_id
    assert params['event_id'] == other_event_id
    assert params['seat'] == 'B2'
    assert params['email'] == 'x@y.z'
    assert params['first_name'] == 'Semyon'
    assert params['last_name'] == 'Sokolov'
    assert 'set ticket_id' not in sql
    assert 'set event_id' not in sql


@pytest.mark.asyncio
async def test_ticket_get_by_id_returns_ticket() -> None:
    """get_by_id: билет найден → объект, commit не вызывается."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)
    ticket_id = uuid4()

    mock_ticket = MagicMock()
    mock_ticket.ticket_id = ticket_id
    session.scalars.return_value.first.return_value = mock_ticket

    result = await repo.get_by_id(ticket_id)

    assert result is not None
    assert result is mock_ticket
    assert result.ticket_id == ticket_id
    assert session.scalars.await_count == 1
    assert session.commit.call_count == 0


@pytest.mark.asyncio
async def test_ticket_get_by_id_returns_none() -> None:
    """get_by_id: билет не найден → None."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)

    session.scalars.return_value.first.return_value = None

    assert await repo.get_by_id(uuid4()) is None


@pytest.mark.asyncio
async def test_ticket_delete_returns_rowcount() -> None:
    """delete: delete, commit, возвращает rowcount."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)
    ticket_id = uuid4()

    result_stub = MagicMock()
    result_stub.rowcount = 1
    session.execute.return_value = result_stub

    rowcount = await repo.delete(ticket_id)

    assert rowcount == 1
    assert session.execute.await_count == 1
    session.commit.assert_awaited_once()

    stmt = session.execute.call_args_list[0].args[0]
    sql = compile_sql(stmt).lower()
    assert 'delete from tickets' in sql
    assert 'where' in sql
    assert ticket_id in compile_params(stmt).values()


@pytest.mark.asyncio
async def test_ticket_delete_not_found() -> None:
    """delete: билет не найден → rowcount 0."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)

    result_stub = MagicMock()
    result_stub.rowcount = 0
    session.execute.return_value = result_stub

    assert await repo.delete(uuid4()) == 0


@pytest.mark.asyncio
async def test_ticket_upsert_asserts_not_none() -> None:
    """Если select вернёт None — AssertionError."""
    factory, session = make_session_factory()
    repo = SqlAlchemyTicketRepository(session_factory=factory)
    event_id, ticket_id = _ticket_ids()

    session.scalars.return_value.first.return_value = None

    with pytest.raises(AssertionError):
        await repo.upsert_by_ticket_id(
            event_id=event_id,
            ticket_id=ticket_id,
            seat='C3',
            email='q@r.s',
            first_name='Artyom',
            last_name='Lebedev',
        )
