"""Роутер синхронизации."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import get_sync_events_usecase
from app.schemas import SyncTriggerResponse
from app.services.sync_events import SyncEventsUsecase

logger = logging.getLogger(__name__)

SyncEventsUsecaseDep = Annotated[SyncEventsUsecase, Depends(get_sync_events_usecase)]

router = APIRouter(prefix='/api')


def _on_done(task: asyncio.Task) -> None:
    if task.cancelled():
        logger.warning('sync task cancelled')
        return
    exc = task.exception()
    if exc is not None:
        logger.error('sync task failed', exc_info=exc)


@router.post('/sync/trigger', response_model=SyncTriggerResponse, status_code=200)
async def trigger_sync(
    usecase: SyncEventsUsecaseDep,
    request: Request,
) -> SyncTriggerResponse:
    task = asyncio.create_task(usecase.run())
    request.app.state.sync_tasks.add(task)
    task.add_done_callback(_on_done)
    return SyncTriggerResponse(status='started')
