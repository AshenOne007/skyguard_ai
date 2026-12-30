import pandas as pd

SENSORS = ["temperature", "humidity", "pressure"]

FEATURE_COLUMNS = [
  col 
  for sensor in SENSORS
  for col in (
    sensor,
    f"{sensor}_diff",
    f"{sensor}_rolling_std",
    f"{sensor}_mean_dev",
  )
]

def compute_features(readings: list[dict], window: int = 6) -> pd.DataFrame:
  df = pd.DataFrame(readings).copy()

  for sensor in SENSORS:
    df[f"{sensor}_diff"] = df[sensor].diff().fillna(0.0)

    df[f"{sensor}_rolling_std"] = (
      df[sensor].rolling(window=window, min_periods=2).std().bfill().fillna(0.0)
    )

    rolling_mean = df[sensor].rolling(window=window,min_periods=1).mean()
    df[f"{sensor}_mean_dev"] = df[sensor] - rolling_mean

  return df

if __name__ == "__main__":
  from src.simulator import generate_normal_weather

  sample = generate_normal_weather(num_readings=16)
  for row in sample[10:]:
    row["temperature"] = 26.40

  feat_df = compute_features(sample)
  cols = [
    "temperature",
    "temperature_diff",
    "temperature_rolling_std",
    "temperature_mean_dev",
  ] 
  print(feat_df[cols].round(3).to_string())