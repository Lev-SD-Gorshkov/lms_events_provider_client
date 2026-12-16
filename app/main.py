from fastapi import FastAPI
from sqlalchemy import text

from app.db import engine

app = FastAPI(title='LMS Events Provider Client')


@app.get('/api/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}


@app.get('/api/health/ready')
async def health_ready() -> dict[str, str]:
    try:
        async with engine.connect() as conn:
            await conn.execute(text('SELECT 1'))
        return {'status': 'ok', 'db': 'ok'}
    except Exception as e:
        return {'status': 'degraded', 'db': str(e)[:300]}
