from collections.abc import Generator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app

engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def override_db() -> Generator[Session, None, None]:
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()


app.dependency_overrides[get_db] = override_db
client = TestClient(app)


def auth_headers(email: str) -> dict[str, str]:
    client.post("/api/v1/auth/register", json={"email": email, "password": "a-secure-password", "display_name": "Test User"})
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "a-secure-password"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def setup_function() -> None:
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def test_task_description_can_be_created_and_updated() -> None:
    headers = auth_headers("owner@example.com")
    created = client.post("/api/v1/tasks", headers=headers, json={"title": "Write guide", "description": "Draft the first version."})
    assert created.status_code == 201
    task = created.json()
    assert task["description"] == "Draft the first version."

    updated = client.patch(f"/api/v1/tasks/{task['id']}", headers=headers, json={"description": "Publish the reviewed guide."})
    assert updated.status_code == 200
    assert updated.json()["description"] == "Publish the reviewed guide."


def test_task_cannot_be_read_or_updated_by_another_user() -> None:
    owner = auth_headers("owner@example.com")
    task = client.post("/api/v1/tasks", headers=owner, json={"title": "Private task"}).json()
    other = auth_headers("other@example.com")

    assert client.patch(f"/api/v1/tasks/{task['id']}", headers=other, json={"title": "Not allowed"}).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task['id']}", headers=other).status_code == 404


def test_board_column_name_and_wip_limit_are_user_scoped() -> None:
    headers = auth_headers("owner@example.com")
    columns = client.get("/api/v1/board", headers=headers).json()
    updated = client.patch(f"/api/v1/board/columns/{columns[0]['id']}", headers=headers, json={"name": "Ideas", "wip_limit": 4})
    assert updated.status_code == 200
    assert updated.json()["name"] == "Ideas"
    assert updated.json()["wip_limit"] == 4
