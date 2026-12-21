import os
import importlib

os.environ.setdefault("DB_ADDR", "localhost")
os.environ.setdefault("DB_USER", "test")
os.environ.setdefault("DB_PASSWORD", "test")
os.environ.setdefault("DB_NAME", "test")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from user_backend.__main__ import app
from user_backend.db.session import Database
from user_backend.models.base import Base
from user_backend.models.user import User

user_router = importlib.import_module("user_backend.routers.user")


@pytest.fixture
def client(monkeypatch):
    url = "sqlite://"

    engine = create_engine(
        url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)

    # Используем одну тестовую БД для всех запросов внутри теста.
    from sqlalchemy.orm import sessionmaker

    session_factory = sessionmaker(bind=engine)

    class TestDatabase:
        def __enter__(self):
            self.session = session_factory()
            return self.session

        def __exit__(self, exc_type, exc_val, exc_tb):
            if exc_type is not None:
                self.session.rollback()
            self.session.close()

    monkeypatch.setattr(user_router, "Database", TestDatabase)

    with TestClient(app) as test_client:
        yield test_client

    engine.dispose()


def test_create_user(client):
    response = client.post(
        "/api/v1/users/",
        json={"name": "Anna", "age": 20, "male": False},
    )

    assert response.status_code == 200
    assert isinstance(response.json(), int)


def test_get_users(client):
    response = client.get("/api/v1/users/")

    assert response.status_code == 200
    assert response.json() == []


def test_get_user(client):
    created = client.post(
        "/api/v1/users/",
        json={"name": "Anna", "age": 20, "male": False},
    )
    user_id = created.json()

    response = client.get(f"/api/v1/users/{user_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "Anna"


def test_update_user(client):
    created = client.post(
        "/api/v1/users/",
        json={"name": "Anna", "age": 20, "male": False},
    )
    user_id = created.json()

    response = client.put(
        f"/api/v1/users/{user_id}",
        json={"name": "Maria"},
    )

    assert response.status_code == 204

    updated = client.get(f"/api/v1/users/{user_id}")
    assert updated.json()["name"] == "Maria"


def test_delete_user(client):
    created = client.post(
        "/api/v1/users/",
        json={"name": "Anna", "age": 20, "male": False},
    )
    user_id = created.json()

    response = client.delete(f"/api/v1/users/{user_id}")

    assert response.status_code == 204

    deleted = client.get(f"/api/v1/users/{user_id}")
    assert deleted.status_code == 404
