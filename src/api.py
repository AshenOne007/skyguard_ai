from contextlib import asynccontextmanager
from datetime import datetime, timezone
import os 
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.database import(
  DEFAULT_DB_PATH,
  get_alerts,
  get_recent_readings,
  init_db,
  insert_alert,
  insert_reading,
)
from src.ml_engine import DEFAULT_MODEL_PATH, AnomalyDetector
from src.schemas import (
  AlertRecord,
  HealthResponse,
  IngestResponse,
  ReadingCreate,
  ReadingRecord,
)
STATIC_DIR = Path("static")

@asynccontextmanager
async def lifespan(app: FastAPI):

  db_path = os.getenv("SKYGUARD_DB_PATH", DEFAULT_DB_PATH)
  model_path = os.getenv("SKYGUARD_MODEL_PATH", DEFAULT_MODEL_PATH)

  init_db(db_path=db_path)
  app.state.db_path = db_path
  app.state.detector = AnomalyDetector(model_path=model_path)

  yield

  app.state.detector = None

app = FastAPI(
  title = "SkyGuard AI",
  description= "Real-time weather telemetry API with SQLite storage, Isolation Forest anomaly detection, and lazy SHAP explanations.",
  version="1.0.0",
  lifespan=lifespan,
)

if STATIC_DIR.exists():
  app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/", include_in_schema=False)
def root():
  index_file = STATIC_DIR / "index.html"
  if index_file.exists():
    return FileResponse(index_file)
  return {"service": "Skyguard AI", "docs": "/docs", "health": "/health"}

@app.get("/health", response_model=HealthResponse, tags=["System"])
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        model_loaded=getattr(app.state, "detector", None) is not None,
        database=app.state.db_path,
    )

@app.post(
  "/ingest",
  response_model=IngestResponse,
  status_code=201,
  tags=["Telemetry"],
)
def ingest_reading(payload: ReadingCreate) -> IngestResponse:
  db_path = app.state.db_path
  detector = AnomalyDetector = app.state.detector

  timestamp = payload.timestamp or (
    datetime.now(timezone.utc).replace(tzinfo=None).isoformat(timespec="seconds")
  )

  reading_data = {
    "station_id": payload.station_id,
    "timestamp": timestamp,
    "temperature": payload.temperature,
    "humidity": payload.humidity,
    "pressure": payload.pressure,
  }

  reading_id = insert_reading(reading_data, db_path=db_path)

  recent = get_recent_readings(payload.station_id, limit=12, db_path=db_path)

  result = detector.score_latest(recent, explain=True)

  alert_id = None
  if result["is_anomaly"]:
    alert_id = insert_alert(
      reading_id=reading_id,
      station_id=payload.station_id,
      timestamp=timestamp,
      anomaly_score=result["anomaly_score"],
      reason=result["reason"],
      top_features=result["top_features"],
      db_path=db_path,
    )
  return IngestResponse(
    reading_id=reading_id,
    station_id=payload.station_id,
    timestamp=timestamp,
    is_anomaly=result["is_anomaly"],
    anomaly_score=result["anomaly_score"],
    reason=result["reason"],
    top_features=result["top_features"],
    alert_id=alert_id
  )

@app.get("/readings", response_model=list[ReadingRecord], tags=["Telemetry"])
def list_readings(
  station_id: str = Query(default="ST_01", min_length=1),
  limit: int = Query(default=20, ge=1, le=500),
) -> list[ReadingRecord]:

  rows = get_recent_readings(
    station_id=station_id, limit=limit, db_path=app.state.db_path
  )
  if not rows:
    raise HTTPException(
      status_code=404,
      detail=f"No readings found for station '{station_id}'."
    )
  return rows

@app.get("/alerts", response_model=list[AlertRecord], tags=[{"Alerts"}])
def list_alerts(
  station_id: str | None = Query(default=None),
  limit: int = Query(default=50, ge=1, le=500),
) -> list[AlertRecord]:

  return get_alerts(station_id=station_id, limit=limit, db_path=app.state.db_path)

