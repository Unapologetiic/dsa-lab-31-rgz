import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.states import STATUSES

Status = Literal[*STATUSES]
CheckResult = Literal["passed", "failed"]


class AdoptionRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant_name: str = Field(min_length=1, max_length=200)
    applicant_phone: str = Field(min_length=1, max_length=32)
    applicant_address: str = Field(min_length=1, max_length=300)
    housing_type: str = Field(min_length=1, max_length=50)
    animal_name: str = Field(min_length=1, max_length=100)
    animal_species: str = Field(min_length=1, max_length=50)
    comment: str | None = None


class ActionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    comment: str | None = None
    applicant_name: str | None = Field(default=None, min_length=1, max_length=200)
    applicant_phone: str | None = Field(default=None, min_length=1, max_length=32)
    applicant_address: str | None = Field(default=None, min_length=1, max_length=300)
    housing_type: str | None = Field(default=None, min_length=1, max_length=50)
    visit_result: CheckResult | None = None
    vet_result: CheckResult | None = None


class AdoptionRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    status: Status
    applicant_name: str
    applicant_phone: str
    applicant_address: str
    housing_type: str
    animal_name: str
    animal_species: str
    visit_result: CheckResult | None
    vet_result: CheckResult | None
    created_at: datetime
    updated_at: datetime


class AdoptionRequestList(BaseModel):
    items: list[AdoptionRequestOut]
    total: int


class AvailableActions(BaseModel):
    actions: list[str]


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    action: str
    from_status: str | None
    to_status: str
    actor_role: str
    actor: str
    comment: str | None
    occurred_at: datetime
