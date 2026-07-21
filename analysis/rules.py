"""
Single-sensor anomaly rule engine.

Each rule takes a pandas Series of readings (indexed by time, single
sensor/parameter) and returns a boolean Series of the same length flagging
anomalous points. Rules are independent and intended to be combined by the
caller (e.g. `flags = zscore_outliers(s) | flat_line(s) | drift(s)`).
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def zscore_outliers(
    series: pd.Series,
    window: int = 24,
    threshold: float = 3.0,
    min_periods: int = 5,
) -> pd.Series:
    """Flag single-point outliers using a rolling windowed z-score.

    For each point, compute the mean/std of the `window` readings strictly
    before it (via shift(1), so the point being scored can't skew its own
    baseline) and flag points whose absolute z-score exceeds `threshold`.
    """
    baseline = series.shift(1)
    rolling_mean = baseline.rolling(window, min_periods=min_periods).mean()
    rolling_std = baseline.rolling(window, min_periods=min_periods).std()

    with np.errstate(divide="ignore", invalid="ignore"):
        z = (series - rolling_mean) / rolling_std
    flags = z.abs() > threshold
    return flags.fillna(False)
