const state = {
  stationId: "ST-01",
  step: 0,
  streamTimer: null,
  chart: null,
  alertReadingIds: new Set(),
  lastNormalTemp: 25.0,
  selectedAlertId: null,
};

const el = {
  healthDot: document.getElementById("healthDot"),
  healthBadge: document.getElementById("healthBadge"),
  stationSelect: document.getElementById("stationSelect"),
  toggleInspectorBtn: document.getElementById("toggleInspectorBtn"),
  banner: document.getElementById("banner"),

  kpiTemp: document.getElementById("kpiTemp"),
  kpiTimestamp: document.getElementById("kpiTimestamp"),
  kpiHumidity: document.getElementById("kpiHumidity"),
  kpiPressure: document.getElementById("kpiPressure"),
  verdictCard: document.getElementById("verdictCard"),
  kpiState: document.getElementById("kpiState"),
  kpiAlertCount: document.getElementById("kpiAlertCount"),

  seedBtn: document.getElementById("seedBtn"),
  autoStreamBtn: document.getElementById("autoStreamBtn"),
  btnNormal: document.getElementById("btnNormal"),
  btnSpike: document.getElementById("btnSpike"),
  btnFreeze: document.getElementById("btnFreeze"),
  btnDrift: document.getElementById("btnDrift"),
  btnInvalid: document.getElementById("btnInvalid"),

  shapBadge: document.getElementById("shapBadge"),
  shapScoreChip: document.getElementById("shapScoreChip"),
  shapContent: document.getElementById("shapContent"),
  refreshBtn: document.getElementById("refreshBtn"),
  alertsList: document.getElementById("alertsList"),

  inspectorPanel: document.getElementById("inspectorPanel"),
  inspectorEndpoint: document.getElementById("inspectorEndpoint"),
  inspectorStatus: document.getElementById("inspectorStatus"),
  inspectorLatency: document.getElementById("inspectorLatency"),
  inspectorRequest: document.getElementById("inspectorRequest"),
  inspectorResponse: document.getElementById("inspectorResponse"),
};

function escapeHtml(str) {
  return String(str)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function showBanner(message, type = "info") {
  el.banner.textContent = message;
  el.banner.className = `banner ${type}`;
}

function hideBanner() {
  el.banner.className = "banner hidden";
}

function setBusy(busy) {
  [
    el.seedBtn,
    el.btnNormal,
    el.btnSpike,
    el.btnFreeze,
    el.btnDrift,
    el.btnInvalid,
  ].forEach((btn) => {
    btn.disabled = busy;
  });
}

function updateInspector(method, url, status, latencyMs, reqBody, resBody) {
  el.inspectorEndpoint.textContent = `${method} ${url}`;
  el.inspectorLatency.textContent = `${latencyMs} ms`;
  el.inspectorStatus.textContent = `HTTP ${status}`;

  let badgeClass = "http-badge";
  if (status >= 200 && status < 300) badgeClass += " s2xx";
  else if (status >= 400 && status < 500) badgeClass += " s4xx";
  else if (status >= 500) badgeClass += " s5xx";
  el.inspectorStatus.className = badgeClass;

  el.inspectorRequest.textContent = reqBody ? JSON.stringify(reqBody, null, 2) : "(no body)";
  el.inspectorResponse.textContent = JSON.stringify(resBody, null, 2);
}

async function apiRequest(method, url, body = null, logInspector = true) {
  const start = performance.now();
  const options = { method, headers: {} };
  if (body !== null) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  const response = await fetch(url, options);
  const latencyMs = Math.round(performance.now() - start);
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = { raw: await response.text() };
  }

  if (logInspector) {
    updateInspector(method, url, response.status, latencyMs, body, data);
  }
  return { ok: response.ok, status: response.status, data };
}

function makeNormalReading() {
  state.step += 1;
  const angle = (state.step / 288) * 2 * Math.PI;
  const noise = () => (Math.random() - 0.5) * 0.3;

  const temperature = Number((25.0 + 5.5 * Math.sin(angle) + noise()).toFixed(2));
  const humidity = Number(
    Math.min(95, Math.max(20, 60.0 - 14.0 * Math.sin(angle) + noise() * 1.5)).toFixed(2)
  );
  const pressure = Number((1013.2 + 1.8 * Math.cos(angle * 0.5) + noise() * 0.5).toFixed(2));

  state.lastNormalTemp = temperature;
  return {
    station_id: state.stationId,
    temperature,
    humidity,
    pressure,
  };
}

