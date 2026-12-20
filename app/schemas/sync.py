"""Схемы для синхронизации."""

from __future__ import annotations

from pydantic import BaseModel


class SyncTriggerResponse(BaseModel):
    """Ответ на запуск синхронизации (POST /api/sync/trigger)."""

    status: str
