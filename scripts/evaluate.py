from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from src.ml_engine import AnomalyDetector
from src.simulator import generate_normal_weather, inject_faults

def run_evaluation() -> None:
  detector = AnomalyDetector()

  normal_day = generate_normal_weather(num_readings=288, seed=123)
  test_data = inject_faults(normal_day)

  y_true: list[int] = []
  y_pred: list[int] = []
  by_fault: dict[str, list[int]] = {"spike": [], "flatline": [], "drift": []}

  for i, row in enumerate(test_data):
    window_slice = test_data[max(0, i-11) : i+1]
    result = detector.score_latest(window_slice, explain=False)

    actual = row["is_fault"]
    predicted = 1 if result["is_anomaly"] else 0

    y_true.append(actual)
    y_pred.append(predicted)

    ft = row["fault_type"]
    if ft in by_fault:
      by_fault[ft].append(predicted)

  tn, fp, fn, tp = confusion_matrix(y_true, y_pred).ravel()
  precision = precision_score(y_true, y_pred, zero_division=0)
  recall = recall_score(y_true, y_pred, zero_division=0)
  f1 = f1_score(y_true, y_pred, zero_division=0)

  print(f"Confusion Matrix -> TP: {tp} | FP: {fp} | FN: {fn} | TN: {tn}")
  print(f"Precision : {precision:.3f}")
  print(f"Recall    : {recall:.3f}")
  print(f"F1-Score  : {f1:.3f}")

  print("\n--- Per-Fault Detection Rate (Recall) ---")
  for fault_name, preds in by_fault.items():
      caught = sum(preds)
      total = len(preds)
      print(f"  {fault_name.upper():8s}: {caught}/{total} caught ({(caught / total) * 100:.1f}%)")


if __name__ == "__main__":
    run_evaluation()