function initChart() {
  const ctx = document.getElementById("telemetryChart").getContext("2d");
  state.chart = new Chart(ctx, {
    type: "line",
    data: {
      labels: [],
      datasets: [
        {
          label: "Temperature (°C)",
          data: [],
          yAxisID: "yTemp",
          borderColor: "#38bdf8",
          backgroundColor: "rgba(56, 189, 248, 0.14)",
          tension: 0.3,
          borderWidth: 2,
          pointRadius: [],
          pointBackgroundColor: [],
        },
        {
          label: "Humidity (%)",
          data: [],
          yAxisID: "yHum",
          borderColor: "#34d399",
          backgroundColor: "rgba(52, 211, 153, 0.08)",
          tension: 0.3,
          borderWidth: 1.8,
          borderDash: [4, 4],
          pointRadius: 2,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 220 },
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { labels: { color: "#cbd5e1", font: { size: 12 } } },
      },
      scales: {
        x: {
          ticks: { color: "#94a3b8", maxTicksLimit: 8 },
          grid: { color: "rgba(148, 163, 184, 0.08)" },
        },
        yTemp: {
          type: "linear",
          position: "left",
          title: { display: true, text: "°C", color: "#38bdf8" },
          ticks: { color: "#38bdf8" },
          grid: { color: "rgba(148, 163, 184, 0.1)" },
        },
        yHum: {
          type: "linear",
          position: "right",
          min: 0,
          max: 100,
          title: { display: true, text: "% RH", color: "#34d399" },
          ticks: { color: "#34d399" },
          grid: { drawOnChartArea: false },
        },
      },
    },
  });
}

function renderChart(readings) {
  const labels = readings.map((r) => {
    const timePart = r.timestamp.split("T")[1] || r.timestamp;
    return timePart.slice(0, 8);
  });
  const temps = readings.map((r) => r.temperature);
  const hums = readings.map((r) => r.humidity);

  const pointRadii = readings.map((r) => (state.alertReadingIds.has(r.id) ? 6 : 2.5));
  const pointColors = readings.map((r) =>
    state.alertReadingIds.has(r.id) ? "#fb7185" : "#38bdf8"
  );

  state.chart.data.labels = labels;
  state.chart.data.datasets[0].data = temps;
  state.chart.data.datasets[0].pointRadius = pointRadii;
  state.chart.data.datasets[0].pointBackgroundColor = pointColors;
  state.chart.data.datasets[1].data = hums;
  state.chart.update();
}

function renderLatestKpis(latestReading, ingestResult = null) {
  if (!latestReading) {
    el.kpiTemp.textContent = "-- °C";
    el.kpiHumidity.textContent = "-- %";
    el.kpiPressure.textContent = "-- hPa";
    el.kpiTimestamp.textContent = "No readings yet — click Seed 10 Healthy";
    el.kpiState.textContent = "STANDBY";
    el.kpiState.className = "kpi-value";
    el.verdictCard.className = "card kpi-card";
    return;
  }

  el.kpiTemp.textContent = `${latestReading.temperature.toFixed(1)} °C`;
  el.kpiHumidity.textContent = `${latestReading.humidity.toFixed(1)} %`;
  el.kpiPressure.textContent = `${latestReading.pressure.toFixed(1)} hPa`;
  el.kpiTimestamp.textContent = `Last update: ${latestReading.timestamp}`;

  if (ingestResult) {
    if (ingestResult.is_anomaly) {
      el.kpiState.textContent = "ANOMALY";
      el.kpiState.className = "kpi-value anomaly";
      el.verdictCard.className = "card kpi-card status-anomaly";
    } else {
      el.kpiState.textContent = "NORMAL";
      el.kpiState.className = "kpi-value normal";
      el.verdictCard.className = "card kpi-card status-ok";
    }
  }
}

function renderShapPanel(result) {
  if (!result) {
    el.shapBadge.textContent = "IDLE";
    el.shapBadge.className = "pill";
    el.shapScoreChip.textContent = "Score: --";
    el.shapContent.className = "shap-empty";
    el.shapContent.textContent =
      "No active anomaly selected. Inject a fault or click an alert below to inspect feature attribution.";
    return;
  }

  const scoreText =
    typeof result.anomaly_score === "number"
      ? `Score: ${result.anomaly_score.toFixed(4)}`
      : "Score: --";
  el.shapScoreChip.textContent = scoreText;

  if (!result.is_anomaly) {
    el.shapBadge.textContent = "SKIPPED (HEALTHY)";
    el.shapBadge.className = "pill pill-ok";
    el.shapContent.className = "shap-empty";
    el.shapContent.textContent =
      "Normal operation — Lazy SHAP skipped TreeExplainer to keep API latency low.";
    return;
  }

  el.shapBadge.textContent = "SHAP ACTIVE";
  el.shapBadge.className = "pill pill-active";
  el.shapContent.className = "";

  const entries = Object.entries(result.top_features || {});
  const barsHtml = entries
    .map(([feature, pct]) => {
      const safePct = Math.min(100, Math.max(0, Number(pct)));
      return `
        <div>
          <div class="shap-row-head">
            <span class="shap-feat-name">${escapeHtml(feature)}</span>
            <span class="shap-pct">${safePct.toFixed(1)}%</span>
          </div>
          <div class="shap-track">
            <div class="shap-fill" style="width: ${safePct}%"></div>
          </div>
        </div>`;
    })
    .join("");

  el.shapContent.innerHTML = `
    <div class="shap-reason">${escapeHtml(result.reason)}</div>
    <div class="shap-bars">${barsHtml || '<div class="shap-empty">No SHAP weights returned.</div>'}</div>
  `;
}

