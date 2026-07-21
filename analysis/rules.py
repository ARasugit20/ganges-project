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


def flat_line(
    series: pd.Series,
    run_length: int = 5,
    atol: float = 1e-9,
) -> pd.Series:
    """Flag runs of `run_length` or more consecutive near-identical values.

    A stuck sensor often reports the exact same reading repeatedly instead
    of failing outright; this catches that pattern. Every point in a
    qualifying run is flagged, not just the ones past the threshold.
    """
    changed = series.diff().abs().gt(atol)
    changed.iloc[0] = True
    changed = changed.fillna(True)  # treat gaps next to NaNs as run boundaries

    run_id = changed.cumsum()
    run_size = series.groupby(run_id).transform("size")

    flags = run_size >= run_length
    return flags.fillna(False)


def drift(
    series: pd.Series,
    window: int = 48,
    slope_threshold: float = 0.05,
    min_periods: int = 10,
) -> pd.Series:
    """Flag sustained drift using the trend of a rolling median.

    Computes a rolling median to smooth noise, then flags points where the
    normalized change in that median over the window (a proxy for slope)
    exceeds `slope_threshold` fraction of the rolling median's own scale.
    """
    rolling_median = series.rolling(window, min_periods=min_periods).median()
    median_change = rolling_median.diff(window - 1)

    scale = rolling_median.abs().clip(lower=1e-9)
    normalized_change = (median_change / scale).abs()

    flags = normalized_change > slope_threshold
    return flags.fillna(False)
