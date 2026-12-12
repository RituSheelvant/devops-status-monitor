import pytest
import app as status_app

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(status_app, "DB_PATH", str(tmp_path / "test_services.db"))
    status_app.init_db()
    status_app.app.config["TESTING"] = True
    with status_app.app.test_client() as client:
        yield client

def test_health_endpoint(client):
    res = client.get("/health")
    assert res.status_code == 200
    data = res.get_json()
    assert data["status"] == "healthy"
    assert "uptime_seconds" in data

def test_metrics_endpoint(client):
    res = client.get("/metrics")
    assert res.status_code == 200
    data = res.get_json()
    assert data["requests_total"] >= 1

def test_list_and_register_service(client):
    res = client.post("/services", json={"name": "Payment Gateway", "status": "Operational"})
    assert res.status_code == 201
    assert res.get_json()["name"] == "Payment Gateway"

    list_res = client.get("/api/services")
    assert list_res.status_code == 200
    assert any(s["name"] == "Payment Gateway" for s in list_res.get_json()["services"])

def test_reject_invalid_service(client):
    res = client.post("/services", json={"name": ""})
    assert res.status_code == 400
