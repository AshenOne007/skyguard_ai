import math 
from fastapi.testclient import TestClient
import pytest

from src.api import app

@pytest.fixture
def client(tmp_path, monkeypatch):
  test_db = tmp_path / "test_skyguard.db"
  monkeypatch.setenv("SKYGUARD_DB_PATH", str(test_db))

  with TestClient(app) as test_client:
    yield test_client

def make_smooth_reading(station_id: str, step: int) -> dict:
  angle = (2*math.pi*step) / 288
  return{
    "station_id": station_id,
    "timestamp": f"2027-01-02T00:{step*5:02d}:00" if step < 12 else f"2027-01-02T01:{(step-12)*5:02d}:00",
    "temperature": round(25.0+5.5*math.sin(angle),2),
    "humidity": round(60.0-14.0*math.sin(angle),2),
    "pressure": round(1013.2+1.8*math.cos(angle / 2),2),
  }

def test_health_endpoint(client):
  res = client.get("/health")
  assert res.status_code == 200

  body = res.json()
  assert body["status"]  == "ok"
  assert body["model_loaded"] is True
  assert "test_skyguard.db" in body["database"]

def test_root_serves_mission_control(client):
  res = client.get("/")
  assert res.status_code == 200

def test_ingest_healthy_readings_skips_shap_and_persists(client):
  r1 = client.post("/ingest", json = make_smooth_reading("ST-01", step=1))
  r2 = client.post("/ingest", json = make_smooth_reading("ST-01", step=2))

  assert r1.status_code == 201
  assert r2.status_code == 201

  body = r2.json()
  assert body["station_id"]  == "ST-01"
  assert body["is_anomaly"] is False
  assert body["alert_id"] is None
  assert body["top_features"] == {}

  readings_res = client.get("/readings", params={"station_id": "ST-01", "limit": 10})
  assert readings_res.status_code == 200
  assert len(readings_res.json()) == 2

def test_ingest_spike_triggers_anomaly_and_shap_alerts(client):
  for step in range(1,9):
    res = client.post("/ingest", json = make_smooth_reading("ST-SPIKE", step=step))
    assert res.status_code == 201

    spike_payload = make_smooth_reading("ST-SPIKE", step=9)
    spike_payload["temperature"] = 62.5 

    spike_res = client.post("/ingest", json = spike_payload)
    assert spike_res.status_code == 201

    body = spike_res.json()
    assert body["is_anomaly"] is True
    assert body["alert_id"] is not None
    assert len(body["top_features"]) > 0
    assert body["reason"]  != ""

    alerts_res = client.get("/alerts", params= {"station_id": "ST-SPIKE"})
    assert alerts_res .status_code == 200
    alerts = alerts_res.json()
    assert len(alerts) >= 1
    assert any(a["id"] == body["alert_id"] for a in alerts)

def test_ingest_flatline_triggers_frozen_guardrail(client):
  last_body = None
  for step in range(1, 6):
    payload = {
      "station_id": "ST-FREEZE",
      "timestamp": f"2027-01-02T02:{step * 5:02d}:00",
      "temperature": 26.4,
      "humidity": 58.0,
      "pressure": 1013.2,
    }
    res = client.post("/ingest", json=payload)
    assert res.status_code == 201
    last_body = res.json()

  assert last_body["is_anomaly"] is True
  assert last_body["alert_id"] is not True
  reason_lower = last_body["reason"].lower()
  assert "frozen" in reason_lower or "flatline" in reason_lower

def test_ingest_invalid_payload_returns_422_and_does_not_save(client):
  bad_payload = {
    "station_id": "ST-BAD",
      "timestamp": "2027-01-02T03:00:00",
      "temperature": 95.0, 
      "humidity": 180.0,    
      "pressure": 1013.2,
  }
  res = client.post("/ingest", json=bad_payload)
  assert res.status_code == 422
  assert "detail" in res.json()

  check = client.get("/readings", params={"station_id": "ST-BAD"})
  assert check.status_code == 404

def test_readings_unknown_station_returns_404(client):
  res = client.get("/readings", params={"station_id": "ST-DOES-NOT-EXIST"})
  assert res.status_code == 404

