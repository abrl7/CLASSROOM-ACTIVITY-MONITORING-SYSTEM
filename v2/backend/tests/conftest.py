import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.database import engine, get_db
from app.main import app


@pytest.fixture
def db():
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(bind=connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def make_client(db):
    app.dependency_overrides[get_db] = lambda: db

    def _make_client(name=None):
        client = TestClient(app)
        if name:
            user = {
                "name": name,
                "email": f"{name}@test.example.com",
                "password": "test-password",
            }
            client.post("/auth/register", json=user)
            client.post("/auth/login", json=user)
        return client

    yield _make_client
    app.dependency_overrides.clear()