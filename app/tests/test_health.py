from fastapi.testclient import TestClient
from src.main import app

client = TestClient(app)

def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}

def test_create_and_list_services():
    # create a service
    response = client.post(
        "/services",
        json={"name": "Test Service", "url": "https://example.com"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Test Service"
    assert data["url"] == "https://example.com"

    # list services
    response = client.get("/services")
    assert response.status_code == 200
    services = response.json()
    assert any(s["name"] == "Test Service" for s in services)

