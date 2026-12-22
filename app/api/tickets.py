"""Роутер тикетов (POST /api/tickets, DELETE /api/tickets/{ticket_id})."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError

from app.api.dependencies import (
    get_cancel_ticket_usecase,
    get_create_ticket_usecase,
)
from app.schemas import (
    CancelTicketResponse,
    TicketCreateRequest,
    TicketCreateResponse,
)
from app.services.cancel_ticket import CancelTicketUsecase
from app.services.create_ticket import CreateTicketUsecase

CreateTicketUsecaseDep = Annotated[
    CreateTicketUsecase, Depends(get_create_ticket_usecase)
]
CancelTicketUsecaseDep = Annotated[
    CancelTicketUsecase, Depends(get_cancel_ticket_usecase)
]


async def validate_ticket_body(request: Request) -> TicketCreateRequest:
    """Парсит и валидирует тело запроса, ошибки валидации отдаёт как 400."""
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail='Invalid JSON body') from None
    try:
        return TicketCreateRequest.model_validate(payload)
    except ValidationError as exc:
        raise HTTPException(
            status_code=400, detail=jsonable_encoder(exc.errors())
        ) from None


router = APIRouter(prefix='/api')


@router.post('/tickets', status_code=201, response_model=TicketCreateResponse)
async def create_ticket(
    body: Annotated[TicketCreateRequest, Depends(validate_ticket_body)],
    usecase: CreateTicketUsecaseDep,
) -> TicketCreateResponse:
    ticket_id = await usecase.create(
        event_id=body.event_id,
        first_name=body.first_name,
        last_name=body.last_name,
        email=body.email,
        seat=body.seat,
    )
    return TicketCreateResponse(ticket_id=ticket_id)


@router.delete('/tickets/{ticket_id}', response_model=CancelTicketResponse)
async def cancel_ticket(
    ticket_id: UUID,
    usecase: CancelTicketUsecaseDep,
) -> CancelTicketResponse:
    result = await usecase.cancel(ticket_id)
    return CancelTicketResponse(success=result['success'])
