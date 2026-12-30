from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import shap
from sklearn.ensemble import IsolationForest

from src.features import FEATURE_COLUMNS, SENSORS, compute_features
from src.simulator import generate_normal_weather

DEFAULT_MODEL_PATH = "models/isolation_forest.joblib"

def train_model(
    readings: list[dict] | None = None,
    model_path: str = DEFAULT_MODEL_PATH,
    contamination: float = 0.02,
) -> IsolationForest:
  if readings is None:
    readings = generate_normal_weather(num_readings=1440, seed=42)

  feat_df = compute_features(readings)
  X_train = feat_df[FEATURE_COLUMNS]

  model = IsolationForest(
    n_estimators=200,
    contamination = contamination,
    random_state =42,
  )
  model.fit(X_train)

  Path(model_path).parent.mkdir(parents=True, exist_ok=True)
  joblib.dump(model, model_path)
  return model

def build_reason(top_feature: str, row_df: pd.DataFrame) -> str:
  value = float(row_df[top_feature].iloc[0])

  if top_feature.endswith("_diff"):
    sensor = top_feature.replace("_diff", "")
    return f"Sudden {sensor} spike or drop detected"
  if top_feature.endswith("_rolling_std"):
    sensor = top_feature.replace("_rolling_std", "")
    if value < 0.05:
      return f"Frozen/ flatlined {sensor} sensor (near-zero variance)"
    return f"Extreme {sensor} volatility or spike detected"
  if top_feature.endswith("_mean_dev"):
    sensor = top_feature.replace("_mean_dev", "")
    return f"Sustained {sensor} drift away from recent trend"
  return f"Unusual {top_feature} level outside normal operating range"

class AnomalyDetector:
  def __init__(self, model_path: str = DEFAULT_MODEL_PATH) -> None:
    path = Path(model_path)
    if not path.exists():
      self.model = train_model(model_path = model_path)
    else:
      self.model = joblib.load(path)

    self._explainer: shap.TreeExplainer | None = None

  def explain_row(self, row_df: pd.DataFrame) -> tuple[str, dict[str, float]]:
    if self._explainer is None:
      self._explainer = shap.TreeExplainer(self.model)

    raw_shap = self._explainer.shap_values(row_df)
    values = np.asarray(raw_shap).reshape(-1)

    contributions = {
      col: float(val) for col, val in zip(FEATURE_COLUMNS, values)
    }
    negative_only = {col: abs(val) for col, val in contributions.items() if val < 0}
    ranked_source = negative_only if negative_only else{
      col: abs(val) for col, val in contributions.items()
    }

    total_impacts = sum(ranked_source.values()) or 1.0
    top_3 = sorted(ranked_source.items(), key = lambda x: x[1], reverse=True)[:3]

    top_features = {
      col: round((impact / total_impacts) * 100, 1) for col, impact in top_3
    }
    reason = build_reason(top_3[0][0], row_df)
    return reason, top_features

  def score_latest(
        self, recent_readings: list[dict], window: int = 6, explain: bool = True
    ) -> dict:

        feat_df = compute_features(recent_readings, window=window)
        latest_X = feat_df[FEATURE_COLUMNS].iloc[[-1]]

        if len(recent_readings) >= 4:
            tail = recent_readings[-4:]
            for sensor in ("temperature", "humidity", "pressure"):
                vals = [float(r[sensor]) for r in tail]
                if max(vals) - min(vals) < 1e-6:
                    return {
                        "is_anomaly": True,
                        "anomaly_score": -0.5,
                        "reason": f"Frozen/flatlined {sensor} sensor (identical repeated readings)",
                        "top_features": {f"{sensor}_rolling_std": 100.0},
                    }

        prediction = int(self.model.predict(latest_X)[0])
        score = round(float(self.model.decision_function(latest_X)[0]), 4)
        is_anomaly = prediction == -1

        if not is_anomaly:
            return {
                "is_anomaly": False,
                "anomaly_score": score,
                "reason": "Normal operation",
                "top_features": {},
            }

        if not explain:
            return {
                "is_anomaly": True,
                "anomaly_score": score,
                "reason": "Anomaly detected",
                "top_features": {},
            }

        reason, top_features = self.explain_row(latest_X)
        return {
            "is_anomaly": True,
            "anomaly_score": score,
            "reason": reason,
            "top_features": top_features,
        }

if __name__ == "__main__":
  print("Training Isolation Forest on 5 days of healthy weather...")
  train_model()
  print(f"Saved model to {DEFAULT_MODEL_PATH}\n")

  detector = AnomalyDetector()

  normal_window = generate_normal_weather(num_readings=12, seed=99)
  print("1) HEALTHY READING:")
  print(" ", detector.score_latest(normal_window))

  spike_window = [row.copy() for row in normal_window]
  spike_window[-1]["temperature"] = round(spike_window[-1]["temperature"] + 25.0, 2)
  print("\n2) SPIKE FAULT (+25°C):")
  print("  ", detector.score_latest(spike_window))

  flatline_window = [row.copy() for row in normal_window]
  for row in flatline_window[-6:]:
    row["temperature"] = 26.40
  print("\n3 FLATLINE FAULT (Frozen at 26.40C):")
  print(" ", detector.score_latest(flatline_window))

  
