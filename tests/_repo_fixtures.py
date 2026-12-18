from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.dialects import postgresql


def make_session_factory(
    session: AsyncMock | None = None,
) -> tuple[MagicMock, AsyncMock]:
    """Фабрика + AsyncMock-сессия для async with self._session_factory() as session."""
    if session is None:
        session = AsyncMock()
    # async with должен возвращать ту же сессию, а не новый мок:
    session.__aenter__.return_value = session
    # scalars — обычный мок, чтобы .first() не вернул корутину
    session.scalars.return_value = MagicMock()
    factory = MagicMock(return_value=session)
    return factory, session


def compile_sql(stmt: Any) -> str:
    """Рендерит SQL для проверки ON CONFLICT / WHERE / OFFSET-LIMIT."""
    return str(stmt.compile(dialect=postgresql.dialect()))


def compile_params(stmt: Any) -> dict[str, object]:
    """Возвращает бинд-параметры запроса для проверки переданных значений."""
    return dict(stmt.compile(dialect=postgresql.dialect()).params)


def extract_set_part(stmt: Any) -> str:
    """Возвращает секцию DO UPDATE SET из скомпилированного SQL."""
    sql = str(stmt.compile(dialect=postgresql.dialect())).lower()
    _, _, set_part = sql.partition('do update set ')
    return set_part
