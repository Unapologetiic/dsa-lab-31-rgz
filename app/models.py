import uuid
from datetime import UTC, datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Sequence,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base
from app.states import FAILED, PASSED, STATUSES

number_seq = Sequence("adoption_request_number_seq", metadata=Base.metadata)


def _now() -> datetime:
    return datetime.now(UTC)


def _in(column: str, values) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class AdoptionRequest(Base):
    __tablename__ = "adoption_requests"
    __table_args__ = (
        CheckConstraint(_in("status", STATUSES), name="ck_adoption_requests_status"),
        CheckConstraint(
            _in("visit_result", (PASSED, FAILED)),
            name="ck_adoption_requests_visit_result",
        ),
        CheckConstraint(
            _in("vet_result", (PASSED, FAILED)),
            name="ck_adoption_requests_vet_result",
        ),
        Index("ix_adoption_requests_status", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    number: Mapped[str] = mapped_column(String(20), unique=True)
    status: Mapped[str] = mapped_column(String(32))
    applicant_name: Mapped[str] = mapped_column(String(200))
    applicant_phone: Mapped[str] = mapped_column(String(32))
    applicant_address: Mapped[str] = mapped_column(String(300))
    housing_type: Mapped[str] = mapped_column(String(50))
    animal_name: Mapped[str] = mapped_column(String(100))
    animal_species: Mapped[str] = mapped_column(String(50))
    visit_result: Mapped[str | None] = mapped_column(String(16))
    vet_result: Mapped[str | None] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_now, onupdate=_now
    )


class AdoptionRequestHistory(Base):
    __tablename__ = "adoption_request_history"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("adoption_requests.id"), index=True
    )
    action: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(32))
    to_status: Mapped[str] = mapped_column(String(32))
    actor_role: Mapped[str] = mapped_column(String(32))
    actor: Mapped[str] = mapped_column(String(200))
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
