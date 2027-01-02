# SkyGuard AI — Real-Time Weather Telemetry & Explainable Anomaly Detector

A full-stack Python backend and interactive **Mission Control** web interface that ingests weather-station telemetry (Temperature, Humidity, Atmospheric Pressure), blocks physically impossible payloads, stores readings in raw SQLite, detects broken sensors (spikes, frozen flatlines, and calibration drift), and explains every alert in plain English with **SHAP**.

- **Live Mission Control UI:** https://skyguard-ai-9di8.onrender.com
- **Interactive Swagger API Docs:** https://skyguard-ai-9di8.onrender.com/docs

---

## System Architecture

```text
Weather Station / Simulator / Sabotage UI
        │  POST /ingest (JSON)
        ▼
FastAPI + Pydantic Boundary Validation  ──► Invalid bounds (e.g. humidity=180%) → HTTP 422
        │  Valid reading
        ▼
Raw SQLite Storage (readings table + composite index on station_id, timestamp)
        │  Fetch last 12 readings (oldest → newest)
        ▼
Pandas Rolling Feature Engine (diff, rolling_std, mean_dev across 3 sensors = 12 features)
        │
        ▼
Hybrid Anomaly Detector (4-Reading Flatline Guardrail + Scikit-Learn Isolation Forest)
        │
        ├── Normal (~95%+ traffic) ──► Skip SHAP (low latency) ──► HTTP 201 JSON
        └── Anomaly Flagged        ──► Lazy SHAP TreeExplainer ──► Save to alerts table + HTTP 201 JSON