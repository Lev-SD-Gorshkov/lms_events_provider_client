"""Перечисляемые доменные значения проекта."""

from __future__ import annotations

from enum import StrEnum


class EventStatus(StrEnum):
    """Статусы события у провайдера."""

    NEW = 'new'
    PUBLISHED = 'published'
    FINISHED = 'finished'


class SyncStatus(StrEnum):
    """Статусы синхронизации в sync_meta."""

    NEVER_RUN = 'never_run'
    RUNNING = 'running'
    SUCCESS = 'success'
    ERROR = 'error'
