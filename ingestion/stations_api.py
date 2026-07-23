"""
Serve cleaned ingestion output to the dashboard.

The endpoint intentionally stays small: it reads the Parquet artifact written
by poll_cpcb.py and exposes the latest reading per station as JSON.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import pandas as pd

from poll_cpcb import REQUIRED_COLUMNS

logger = logging.getLogger("ingestion.stations_api")

STATION_COLUMNS = [
    "station_id",
    "station_name",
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


class DataUnavailable(Exception):
    """Raised when the cleaned Parquet artifact is not available."""


def _json_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, datetime):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def stations_payload(parquet_path: Path) -> dict[str, Any]:
    if not parquet_path.exists():
        raise DataUnavailable(f"cleaned Parquet file not found: {parquet_path}")
    if parquet_path.stat().st_size == 0:
        raise DataUnavailable(f"cleaned Parquet file is empty: {parquet_path}")

    df = pd.read_parquet(parquet_path)
    if df.empty:
        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stations": [],
        }

    for col in REQUIRED_COLUMNS:
        if col not in df.columns:
            logger.warning("%s: missing column %r, filling with null", parquet_path, col)
            df[col] = pd.NA

    if "station_name" not in df.columns:
        df["station_name"] = df["station_id"]
    else:
        df["station_name"] = df["station_name"].fillna(df["station_id"])

    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df = df.dropna(subset=["station_id"])
    df = df.sort_values(["station_id", "timestamp"], na_position="first")
    latest = df.groupby("station_id", as_index=False, sort=True).tail(1)

    stations = [
        {col: _json_value(row[col]) for col in STATION_COLUMNS}
        for _, row in latest[STATION_COLUMNS].iterrows()
    ]
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "stations": stations,
    }


class StationsHandler(BaseHTTPRequestHandler):
    parquet_path = Path("ingestion/data/cleaned.parquet")

    def do_GET(self) -> None:
        if urlparse(self.path).path != "/api/stations":
            self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return

        try:
            payload = stations_payload(self.parquet_path)
        except DataUnavailable as exc:
            logger.warning("%s", exc)
            self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
        except Exception as exc:
            logger.exception("could not read station data")
            self._send_json(
                HTTPStatus.INTERNAL_SERVER_ERROR,
                {"error": f"could not read station data: {exc}"},
            )
        else:
            self._send_json(HTTPStatus.OK, payload)

    def log_message(self, format: str, *args: Any) -> None:
        logger.info("%s - %s", self.address_string(), format % args)

    def _send_json(self, status: HTTPStatus, payload: dict[str, Any]) -> None:
        body = json.dumps(payload, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_server(bind: str, parquet_path: Path) -> None:
    host, port_text = bind.rsplit(":", 1)
    handler = type(
        "ConfiguredStationsHandler",
        (StationsHandler,),
        {"parquet_path": parquet_path},
    )
    server = ThreadingHTTPServer((host, int(port_text)), handler)
    logger.info("serving %s at http://%s/api/stations", parquet_path, bind)
    server.serve_forever()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--parquet",
        type=Path,
        default=Path("ingestion/data/cleaned.parquet"),
        help="Cleaned Parquet file written by poll_cpcb.py (default: %(default)s)",
    )
    parser.add_argument(
        "--bind",
        default="127.0.0.1:8090",
        help="Address to bind as host:port (default: %(default)s)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    run_server(args.bind, args.parquet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
