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
```

Malformed values, out-of-range readings, and unparseable timestamps are
logged and set to NaN rather than crashing the run. A summary of gaps is
printed at the end of each run.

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
