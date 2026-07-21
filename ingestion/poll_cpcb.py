"""
Poll a directory of CPCB-style water quality CSV drops, parse and validate
readings, and write cleaned output as CSV or Parquet.

CPCB-style input columns (one row per reading):
    station_id, timestamp, ph, do_mg_l, bod_mg_l, cod_mg_l,
    turbidity_ntu, conductivity_us_cm, nitrate_mg_l, chloride_mg_l,
    temperature_c

Malformed or out-of-range values are set to NaN and logged rather than
raising, so a single bad reading never crashes a poll cycle.
"""

from __future__ import annotations

import argparse
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

logger = logging.getLogger("ingestion.poll_cpcb")

REQUIRED_COLUMNS = [
    "station_id",
    "timestamp",
    "ph",
    "do_mg_l",
    "bod_mg_l",
    "cod_mg_l",
    "turbidity_ntu",
    "conductivity_us_cm",
    "nitrate_mg_l",
    "chloride_mg_l",
    "temperature_c",
]

# Sanity bounds used to flag physically implausible readings as malformed.
# These are not sample data -- they are validation ranges only.
VALID_RANGES: dict[str, tuple[float, float]] = {
    "ph": (0.0, 14.0),
    "do_mg_l": (0.0, 20.0),
    "bod_mg_l": (0.0, 100.0),
    "cod_mg_l": (0.0, 500.0),
    "turbidity_ntu": (0.0, 1000.0),
    "conductivity_us_cm": (0.0, 10000.0),
    "nitrate_mg_l": (0.0, 100.0),
    "chloride_mg_l": (0.0, 1000.0),
    "temperature_c": (0.0, 45.0),
}


@dataclass
class ParseStats:
    rows_in: int = 0
    rows_out: int = 0
    missing_values: int = 0
    out_of_range_values: int = 0
    unparseable_rows: int = 0
