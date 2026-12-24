"""Обработчик доменных ошибок из app/services/exceptions.

Перехватывает только конкретные подклассы DomainError.
RequestValidationError не переопределяется — FastAPI сам отдаёт 422.
"""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import JSONResponse

from app.services.exceptions import (
    EventNotFound,
    EventUnexpectedStatus,
    ProviderCommunicationError,
    ProviderUnavailableError,
    TicketNotFound,
    ValidationError,
)


def domain_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Единственный обработчик для всех известных доменных ошибок."""
    if isinstance(exc, (EventNotFound, TicketNotFound)):
        status_code = 404
    elif isinstance(exc, EventUnexpectedStatus):
        status_code = 409
    elif isinstance(exc, ProviderCommunicationError):
        status_code = 502
    elif isinstance(exc, ProviderUnavailableError):
        status_code = 503
    elif isinstance(exc, ValidationError):
        status_code = 422
    else:
        return JSONResponse(
            status_code=500,
            content={'detail': 'Internal Server Error'},
        )
    return JSONResponse(status_code=status_code, content={'detail': str(exc)})
