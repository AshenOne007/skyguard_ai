from copy import deepcopy
from datetime import datetime, timedelta
import numpy as np

def generate_normal_weather(
    station_id: str = "ST-01",
    num_readings: int = 288,
    interval_minutes: int = 5,
    seed: int = 42,
) -> list [dict]:

  rng = np.random.default_rng(seed)
  start_time = datetime(2026,12,29,0,0,0)

  hours = np.arange(num_readings) * (interval_minutes/60.0)
  daily_cycle = 2 * np.pi * (hours/24.0)

  temps = 25.0 + 6.0 * np.sin(daily_cycle) + rng.normal(0, 0.2, size=num_readings)

  humidities =  np.clip(
    60.0 - 15.0 * np.sin(daily_cycle) + rng.normal(0, 0.5, size = num_readings),
    0.0,
    100.0
  )

  pressures = (
    1013.25 + 4.0 * np.cos(daily_cycle / 2.0) + rng.normal(0, 0.15, size = num_readings)
  )

  readings = []
  for i in range(num_readings):
    ts = (start_time + timedelta(minutes=i * interval_minutes)).isoformat()
    readings.append({
      "station_id": station_id,
      "timestamp": ts,
      "temperature": round(float(temps[i]), 2),
      "humidity": round(float(humidities[i]), 2),
      "pressure": round(float(pressures[i]), 2),
      "is_fault": 0,
      "fault_type": "normal",
    })
  return readings

def inject_faults(readings: list[dict]) ->list[dict]:
  n = len(readings)
  if n < 60:
    raise ValueError("Need at least 60 readings to inject all three fault types.")

  data =  deepcopy(readings)

  spike_start = int(n * 0.20)
  for i in range(spike_start, spike_start + 2):
    data[i]["temperature"] = round(data[i]["temperature"] + 25.0, 2)
    data[i]["is_fault"] = 1
    data[i]["fault_type"] = "spike"

  flatline_start = int(n * 0.45)
  frozen_temp = data[flatline_start - 1]["temperature"]
  for i in range(flatline_start, flatline_start + 10):
    data[i]["temperature"] = frozen_temp
    data[i]["is_fault"] = 1
    data[i]["fault_type"] = "flatline"

  drift_start = int(n * 0.75)
  for step, i in enumerate(range(drift_start, drift_start + 20), start=1):
    data[i]["temperature"] = round(data[i]["temperature"] + (0.5 * step), 2)
    data[i]["is_fault"] = 1
    data[i]["fault_type"] = "drift"

  return data

if __name__ == "__main__":
  normal_data = generate_normal_weather(station_id="ST-01", num_readings=288)
  faulty_data = inject_faults(normal_data)

  counts = {}
  for row in faulty_data:
    ft = row["fault_type"]
    counts[ft] = counts.get(ft,0) + 1

  print("Generated counts:", counts)
  print("\n--- Sample Fault Row ---")
  for target in ("spike", "flatline", "drift"):
    samples = [r for r in faulty_data if r["fault_type"] == target][:3]
    print(f"/n[{target.upper()}]")
    for s in samples:
      print(f" {s['timestamp']} | temp=s{s['temperature']}°C | hum={s['humidity']}% | press={s['pressure']} hPa")


