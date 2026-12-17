from fastapi import APIRouter
from sqlalchemy import text

from app.db import engine

router = APIRouter(prefix='/api')


@router.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@router.get('/health/ready')
async def health_ready() -> dict[str, str]:
    try:
        async with engine.connect() as conn:
            await conn.execute(text('SELECT 1'))
        return {'status': 'ok', 'db': 'ok'}
    except Exception as e:
        return {'status': 'degraded', 'db': str(e)[:300]}
