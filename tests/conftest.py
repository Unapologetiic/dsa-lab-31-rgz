import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import get_engine
from app.main import app
from scripts.create_schema import create_schema


@pytest.fixture(scope="session", autouse=True)
def schema():
    create_schema()


@pytest.fixture(autouse=True)
def clean_db(schema):
    with get_engine().begin() as conn:
        conn.execute(text("TRUNCATE adoption_request_history, adoption_requests"))


@pytest.fixture
def client():
    return TestClient(app)