function renderAlertsList(alerts) {
  el.kpiAlertCount.textContent = `${alerts.length} alert${alerts.length === 1 ? "" : "s"} recorded`;
  state.alertReadingIds = new Set(alerts.map((a) => a.reading_id));

  if (!alerts.length) {
    el.alertsList.innerHTML = `<li class="alerts-empty">No alerts recorded for ${escapeHtml(state.stationId)}.</li>`;
    return;
  }

  el.alertsList.innerHTML = "";
  alerts.forEach((alert) => {
    const li = document.createElement("li");
    li.className = `alert-item${state.selectedAlertId === alert.id ? " selected" : ""}`;
    const timePart = (alert.timestamp.split("T")[1] || alert.timestamp).slice(0, 8);
    li.innerHTML = `
      <div class="alert-top">
        <span>#${alert.id} • ${escapeHtml(timePart)}</span>
        <span>score ${Number(alert.anomaly_score).toFixed(3)}</span>
      </div>
      <div class="alert-reason">${escapeHtml(alert.reason)}</div>
    `;
    li.addEventListener("click", () => {
      state.selectedAlertId = alert.id;
      document
        .querySelectorAll(".alert-item")
        .forEach((item) => item.classList.remove("selected"));
      li.classList.add("selected");
      renderShapPanel({
        is_anomaly: true,
        anomaly_score: Number(alert.anomaly_score),
        reason: alert.reason,
        top_features: alert.top_features,
      });
      showBanner(`Inspecting Alert #${alert.id} (${alert.station_id})`, "info");
    });
    el.alertsList.appendChild(li);
  });
}

async function checkHealth() {
  try {
    const res = await apiRequest("GET", "/health", null, false);
    if (res.ok && res.data.model_loaded) {
      el.healthDot.className = "brand-dot online";
      el.healthBadge.className = "status-pill ok";
      el.healthBadge.textContent = "API Online • ML Ready";
    } else {
      el.healthDot.className = "brand-dot offline";
      el.healthBadge.className = "status-pill err";
      el.healthBadge.textContent = "Model Not Loaded";
    }
  } catch {
    el.healthDot.className = "brand-dot offline";
    el.healthBadge.className = "status-pill err";
    el.healthBadge.textContent = "API Offline";
  }
}

async function refreshDashboard(latestIngest = null) {
  const station = encodeURIComponent(state.stationId);

  const alertsRes = await apiRequest("GET", `/alerts?station_id=${station}&limit=25`, null, false);
  const alerts = alertsRes.ok && Array.isArray(alertsRes.data) ? alertsRes.data : [];
  renderAlertsList(alerts);

  const readingsRes = await apiRequest("GET", `/readings?station_id=${station}&limit=40`, null, false);
  if (readingsRes.status === 404) {
    renderChart([]);
    renderLatestKpis(null);
    return;
  }

  if (readingsRes.ok && Array.isArray(readingsRes.data)) {
    renderChart(readingsRes.data);
    const latest = readingsRes.data[readingsRes.data.length - 1];
    renderLatestKpis(latest, latestIngest);
  }
}

async function sendReading(payload, refreshAfter = true) {
  const res = await apiRequest("POST", "/ingest", payload, true);
  if (res.status === 201) {
    state.selectedAlertId = res.data.alert_id || null;
    renderShapPanel(res.data);
    if (refreshAfter) await refreshDashboard(res.data);
  }
  return res;
}

async function handleSeedBaseline() {
  setBusy(true);
  try {
    showBanner(`Seeding 10 healthy readings for ${state.stationId}...`, "info");
    let lastResult = null;
    for (let i = 0; i < 10; i++) {
      const res = await sendReading(makeNormalReading(), false);
      if (res.ok) lastResult = res.data;
    }
    await refreshDashboard(lastResult);
    showBanner(`Seeded 10 healthy baseline readings for ${state.stationId}.`, "ok");
  } finally {
    setBusy(false);
  }
}

async function handleSendNormal() {
  setBusy(true);
  try {
    hideBanner();
    await sendReading(makeNormalReading(), true);
  } finally {
    setBusy(false);
  }
}

