"""Роутер синхронизации."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request, Response

from app.api.dependencies import get_sync_events_usecase
from app.schemas import SyncTriggerResponse
from app.services.sync_events import SyncEventsUsecase

logger = logging.getLogger(__name__)

SyncEventsUsecaseDep = Annotated[SyncEventsUsecase, Depends(get_sync_events_usecase)]

router = APIRouter(prefix='/api')


def _get_sync_lock(app: FastAPI) -> asyncio.Lock:
    """Лениво создаёт и возвращает блокировку синка на всё приложение."""
    lock = getattr(app.state, 'sync_lock', None)
    if lock is None:
        lock = asyncio.Lock()
        app.state.sync_lock = lock
    return lock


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
    response: Response,
) -> SyncTriggerResponse:
    lock = _get_sync_lock(request.app)
    if lock.locked():
        response.status_code = 202
        return SyncTriggerResponse(status='already_running')

    await lock.acquire()
    task = asyncio.create_task(usecase.run())
    request.app.state.sync_tasks.add(task)

    def _release(task: asyncio.Task) -> None:
        if lock.locked():
            lock.release()
        _on_done(task)

    task.add_done_callback(_release)
    return SyncTriggerResponse(status='started')
