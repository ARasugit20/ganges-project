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
