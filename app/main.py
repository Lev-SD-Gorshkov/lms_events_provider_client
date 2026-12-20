from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.error_handlers import domain_error_handler
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.tickets import router as tickets_router
from app.config import get_settings
from app.provider.client import EventsProviderClient
from app.services.cache import InMemorySeatsCache
from app.services.exceptions import DomainError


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
    yield
    await app.state.client.aclose()


app = FastAPI(title='LMS Events Provider Client', lifespan=lifespan)

app.include_router(health_router)
app.include_router(events_router)
app.include_router(tickets_router)

app.add_exception_handler(DomainError, domain_error_handler)
