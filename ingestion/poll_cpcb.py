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


def parse_file(path: Path, stats: ParseStats) -> pd.DataFrame:
    """Parse a single raw CPCB-style CSV file into a cleaned DataFrame."""
    try:
        raw = pd.read_csv(path)
    except Exception as exc:
        logger.error("could not read %s: %s", path, exc)
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in raw.columns]
    for col in missing_cols:
        logger.warning("%s: missing column %r, filling with NaN", path, col)
        raw[col] = pd.NA

    df = raw[REQUIRED_COLUMNS].copy()
    stats.rows_in += len(df)

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    bad_timestamps = df["timestamp"].isna().sum()
    if bad_timestamps:
        logger.warning("%s: %d row(s) with unparseable timestamp", path, bad_timestamps)
        stats.unparseable_rows += int(bad_timestamps)

    malformed_counts: dict[str, int] = {}
    out_of_range_counts: dict[str, int] = {}

    for col, (lo, hi) in VALID_RANGES.items():
        numeric = pd.to_numeric(df[col], errors="coerce")
        coerce_failures = numeric.isna() & df[col].notna()
        if coerce_failures.any():
            malformed_counts[col] = int(coerce_failures.sum())

        out_of_range = numeric.notna() & ((numeric < lo) | (numeric > hi))
        if out_of_range.any():
            out_of_range_counts[col] = int(out_of_range.sum())
            stats.out_of_range_values += int(out_of_range.sum())
            numeric = numeric.mask(out_of_range)

        stats.missing_values += int(numeric.isna().sum())
        df[col] = numeric

    # One summary line per file instead of one per bad column, so a file
    # with many flagged columns doesn't flood the log.
    if malformed_counts:
        detail = ", ".join(f"{col}={n}" for col, n in malformed_counts.items())
        logger.warning("%s: malformed values set to NaN (%s)", path, detail)
    if out_of_range_counts:
        detail = ", ".join(f"{col}={n}" for col, n in out_of_range_counts.items())
        logger.warning("%s: out-of-range values set to NaN (%s)", path, detail)

    df = df.dropna(subset=["station_id", "timestamp"])
    return df


def poll_directory(incoming_dir: Path, stats: ParseStats) -> pd.DataFrame:
    """Read every *.csv file in incoming_dir and concatenate cleaned rows."""
    files = sorted(incoming_dir.glob("*.csv"))
    if not files:
        logger.info("no CSV files found in %s", incoming_dir)
        return pd.DataFrame(columns=REQUIRED_COLUMNS)

    frames = [parse_file(f, stats) for f in files]
    combined = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=REQUIRED_COLUMNS)
    stats.rows_out = len(combined)
    return combined


def write_output(df: pd.DataFrame, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if out_path.suffix == ".parquet":
        df.to_parquet(out_path, index=False)
    else:
        df.to_csv(out_path, index=False)
    logger.info("wrote %d row(s) to %s", len(df), out_path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--incoming-dir",
        type=Path,
        default=Path("ingestion/data/incoming"),
        help="Directory to poll for raw CPCB-style CSV files (default: %(default)s)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("ingestion/data/cleaned.parquet"),
        help="Output path; extension .parquet or .csv selects the format (default: %(default)s)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    stats = ParseStats()
    df = poll_directory(args.incoming_dir, stats)
    write_output(df, args.out)

    logger.info(
        "summary: rows_in=%d rows_out=%d missing_values=%d out_of_range_values=%d unparseable_rows=%d",
        stats.rows_in,
        stats.rows_out,
        stats.missing_values,
        stats.out_of_range_values,
        stats.unparseable_rows,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
