from sqlalchemy.exc import OperationalError

from app.db import get_session
from app.main import app

BASE = "/api/v1/adoption-requests"
PAYLOAD = {
    "applicant_name": "Анна Иванова",
    "applicant_phone": "+7 900 000-00-00",
    "applicant_address": "Новосибирск, ул. Ленина, 1",
    "housing_type": "apartment",
    "animal_name": "Рэкс",
    "animal_species": "dog",
}


def headers(role, actor="tester"):
    return {"X-Role": role, "X-Actor": actor}


def create(client, **overrides):
    response = client.post(
        BASE, json={**PAYLOAD, **overrides}, headers=headers("candidate")
    )
    assert response.status_code == 201, response.text
    return response.json()


def act(client, request_id, action, role, body=None):
    return client.post(
        f"{BASE}/{request_id}/actions/{action}", json=body or {}, headers=headers(role)
    )


def advance(client, request_id, steps):
    for action, role, body in steps:
        response = act(client, request_id, action, role, body)
        assert response.status_code == 200, response.text
    return response.json()


TO_CHECKS = [("send_to_review", "system", None), ("accept_form", "curator", None)]


def test_create_request(client):
    data = create(client)
    assert data["status"] == "registered"
    assert data["number"].startswith("AD-")
    history = client.get(f"{BASE}/{data['id']}/history").json()
    assert len(history) == 1
    assert history[0]["action"] == "create"
    assert history[0]["from_status"] is None
    assert history[0]["to_status"] == "registered"


def test_get_not_found_error_format(client):
    response = client.get(f"{BASE}/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert set(response.json()) == {"error", "detail"}


def test_validation_error_format(client):
    response = client.post(
        BASE, json={"animal_name": "Рэкс"}, headers=headers("candidate")
    )
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_action_changes_status_and_writes_history(client):
    request_id = create(client)["id"]
    data = advance(client, request_id, [("send_to_review", "system", None)])
    assert data["status"] == "form_review"
    history = client.get(f"{BASE}/{request_id}/history").json()
    assert [h["action"] for h in history] == ["create", "send_to_review"]
    assert history[1]["from_status"] == "registered"
    assert history[1]["actor_role"] == "system"


def test_forbidden_role_returns_403(client):
    request_id = create(client)["id"]
    response = act(client, request_id, "send_to_review", "curator")
    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_action_not_allowed_in_state_returns_409(client):
    request_id = create(client)["id"]
    response = act(client, request_id, "accept_form", "curator")
    assert response.status_code == 409


def test_available_actions_by_role(client):
    request_id = create(client)["id"]
    url = f"{BASE}/{request_id}/actions"
    assert client.get(url, headers=headers("system")).json() == {
        "actions": ["send_to_review"]
    }
    assert client.get(url, headers=headers("candidate")).json() == {
        "actions": ["withdraw"]
    }


def test_parallel_checks_and_conditions(client):
    request_id = create(client)["id"]
    advance(client, request_id, TO_CHECKS)
    data = advance(
        client,
        request_id,
        [("complete_visit", "volunteer", {"visit_result": "passed"})],
    )
    assert data["status"] == "checks_in_progress"
    data = advance(
        client,
        request_id,
        [("complete_vet_check", "veterinarian", {"vet_result": "failed"})],
    )
    assert data["status"] == "results_review"
    # условие approve не выполнено
    response = act(client, request_id, "approve", "curator")
    assert response.status_code == 422
    assert response.json()["error"] == "condition_not_met"
    assert (
        advance(client, request_id, [("reject", "curator", None)])["status"]
        == "rejected"
    )
    # из конечного состояния переходов нет
    assert act(client, request_id, "withdraw", "candidate").status_code == 409


def test_clarification_and_resubmit(client):
    request_id = create(client)["id"]
    data = advance(
        client,
        request_id,
        [
            ("send_to_review", "system", None),
            ("request_clarification", "curator", {"comment": "Укажите адрес"}),
            ("resubmit", "candidate", {"applicant_address": "Новый адрес, 5"}),
        ],
    )
    assert data["status"] == "form_review"
    assert data["applicant_address"] == "Новый адрес, 5"


def test_full_path_to_adopted(client):
    request_id = create(client)["id"]
    data = advance(
        client,
        request_id,
        TO_CHECKS
        + [
            ("complete_vet_check", "veterinarian", {"vet_result": "passed"}),
            ("complete_visit", "volunteer", {"visit_result": "passed"}),
            ("approve", "curator", None),
            ("prepare_contract", "curator", None),
            ("send_invitation", "system", None),
            ("sign_contract", "candidate", None),
            ("hand_over", "curator", None),
        ],
    )
    assert data["status"] == "adopted"


def test_list_filters_and_pagination(client):
    first = create(client)
    create(client, animal_species="cat")
    advance(client, first["id"], [("send_to_review", "system", None)])

    data = client.get(BASE, params={"status": ["form_review", "registered"]}).json()
    assert data["total"] == 2
    data = client.get(BASE, params={"status": "form_review"}).json()
    assert data["total"] == 1 and data["items"][0]["id"] == first["id"]
    data = client.get(BASE, params={"animal_species": "cat", "limit": 1}).json()
    assert data["total"] == 1 and len(data["items"]) == 1
    assert client.get(BASE, params={"limit": 101}).status_code == 422


def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "bad", "db": "ok"}


def test_health_db_unavailable(client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    app.dependency_overrides[get_session] = lambda: BrokenSession()
    try:
        response = client.get("/health")
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 503
    assert response.json()["error"] == "db_unavailable"