async function handleInjectSpike() {
  setBusy(true);
  try {
    const base = makeNormalReading();
    base.temperature = Number(Math.min(68.0, base.temperature + 28.0).toFixed(2));
    const res = await sendReading(base, true);
    if (res.ok && res.data.is_anomaly) {
      showBanner(`Spike caught! Alert #${res.data.alert_id}: ${res.data.reason}`, "danger");
    } else {
      showBanner("Spike sent — seed 10 healthy readings first if this station is empty.", "warn");
    }
  } finally {
    setBusy(false);
  }
}

async function handleInjectFreeze() {
  setBusy(true);
  try {
    showBanner("Freezing sensor at 26.40°C across 6 consecutive readings...", "info");
    const frozen = {
      station_id: state.stationId,
      temperature: 26.4,
      humidity: 58.0,
      pressure: 1013.2,
    };
    let lastRes = null;
    for (let i = 0; i < 6; i++) {
      lastRes = await sendReading(frozen, false);
    }
    await refreshDashboard(lastRes?.data || null);
    if (lastRes?.data?.is_anomaly) {
      showBanner(`Frozen sensor caught! Alert #${lastRes.data.alert_id}: ${lastRes.data.reason}`, "danger");
    }
  } finally {
    setBusy(false);
  }
}

async function handleInjectDrift() {
  setBusy(true);
  try {
    showBanner("Injecting progressive thermal drift (+3.5°C per step × 6)...", "info");
    let temp = state.lastNormalTemp;
    let lastRes = null;
    for (let i = 0; i < 6; i++) {
      temp = Number(Math.min(68.0, temp + 3.5).toFixed(2));
      const reading = {
        station_id: state.stationId,
        temperature: temp,
        humidity: Number(Math.max(10.0, 55.0 - i * 4.5).toFixed(2)),
        pressure: 1012.8,
      };
      lastRes = await sendReading(reading, false);
    }
    await refreshDashboard(lastRes?.data || null);
    if (lastRes?.data?.is_anomaly) {
      showBanner(`Sensor drift caught! Alert #${lastRes.data.alert_id}: ${lastRes.data.reason}`, "danger");
    }
  } finally {
    setBusy(false);
  }
}

async function handleTest422() {
  setBusy(true);
  try {
    const badPayload = {
      station_id: state.stationId,
      temperature: 26.5,
      humidity: 180.0,
      pressure: 1013.2,
    };
    const res = await apiRequest("POST", "/ingest", badPayload, true);
    if (res.status === 422) {
      el.inspectorPanel.classList.remove("hidden");
      el.toggleInspectorBtn.textContent = "Hide API JSON";
      const firstErr = res.data?.detail?.[0];
      const field = firstErr?.loc?.join(".") || "humidity";
      const msg = firstErr?.msg || "Validation failed";
      showBanner(
        `Blocked by Pydantic (422 Unprocessable Entity) — ${field}: ${msg}. Inspect raw JSON below.`,
        "purple"
      );
    }
  } finally {
    setBusy(false);
  }
}

function stopStream() {
  if (state.streamTimer) {
    clearInterval(state.streamTimer);
    state.streamTimer = null;
    el.autoStreamBtn.textContent = "Start Auto Stream";
    el.autoStreamBtn.classList.remove("active");
  }
}

function toggleStream() {
  if (state.streamTimer) {
    stopStream();
    return;
  }

  el.autoStreamBtn.textContent = "Stop Auto Stream";
  el.autoStreamBtn.classList.add("active");
  sendReading(makeNormalReading(), true);
  state.streamTimer = setInterval(() => {
    sendReading(makeNormalReading(), true);
  }, 2000);
}

document.addEventListener("DOMContentLoaded", async () => {
  initChart();

  el.stationSelect.addEventListener("change", async (e) => {
    stopStream();
    state.stationId = e.target.value;
    state.selectedAlertId = null;
    hideBanner();
    renderShapPanel(null);
    await refreshDashboard();
  });

  el.autoStreamBtn.addEventListener("click", toggleStream);
  el.refreshBtn.addEventListener("click", () => refreshDashboard());
  el.seedBtn.addEventListener("click", handleSeedBaseline);
  el.btnNormal.addEventListener("click", handleSendNormal);
  el.btnSpike.addEventListener("click", handleInjectSpike);
  el.btnFreeze.addEventListener("click", handleInjectFreeze);
  el.btnDrift.addEventListener("click", handleInjectDrift);
  el.btnInvalid.addEventListener("click", handleTest422);

  el.toggleInspectorBtn.addEventListener("click", () => {
    const hidden = el.inspectorPanel.classList.toggle("hidden");
    el.toggleInspectorBtn.textContent = hidden ? "API JSON Peek" : "Hide API JSON";
  });

  await checkHealth();
  await refreshDashboard();
});