from pydantic import BaseModel, Field, ValidationError

class ReadingCreate(BaseModel):

  station_id: str = Field(..., min_length=1, max_length=50, examples=["ST-01"])
  timestamp: str | None = Field(default=None, examples=["2026-12-31T12:00:00"])
  temperature: float = Field(..., ge=-60.0, le=70.0, examples=[26.5])
  humidity: float = Field(..., ge=0.0, le=100.0, examples=[58.0])
  pressure: float = Field(..., ge=870.0, le=1085.0, examples=[1013.2])

class ReadingRecord(BaseModel):

  id: int
  station_id: str
  timestamp: str
  temperature: float
  humidity: float
  pressure: float

class IngestResponse(BaseModel):

  reading_id: int
  station_id: str
  timestamp: str
  is_anomaly: bool
  anomaly_score: float
  reason: str
  top_features: dict[str, float]
  alert_id: int | None = None

class AlertRecord(BaseModel):

  id: int
  reading_id: int
  station_id: str
  timestamp: str
  anomaly_score: float
  reason: str
  top_features: dict[str, float]

class HealthResponse(BaseModel):

  status: str
  model_loaded: bool
  database: str

if __name__ == "__main__":
  good = ReadingCreate(
    station_id="ST-01",
    temperature=26.4,
    humidity=58.0,
    pressure=1013.2,
  )
  print("VALID READING PASSED:", good.model_dump())

  try:
    ReadingCreate(
      station_id="ST-01",
      temperature=26.4,
      humidity=180.0,
      pressure=1013.2,
    )
  except ValidationError as exc:
    print("\n INVALID READING BLOCKED (humidity=180):")
    for err in exc.errors():
      print(f" Field: {err['loc']} | Rule: {err['msg']}")