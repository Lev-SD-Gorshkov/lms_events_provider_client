from __future__ import annotations

from app.models.event import Event
from app.repositories.protocols import EventRepository
from app.services.exceptions import ValidationError


class GetEventsUsecase:
    """Чтение списка событий из локальной БД с пагинацией."""

    def __init__(self, event_repo: EventRepository) -> None:
        self._event_repo = event_repo

    async def get_events(
        self, page: int, page_size: int, date_from: str | None
    ) -> tuple[list[Event], int]:
        """Возвращает (события_страницы, общее_количество).

        page — нумерация с 1.
        page_size — размер страницы.
        date_from — фильтр по event_time >= date_from (полночь), или None.
        """
        if page < 1:
            raise ValidationError(f'page must be >= 1, got {page}')
        if page_size < 1:
            raise ValidationError(f'page_size must be >= 1, got {page_size}')

        offset = (page - 1) * page_size
        count = await self._event_repo.count_filtered(date_from)
        events = await self._event_repo.get_page(date_from, offset, page_size)
        return events, count
