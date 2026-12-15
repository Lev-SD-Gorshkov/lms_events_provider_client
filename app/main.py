from fastapi import FastAPI

app = FastAPI(title='LMS Events Provider Client')


@app.get('/health')
async def health() -> dict[str, str]:
    return {'status': 'ok'}
