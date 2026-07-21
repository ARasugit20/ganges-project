import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from imputation import impute_short_gaps
from rules import drift, flat_line, zscore_outliers


def test_zscore_outliers_flags_spike():
    values = [7.0] * 20 + [15.0] + [7.0] * 5
    series = pd.Series(values)
    flags = zscore_outliers(series, window=10, threshold=3.0, min_periods=5)
    assert flags.iloc[20]
    assert not flags.iloc[:20].any()


def test_zscore_outliers_ignores_stable_series():
    series = pd.Series([7.0] * 30)
    flags = zscore_outliers(series, window=10, min_periods=5)
    assert not flags.any()


def test_flat_line_detects_stuck_sensor():
    values = [7.1, 7.2, 7.0] + [6.8] * 6 + [7.3, 7.5]
    series = pd.Series(values)
    flags = flat_line(series, run_length=5)
    assert flags.iloc[3:9].all()
    assert not flags.iloc[:3].any()


def test_flat_line_ignores_varying_series():
    series = pd.Series([7.0, 7.1, 7.05, 7.2, 7.15, 7.3])
    flags = flat_line(series, run_length=5)
    assert not flags.any()


def test_drift_detects_sustained_trend():
    values = np.concatenate([np.full(20, 7.0), np.linspace(7.0, 9.5, 40)])
    series = pd.Series(values)
    flags = drift(series, window=20, slope_threshold=0.05, min_periods=10)
    assert flags.iloc[-1]


def test_impute_short_gaps_fills_small_gap_only():
    series = pd.Series([1.0, np.nan, np.nan, 4.0, np.nan, np.nan, np.nan, np.nan, 9.0])
    result = impute_short_gaps(series, max_gap=2)
    assert result.iloc[1:3].notna().all()
    assert result.iloc[4:8].isna().all()
