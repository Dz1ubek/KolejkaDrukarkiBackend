import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.main import app


@pytest.fixture
def client():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    testing_session = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def authenticated_headers(client: TestClient) -> dict:
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "printer-user@example.com",
            "username": "printer_user",
            "password": "SecurePassword123!",
        },
    )
    assert registration.status_code == 201

    login = client.post(
        "/api/v1/auth/login",
        data={"username": "printer_user", "password": "SecurePassword123!"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_printer_crud(client):
    assert client.get("/api/v1/printers").status_code == 401
    headers = authenticated_headers(client)

    created = client.post(
        "/api/v1/printers",
        headers=headers,
        json={
            "name": "Prusa MK4 #1",
            "model": "Prusa MK4",
            "notes": "0.4 mm nozzle",
        },
    )
    assert created.status_code == 201
    printer = created.json()
    printer_id = printer["id"]
    assert printer["status"] == "idle"
    assert printer["nozzle_diameter"] == 0.4
    assert printer["notes"] == "0.4 mm nozzle"

    listed = client.get("/api/v1/printers", headers=headers)
    assert listed.status_code == 200
    assert [entry["id"] for entry in listed.json()] == [printer_id]

    retrieved = client.get(f"/api/v1/printers/{printer_id}", headers=headers)
    assert retrieved.status_code == 200
    assert retrieved.json()["name"] == "Prusa MK4 #1"

    updated = client.patch(
        f"/api/v1/printers/{printer_id}",
        headers=headers,
        json={"status": "printing", "nozzle_diameter": 0.6, "notes": None},
    )
    assert updated.status_code == 200
    assert updated.json()["status"] == "printing"
    assert updated.json()["nozzle_diameter"] == 0.6
    assert updated.json()["notes"] is None

    deleted = client.delete(f"/api/v1/printers/{printer_id}", headers=headers)
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/printers/{printer_id}", headers=headers).status_code == 404


def test_printer_name_is_unique_and_patch_validates_fields(client):
    headers = authenticated_headers(client)
    first = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer One", "model": "Prusa MK4"},
    )
    second = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer Two", "model": "Bambu Lab P1S"},
    )
    assert first.status_code == 201
    assert second.status_code == 201

    duplicate = client.post(
        "/api/v1/printers",
        headers=headers,
        json={"name": "Printer One", "model": "Another model"},
    )
    assert duplicate.status_code == 409

    duplicate_update = client.patch(
        f"/api/v1/printers/{second.json()['id']}",
        headers=headers,
        json={"name": "Printer One"},
    )
    assert duplicate_update.status_code == 409

    invalid_update = client.patch(
        f"/api/v1/printers/{first.json()['id']}",
        headers=headers,
        json={"status": None},
    )
    assert invalid_update.status_code == 422


def test_printer_endpoints_require_authentication(client):
    responses = [
        client.get("/api/v1/printers"),
        client.post(
            "/api/v1/printers",
            json={"name": "No token", "model": "Prusa MK4"},
        ),
        client.get("/api/v1/printers/1"),
        client.patch("/api/v1/printers/1", json={"status": "offline"}),
        client.delete("/api/v1/printers/1"),
    ]
    assert all(response.status_code == 401 for response in responses)
