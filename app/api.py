import uuid
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Query
from sqlalchemy.orm import Session

from app import service
from app.db import get_session
from app.errors import AppError
from app.schemas import (
    ActionBody,
    AdoptionRequestCreate,
    AdoptionRequestList,
    AdoptionRequestOut,
    AvailableActions,
    HistoryOut,
    Status,
)
from app.states import ROLES

router = APIRouter(prefix="/api/v1/adoption-requests")


def get_role(x_role: Annotated[str, Header()]) -> str:
    if x_role not in ROLES:
        raise AppError(
            422, "invalid_role", f"Неизвестная роль. Допустимые: {', '.join(ROLES)}"
        )
    return x_role


def get_actor(x_actor: Annotated[str, Header(min_length=1)]) -> str:
    return x_actor


Role = Annotated[str, Depends(get_role)]
Actor = Annotated[str, Depends(get_actor)]
SessionDep = Annotated[Session, Depends(get_session)]


@router.post("", status_code=201, response_model=AdoptionRequestOut)
def create_adoption_request(
    body: AdoptionRequestCreate, role: Role, actor: Actor, session: SessionDep
):
    req = service.create_request(session, body.model_dump(), role, actor)
    return AdoptionRequestOut.model_validate(req)


@router.get("", response_model=AdoptionRequestList)
def list_adoption_requests(
    session: SessionDep,
    status: Annotated[list[Status] | None, Query()] = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    animal_species: str | None = None,
    applicant_name: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    items, total = service.list_requests(
        session,
        status,
        created_from,
        created_to,
        animal_species,
        applicant_name,
        limit,
        offset,
    )
    return AdoptionRequestList(
        items=[AdoptionRequestOut.model_validate(i) for i in items], total=total
    )


@router.get("/{request_id}", response_model=AdoptionRequestOut)
def get_adoption_request(request_id: uuid.UUID, session: SessionDep):
    return AdoptionRequestOut.model_validate(service.get_request(session, request_id))


@router.get("/{request_id}/actions", response_model=AvailableActions)
def get_available_actions(request_id: uuid.UUID, role: Role, session: SessionDep):
    return AvailableActions(
        actions=service.available_actions(session, request_id, role)
    )


@router.post("/{request_id}/actions/{action}", response_model=AdoptionRequestOut)
def run_action(
    request_id: uuid.UUID,
    action: str,
    role: Role,
    actor: Actor,
    session: SessionDep,
    body: Annotated[ActionBody | None, Body()] = None,
):
    body = body or ActionBody()
    data = body.model_dump(exclude_unset=True)
    comment = data.pop("comment", None)
    req = service.execute_action(
        session, request_id, action, role, actor, comment, data
    )
    return AdoptionRequestOut.model_validate(req)


@router.get("/{request_id}/history", response_model=list[HistoryOut])
def get_history(request_id: uuid.UUID, session: SessionDep):
    return [
        HistoryOut.model_validate(h) for h in service.get_history(session, request_id)
    ]
