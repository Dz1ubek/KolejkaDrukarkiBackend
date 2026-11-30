from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["docs"] == "/docs"


def test_health_check():
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_items_require_authentication():
    requests = [
        client.get("/api/v1/items"),
        client.get("/api/v1/items/1"),
        client.post("/api/v1/items", json={"title": "Unauthenticated"}),
        client.patch("/api/v1/items/1", json={"is_completed": True}),
        client.delete("/api/v1/items/1"),
    ]
    assert all(response.status_code == 401 for response in requests)
