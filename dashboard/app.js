// Dashboard for current per-station water quality readings.
//
// Data source: local ingestion bridge serving ingestion/data/cleaned.parquet.
const DATA_URL = "http://127.0.0.1:8090/api/stations";

// Illustrative status thresholds, not authoritative regulatory limits.
// Adjust once real target bands for each station are known.
const THRESHOLDS = {
  ph: { good: [6.5, 8.5], warn: [6.0, 9.0] },
  do_mg_l: { good: [6.0, Infinity], warn: [4.0, Infinity] },
  turbidity_ntu: { good: [-Infinity, 10.0], warn: [-Infinity, 50.0] },
};

const GAUGES = [
  { key: "ph", label: "pH", unit: "" },
  { key: "do_mg_l", label: "DO", unit: " mg/L" },
  { key: "turbidity_ntu", label: "Turbidity", unit: " NTU" },
];

function statusFor(key, value) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "unknown";
  }
  const bounds = THRESHOLDS[key];
  if (!bounds) return "unknown";

  const [goodLo, goodHi] = bounds.good;
  const [warnLo, warnHi] = bounds.warn;

  if (value >= goodLo && value <= goodHi) return "ok";
  if (value >= warnLo && value <= warnHi) return "warn";
  return "bad";
}

function formatValue(value, unit) {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return "no data";
  }
  return `${value}${unit}`;
}

function renderStation(station) {
  const card = document.createElement("div");
  card.className = "station-card";

  const title = document.createElement("h2");
  title.textContent = station.station_name || station.station_id;
  card.appendChild(title);

  const meta = document.createElement("div");
  meta.className = "meta";
  meta.textContent = `${station.station_id} · updated ${station.timestamp}`;
  card.appendChild(meta);

  const gauges = document.createElement("div");
  gauges.className = "gauges";

  for (const { key, label, unit } of GAUGES) {
    const value = station[key];
    const status = statusFor(key, value);

    const row = document.createElement("div");
    row.className = "gauge-row";

    const dot = document.createElement("span");
    dot.className = `status-dot status-${status}`;

    const labelEl = document.createElement("span");
    labelEl.className = "gauge-label";
    labelEl.textContent = label;

    const valueEl = document.createElement("span");
    valueEl.className = "gauge-value";
    valueEl.textContent = formatValue(value, unit);

    row.append(dot, labelEl, valueEl);
    gauges.appendChild(row);
  }

  card.appendChild(gauges);
  return card;
}

async function loadStations() {
  const container = document.getElementById("stations");
  container.textContent = "Loading...";
  const existingError = document.getElementById("data-error");
  if (existingError) existingError.remove();

  try {
    const res = await fetch(DATA_URL);
    if (!res.ok) throw new Error(`fetch failed: ${res.status}`);
    const data = await res.json();

    container.textContent = "";
    for (const station of data.stations || []) {
      container.appendChild(renderStation(station));
    }
  } catch (err) {
    container.textContent = "";
    const banner = document.createElement("div");
    banner.id = "data-error";
    banner.className = "error-banner";
    banner.textContent = `Could not load station data from ${DATA_URL}: ${err.message}`;
    document.querySelector("header").appendChild(banner);
  }
}

loadStations();
