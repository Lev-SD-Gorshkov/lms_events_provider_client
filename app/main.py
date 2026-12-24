import asyncio
import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.error_handlers import domain_error_handler
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.sync import router as sync_router
from app.api.tickets import router as tickets_router
from app.config import get_settings
from app.db import SessionMaker
from app.provider.client import EventsProviderClient
from app.repositories.event_repository import SqlAlchemyEventRepository
from app.repositories.place_repository import SqlAlchemyPlaceRepository
from app.repositories.sync_meta_repository import SqlAlchemySyncMetaRepository
from app.services.cache import InMemorySeatsCache
from app.services.exceptions import DomainError
from app.services.sync_events import SyncEventsUsecase

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = get_settings()
    if not settings.events_provider_base_url or not settings.events_provider_api_key:
        raise RuntimeError(
            'EVENTS_PROVIDER_BASE_URL и EVENTS_PROVIDER_API_KEY должны быть заданы'
        )
    app.state.client = EventsProviderClient(
        base_url=settings.events_provider_base_url,
        api_key=settings.events_provider_api_key,
    )
    app.state.seats_cache = InMemorySeatsCache(
        ttl_seconds=settings.seats_cache_ttl_seconds
    )
    app.state.sync_tasks = set()
    app.state.sync_lock = asyncio.Lock()
    sync_usecase = SyncEventsUsecase(
        client=app.state.client,
        event_repo=SqlAlchemyEventRepository(session_factory=SessionMaker),
        place_repo=SqlAlchemyPlaceRepository(session_factory=SessionMaker),
        sync_meta_repo=SqlAlchemySyncMetaRepository(session_factory=SessionMaker),
    )

    async def _sync_loop(usecase: SyncEventsUsecase) -> None:
        while True:
            try:
                await usecase.run()
            except Exception:
                logger.exception('sync run failed')
            await asyncio.sleep(settings.sync_interval_seconds)

    sync_loop = asyncio.create_task(_sync_loop(sync_usecase))

    yield

    sync_loop.cancel()
    try:
        await sync_loop
    except asyncio.CancelledError:
        pass
    tasks = list(app.state.sync_tasks)
    for task in tasks:
        task.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)
    await app.state.client.aclose()


app = FastAPI(title='LMS Events Provider Client', lifespan=lifespan)

app.include_router(health_router)
app.include_router(events_router)
app.include_router(tickets_router)
app.include_router(sync_router)

app.add_exception_handler(DomainError, domain_error_handler)
