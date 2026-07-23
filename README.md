# ganges-sentinel

Water quality monitoring scaffold: ingestion, anomaly analysis, an ONNX
inference service, and a status dashboard. Everything here is a minimal
skeleton — no Docker, Kubernetes, message queues, or extra databases are
wired in.

All sample readings shipped in this repo (`dashboard/mock_data.json`) are
clearly-labeled placeholders, not real CPCB data.

## Structure

```
ingestion/    Python — poll/parse CPCB-style CSV drops into cleaned CSV/Parquet
analysis/     Python — single-sensor anomaly rules + short-gap imputation
inference/    Rust   — axum HTTP service that scores a reading via an ONNX model
dashboard/    static HTML/JS — per-station readings with color-coded gauges
```

## ingestion (Python)

```
cd ingestion
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# drop raw CPCB-style CSVs into data/incoming/, then:
python3 poll_cpcb.py --incoming-dir data/incoming --out data/cleaned.parquet

# optional fetch wrapper for a configured CSV endpoint:
CPCB_CSV_URL=https://example.invalid/cpcb.csv python3 fetch_cpcb.py
```

Malformed values, out-of-range readings, and unparseable timestamps are
logged and set to NaN rather than crashing the run. A summary of gaps is
printed at the end of each run.

`fetch_cpcb.py` is a scaffold wrapper: it logs a clear error when no
placeholder CPCB URL/config is provided, downloads a CSV drop into
`data/incoming/` when configured, then calls `poll_cpcb.py`.

## analysis (Python)

```
cd analysis
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install pytest  # for running tests

pytest tests/
```

`rules.py` has three independent, testable rule functions:
- `zscore_outliers` — windowed z-score for single-point outliers
- `flat_line` — repeated-identical-value detection
- `drift` — rolling-median trend detection

`imputation.py` has `impute_short_gaps`, which only fills gaps up to a
configurable maximum length and leaves longer gaps as NaN.

## inference (Rust)

Requires a Rust toolchain (`rustup`) and `cargo`.

```
cd inference
cargo run
```

By default it looks for an ONNX model at `./model.onnx` and binds to
`127.0.0.1:8080`. Both are overridable:

```
ONNX_MODEL_PATH=/path/to/model.onnx BIND_ADDR=0.0.0.0:8080 cargo run
```

No model is bundled with this scaffold. If none is found at the
configured path, the service still starts and `/score` falls back to a
clearly-labeled placeholder rule (`model_loaded: false` in the response)
so the HTTP contract can be exercised before a trained model exists.

```
curl -s localhost:8080/score \
  -H 'content-type: application/json' \
  -d '{"station_id":"S1","ph":7.1,"do_mg_l":6.2,"bod_mg_l":2.5,"cod_mg_l":10,"turbidity_ntu":5,"conductivity_us_cm":400,"nitrate_mg_l":1,"chloride_mg_l":25,"temperature_c":23}'
```

Malformed JSON returns `400`; out-of-range or non-finite field values
return `422` with a message naming the offending field(s).

## dashboard

Plain HTML/JS, no build step or framework.

```
python3 ingestion/stations_api.py --parquet ingestion/data/cleaned.parquet

cd dashboard
python3 -m http.server 8000
# open http://localhost:8000
```

The dashboard reads `http://127.0.0.1:8090/api/stations` by default. The
small Python bridge serves the latest row per station from
`ingestion/data/cleaned.parquet`.

## Design docs

See [NOTES.md](NOTES.md) for design decisions and dead ends, kept
up to date by whoever is driving this project.
