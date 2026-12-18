from __future__ import annotations

from typing import cast
from uuid import UUID

from sqlalchemy import CursorResult, delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.models.ticket import Ticket

_TICKET_UPDATABLE = ('seat', 'email', 'first_name', 'last_name')


class SqlAlchemyTicketRepository:
    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def upsert_by_ticket_id(
        self,
        event_id: UUID,
        ticket_id: UUID,
        seat: str,
        email: str,
        first_name: str,
        last_name: str,
    ) -> Ticket:
        """Вставить или обновить билет по ticket_id."""
        values: dict[str, object] = {
            'ticket_id': ticket_id,
            'event_id': event_id,
            'seat': seat,
            'email': email,
            'first_name': first_name,
            'last_name': last_name,
        }
        stmt = (
            insert(Ticket)
            .values(values)
            .on_conflict_do_update(
                index_elements=[Ticket.ticket_id],
                set_={col: values[col] for col in _TICKET_UPDATABLE},
            )
        )
        async with self._session_factory() as session:
            await session.execute(stmt)
            await session.commit()
            result = await session.scalars(
                select(Ticket).where(Ticket.ticket_id == ticket_id)
            )
            ticket = result.first()
        assert ticket is not None
        return ticket

    async def get_by_id(self, ticket_id: UUID) -> Ticket | None:
        async with self._session_factory() as session:
            result = await session.scalars(
                select(Ticket).where(Ticket.ticket_id == ticket_id)
            )
            return result.first()

    async def delete(self, ticket_id: UUID) -> int:
        async with self._session_factory() as session:
            result = cast(
                CursorResult,
                await session.execute(
                    delete(Ticket).where(Ticket.ticket_id == ticket_id)
                ),
            )
            rowcount = result.rowcount
            await session.commit()
        return rowcount
