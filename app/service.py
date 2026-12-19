import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models import AdoptionRequest, AdoptionRequestHistory, number_seq
from app.states import ACTION_ROLES, CANDIDATE, INITIAL_STATUS, state_for


def _record(session, req, action, from_status, to_status, role, actor, comment):
    session.add(
        AdoptionRequestHistory(
            request_id=req.id,
            action=action,
            from_status=from_status,
            to_status=to_status,
            actor_role=role,
            actor=actor,
            comment=comment,
        )
    )


def get_request(session: Session, request_id: uuid.UUID, lock: bool = False):
    stmt = select(AdoptionRequest).where(AdoptionRequest.id == request_id)
    if lock:
        stmt = stmt.with_for_update()
    req = session.execute(stmt).scalar_one_or_none()
    if req is None:
        raise AppError(404, "not_found", "Заявка на усыновление не найдена")
    return req


def create_request(session: Session, data: dict, role: str, actor: str):
    if role != CANDIDATE:
        raise AppError(403, "forbidden", "Создать заявку может только роль candidate")
    comment = data.pop("comment", None)
    number = session.execute(select(number_seq.next_value())).scalar_one()
    req = AdoptionRequest(number=f"AD-{number:06d}", status=INITIAL_STATUS, **data)
    session.add(req)
    session.flush()
    _record(session, req, "create", None, INITIAL_STATUS, role, actor, comment)
    session.commit()
    return req


def available_actions(session: Session, request_id, role: str) -> list[str]:
    req = get_request(session, request_id)
    state = state_for(req.status)
    return [name for name, spec in state.actions.items() if role in spec.roles]


def execute_action(
    session: Session,
    request_id: uuid.UUID,
    action: str,
    role: str,
    actor: str,
    comment: str | None,
    data: dict,
):
    """Изменение полей, статуса и запись истории — в одной транзакции."""
    req = get_request(session, request_id, lock=True)

    if action not in ACTION_ROLES:
        raise AppError(422, "unknown_action", f"Неизвестное действие: {action}")
    if role not in ACTION_ROLES[action]:
        raise AppError(403, "forbidden", f"Роль {role} не может выполнять {action}")

    state = state_for(req.status)
    spec = state.actions.get(action)
    if spec is None:
        raise AppError(
            409,
            "invalid_state",
            f"Действие {action} недопустимо в состоянии {req.status}",
        )
    if role not in spec.roles:
        raise AppError(403, "forbidden", f"Роль {role} не может выполнять {action}")

    extra = sorted(set(data) - spec.fields)
    if extra:
        raise AppError(
            422,
            "field_not_allowed",
            f"Поля недоступны для {action}: {', '.join(extra)}",
        )
    empty = sorted(k for k, v in data.items() if v is None)
    missing = sorted(spec.required - set(data))
    if empty or missing:
        raise AppError(
            422,
            "missing_field",
            f"Укажите значения полей: {', '.join(sorted(set(empty) | set(missing)))}",
        )

    for name, value in data.items():
        setattr(req, name, value)
    from_status = req.status
    new_status = state.handle(action, req, data)
    req.status = new_status
    req.updated_at = datetime.now(UTC)
    _record(session, req, action, from_status, new_status, role, actor, comment)
    session.commit()
    return req


def list_requests(
    session: Session,
    statuses,
    created_from,
    created_to,
    animal_species,
    applicant_name,
    limit: int,
    offset: int,
):
    filters = []
    if statuses:
        filters.append(AdoptionRequest.status.in_(statuses))
    if created_from is not None:
        filters.append(AdoptionRequest.created_at >= created_from)
    if created_to is not None:
        filters.append(AdoptionRequest.created_at <= created_to)
    if animal_species:
        filters.append(AdoptionRequest.animal_species == animal_species)
    if applicant_name:
        filters.append(AdoptionRequest.applicant_name.ilike(f"%{applicant_name}%"))

    total = session.execute(
        select(func.count()).select_from(AdoptionRequest).where(*filters)
    ).scalar_one()
    items = (
        session.execute(
            select(AdoptionRequest)
            .where(*filters)
            .order_by(AdoptionRequest.created_at.desc(), AdoptionRequest.id)
            .limit(limit)
            .offset(offset)
        )
        .scalars()
        .all()
    )
    return items, total


def get_history(session: Session, request_id: uuid.UUID):
    get_request(session, request_id)
    return (
        session.execute(
            select(AdoptionRequestHistory)
            .where(AdoptionRequestHistory.request_id == request_id)
            .order_by(AdoptionRequestHistory.occurred_at)
        )
        .scalars()
        .all()
    )
