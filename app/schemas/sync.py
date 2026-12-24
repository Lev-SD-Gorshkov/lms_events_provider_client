"""Схемы для синхронизации."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class SyncTriggerResponse(BaseModel):
    """Ответ на запуск синхронизации (POST /api/sync/trigger)."""

    status: Literal['started', 'already_running']
