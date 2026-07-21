"""
Simple model-based imputation for short gaps in a single-sensor time series.
"""

from __future__ import annotations

import pandas as pd


def impute_short_gaps(
    series: pd.Series,
    max_gap: int = 3,
    method: str = "linear",
) -> pd.Series:
    """Fill runs of up to `max_gap` consecutive missing values.

    Gaps longer than `max_gap` are left as NaN rather than guessed at --
    the caller should surface those as data-quality issues instead of
    silently interpolating over them.
    """
    is_na = series.isna()
    gap_id = (~is_na).cumsum()
    gap_lengths = is_na.groupby(gap_id).transform("sum")

    fillable = is_na & (gap_lengths <= max_gap)

    interpolated = series.interpolate(method=method, limit=max_gap, limit_area="inside")
    result = series.copy()
    result[fillable] = interpolated[fillable]
    return result
