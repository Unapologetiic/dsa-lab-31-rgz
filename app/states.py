"""Модель состояний заявки на усыновление (паттерн «Состояние»)."""

from dataclasses import dataclass

from app.errors import AppError

CANDIDATE = "candidate"
CURATOR = "curator"
VOLUNTEER = "volunteer"
VETERINARIAN = "veterinarian"
SYSTEM = "system"
ROLES = (CANDIDATE, CURATOR, VOLUNTEER, VETERINARIAN, SYSTEM)

PASSED = "passed"
FAILED = "failed"

REGISTERED = "registered"
FORM_REVIEW = "form_review"
CLARIFICATION = "clarification"
CHECKS_IN_PROGRESS = "checks_in_progress"
RESULTS_REVIEW = "results_review"
APPROVED = "approved"
CONTRACT_PREPARED = "contract_prepared"
INVITATION_SENT = "invitation_sent"
CONTRACT_SIGNED = "contract_signed"
ADOPTED = "adopted"
REJECTED = "rejected"
WITHDRAWN = "withdrawn"
EXPIRED = "expired"

STATUSES = (
    REGISTERED,
    FORM_REVIEW,
    CLARIFICATION,
    CHECKS_IN_PROGRESS,
    RESULTS_REVIEW,
    APPROVED,
    CONTRACT_PREPARED,
    INVITATION_SENT,
    CONTRACT_SIGNED,
    ADOPTED,
    REJECTED,
    WITHDRAWN,
    EXPIRED,
)
INITIAL_STATUS = REGISTERED

CONTACT_FIELDS = frozenset(
    {"applicant_name", "applicant_phone", "applicant_address", "housing_type"}
)


@dataclass(frozen=True)
class ActionSpec:
    roles: frozenset[str]
    fields: frozenset[str] = frozenset()
    required: frozenset[str] = frozenset()


def _by(*roles: str, fields: frozenset[str] = frozenset(), required=frozenset()):
    return ActionSpec(frozenset(roles), fields, frozenset(required))


WITHDRAW = _by(CANDIDATE)


class State:
    """Базовый класс состояния. Допустимые действия перечислены в actions;
    метод do_<действие> возвращает код нового статуса."""

    code = ""
    actions: dict[str, ActionSpec] = {}

    def handle(self, action: str, req, data: dict) -> str:
        return getattr(self, f"do_{action}")(req, data)

    def do_withdraw(self, req, data) -> str:
        return WITHDRAWN


class Registered(State):
    code = REGISTERED
    actions = {"send_to_review": _by(SYSTEM), "withdraw": WITHDRAW}

    def do_send_to_review(self, req, data):
        return FORM_REVIEW


class FormReview(State):
    code = FORM_REVIEW
    actions = {
        "accept_form": _by(CURATOR),
        "request_clarification": _by(CURATOR),
        "withdraw": WITHDRAW,
    }

    def do_accept_form(self, req, data):
        return CHECKS_IN_PROGRESS

    def do_request_clarification(self, req, data):
        return CLARIFICATION


class Clarification(State):
    code = CLARIFICATION
    actions = {
        "resubmit": _by(CANDIDATE, fields=CONTACT_FIELDS),
        "expire": _by(SYSTEM),
        "withdraw": WITHDRAW,
    }

    def do_resubmit(self, req, data):
        return FORM_REVIEW

    def do_expire(self, req, data):
        return EXPIRED


class ChecksInProgress(State):
    code = CHECKS_IN_PROGRESS
    actions = {
        "complete_visit": _by(
            VOLUNTEER, fields=frozenset({"visit_result"}), required={"visit_result"}
        ),
        "complete_vet_check": _by(
            VETERINARIAN, fields=frozenset({"vet_result"}), required={"vet_result"}
        ),
        "withdraw": WITHDRAW,
    }

    def do_complete_visit(self, req, data):
        # обе ветки завершены -> рассмотрение результатов, иначе остаёмся
        return RESULTS_REVIEW if req.vet_result is not None else self.code

    def do_complete_vet_check(self, req, data):
        return RESULTS_REVIEW if req.visit_result is not None else self.code


class ResultsReview(State):
    code = RESULTS_REVIEW
    actions = {
        "approve": _by(CURATOR),
        "reject": _by(CURATOR),
        "withdraw": WITHDRAW,
    }

    def do_approve(self, req, data):
        if not (req.visit_result == PASSED and req.vet_result == PASSED):
            raise AppError(
                422,
                "condition_not_met",
                "Одобрить можно, только если визит и ветеринарное заключение"
                " пройдены (visit_result = passed и vet_result = passed)",
            )
        return APPROVED

    def do_reject(self, req, data):
        if not (req.visit_result == FAILED or req.vet_result == FAILED):
            raise AppError(
                422,
                "condition_not_met",
                "Отказать можно, только если визит или ветеринарное заключение"
                " не пройдены (visit_result = failed или vet_result = failed)",
            )
        return REJECTED


class Approved(State):
    code = APPROVED
    actions = {"prepare_contract": _by(CURATOR), "withdraw": WITHDRAW}

    def do_prepare_contract(self, req, data):
        return CONTRACT_PREPARED


class ContractPrepared(State):
    code = CONTRACT_PREPARED
    actions = {"send_invitation": _by(SYSTEM), "withdraw": WITHDRAW}

    def do_send_invitation(self, req, data):
        return INVITATION_SENT


class InvitationSent(State):
    code = INVITATION_SENT
    actions = {
        "sign_contract": _by(CANDIDATE),
        "expire": _by(SYSTEM),
        "withdraw": WITHDRAW,
    }

    def do_sign_contract(self, req, data):
        return CONTRACT_SIGNED

    def do_expire(self, req, data):
        return EXPIRED


class ContractSigned(State):
    code = CONTRACT_SIGNED
    actions = {"hand_over": _by(CURATOR)}

    def do_hand_over(self, req, data):
        return ADOPTED


class Adopted(State):
    code = ADOPTED


class Rejected(State):
    code = REJECTED


class Withdrawn(State):
    code = WITHDRAWN


class Expired(State):
    code = EXPIRED


_STATE_CLASSES = (
    Registered,
    FormReview,
    Clarification,
    ChecksInProgress,
    ResultsReview,
    Approved,
    ContractPrepared,
    InvitationSent,
    ContractSigned,
    Adopted,
    Rejected,
    Withdrawn,
    Expired,
)
_STATES = {cls.code: cls for cls in _STATE_CLASSES}

# все роли, которым вообще разрешено действие (в любом состоянии)
ACTION_ROLES: dict[str, frozenset[str]] = {}
for _cls in _STATE_CLASSES:
    for _name, _spec in _cls.actions.items():
        ACTION_ROLES[_name] = ACTION_ROLES.get(_name, frozenset()) | _spec.roles


def state_for(status: str) -> State:
    """Восстанавливает объект состояния по значению status."""
    return _STATES[status]()
