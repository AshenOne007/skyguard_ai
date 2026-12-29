from contextlib import closing
import json
from pathlib import Path
import sqlite3

DEFAULT_DB_PATH = "data/skyguard.db"

def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
  Path(db_path).parent.mkdir(parents=True, exist_ok=True)
  conn = sqlite3.connect(db_path)
  conn.row_factory = sqlite3.Row
  conn.execute("PRAGMA foreign_keys = ON;")
  return conn

def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
  with closing(get_connection(db_path)) as conn:
    with conn:
      conn.execute("""
       CREATE TABLE IF NOT EXISTS readings (
           id INTEGER PRIMARY KEY AUTOINCREMENT,
           station_id TEXT NOT NULL,
           timestamp TEXT NOT NULL,
           temperature REAL NOT NULL,
           humidity REAL NOT NULL,
           pressure REAL NOT NULL
          );
      """)

      conn.execute("""
        CREATE TABLE IF NOT EXISTS alerts (
           id INTEGER PRIMARY KEY AUTOINCREMENT,
           reading_id INTEGER NOT NULL,
           station_id TEXT NOT NULL,
           timestamp TEXT NOT NULL,
           anomaly_score REAL NOT NULL,
           reason TEXT NOT NULL,
           top_features TEXT NOT NULL,
           FOREIGN KEY (READING_ID) REFERENCES readings(id)
          );
      """)

      conn.execute(""" 
        CREATE INDEX IF NOT EXISTS idx_readings_station_time
        ON readings (station_id, timestamp);
     """)

def insert_reading(reading: dict, db_path: str = DEFAULT_DB_PATH) -> int:
  sql = """
      INSERT INTO readings (station_id, timestamp, temperature, humidity, pressure)
      VALUES (?, ?, ?, ?, ?);
  """
  params = (
    reading["station_id"],
    reading["timestamp"],
    reading["temperature"],
    reading["humidity"],
    reading["pressure"],
  )
  with closing(get_connection(db_path)) as conn:
    with conn:
      cursor = conn.execute(sql, params)
      return cursor.lastrowid

def insert_readings_bulk(readings: list[dict], db_path: str = DEFAULT_DB_PATH) -> int:
  sql = """
    INSERT INTO readings (station_id, timestamp, temperature, humidity, pressure)
    VALUES (?, ?, ?, ?, ?);
  """ 
  row = [
    (r["station_id"], r["timestamp"], r["temperature"], r["humidity"], r["pressure"])
    for r in readings
  ]
  with closing(get_connection(db_path)) as conn:
    with conn:
      cursor = conn.executemany(sql, row)
      return cursor.rowcount

def get_recent_readings(
    station_id: str,
    limit: int = 20,
    db_path: str = DEFAULT_DB_PATH,
) -> list[dict]:
  sql = """
      SELECT id, station_id, timestamp, temperature, humidity, pressure
      FROM readings
      WHERE station_id = ?
      ORDER BY timestamp DESC
      LIMIT ?;  
  """
  with closing(get_connection(db_path)) as conn:
    rows = conn.execute(sql, (station_id, limit)).fetchall()
    return [dict(row) for row in reversed(rows)]

def insert_alert (
    reading_id: int,
    station_id: str,
    timestamp: str,
    anomaly_score: float,
    reason: str,
    top_features: dict,
    db_path: str = DEFAULT_DB_PATH,
) -> int:
  sql = """
     INSERT INTO alerts (reading_id, station_id, timestamp, anomaly_score, reason, top_features)
     VALUES (?, ?, ?, ?, ?, ?); 
  """
  params = (
     reading_id,
     station_id,
     timestamp,
     anomaly_score,
     reason,
     json.dumps(top_features),
  )
  with closing(get_connection(db_path)) as conn:
    with conn:
      cursor = conn.execute(sql, params)
      return cursor.lastrowid

def get_alerts(
    station_id: str | None = None,
    limit: int = 50,
    db_path: str = DEFAULT_DB_PATH,
) -> list[dict]:
  with closing(get_connection(db_path)) as conn:
    if station_id:
      sql = """
          SELECT id, reading_id, station_id, timestamp, anomaly_score, reason, top_features
          FROM alerts
          WHERE station_id = ?
          ORDER BY timestamp DESC
          LIMIT ?; 
      """
      rows = conn.execute(sql, (station_id,limit,)).fetchall()
    else:
      sql = """
          SELECT id, reading_id, station_id, timestamp, anomaly_score, reason, top_features
          FROM alerts
          ORDER BY timestamp DESC
          LIMIT ?; 
      """
      rows = conn.execute(sql, (limit,)).fetchall()

  results = []
  for row in rows:
    item = dict(row)
    item["top_features"] = json.loads(item["top_features"])
    results.append(item)
  return results

if __name__ == "__main__":
  from src.simulator import generate_normal_weather, inject_faults

  db_file = Path(DEFAULT_DB_PATH)
  if db_file.exists():
    db_file.unlink()

  init_db()
  data = inject_faults(generate_normal_weather(station_id="ST-01", num_readings=288))
  inserted = insert_readings_bulk(data)
  print(f"Inserted {inserted} reading into {DEFAULT_DB_PATH}")

  recent = get_recent_readings("ST-01", limit=3)
  print("\nLatest 3 readings (oldest -> newest):")
  for r in recent:
    print(" ", r)

  sample_alert_id = insert_alert(
    reading_id = recent[-1]["id"],
    station_id = "ST-01",
    timestamp = recent[-1]["timestamp"],
    anomaly_score = -0.24,
    reason = "Test alert: temperature spike detected",
    top_features = {"temp_delta": 0.82, "temp_rolling_std": 0.18},
  )
  print(f"\nInserted Sample alert ID: {sample_alert_id}")
  print("Fetched alerts:", get_alerts("ST-01"))

  with closing(get_connection()) as conn:
    plan = conn.execute(
      "EXPLAIN QUERY PLAN SELECT * FROM readings WHERE station_id = ? ORDER BY timestamp DESC LIMIT 5",
      ("ST-01",),
    ).fetchall()
  print("\nSQLite Query Plan:")
  for step in plan:
    print(" ", step["detail"])

