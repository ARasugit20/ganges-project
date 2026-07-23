import json
import sys
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from stations_api import STATION_COLUMNS, StationsHandler, stations_payload


def test_stations_payload_outputs_dashboard_schema(tmp_path):
    parquet_path = tmp_path / "cleaned.parquet"
    pd.DataFrame(
        [
            {
                "station_id": "S1",
                "timestamp": "2026-07-23T10:00:00Z",
                "ph": 7.1,
                "do_mg_l": 6.2,
                "bod_mg_l": 2.5,
                "cod_mg_l": 10.0,
                "turbidity_ntu": 5.0,
                "conductivity_us_cm": 400.0,
                "nitrate_mg_l": 1.0,
                "chloride_mg_l": 25.0,
                "temperature_c": 23.0,
            },
            {
                "station_id": "S1",
                "timestamp": "2026-07-23T11:00:00Z",
                "ph": None,
                "do_mg_l": 6.4,
                "bod_mg_l": 2.7,
                "cod_mg_l": 11.0,
                "turbidity_ntu": 5.5,
                "conductivity_us_cm": 405.0,
                "nitrate_mg_l": 1.2,
                "chloride_mg_l": 26.0,
                "temperature_c": 23.5,
            },
        ]
    ).to_parquet(parquet_path, index=False)

    payload = stations_payload(parquet_path)

    assert list(payload["stations"][0].keys()) == STATION_COLUMNS
    assert payload["stations"][0]["station_id"] == "S1"
    assert payload["stations"][0]["station_name"] == "S1"
    assert payload["stations"][0]["timestamp"] == "2026-07-23T11:00:00+00:00"
    assert payload["stations"][0]["ph"] is None


def test_stations_payload_handles_empty_parquet(tmp_path):
    parquet_path = tmp_path / "cleaned.parquet"
    pd.DataFrame(columns=["station_id", "timestamp"]).to_parquet(parquet_path, index=False)

    payload = stations_payload(parquet_path)

    assert payload["stations"] == []


def test_stations_endpoint_status_codes(tmp_path):
    parquet_path = tmp_path / "cleaned.parquet"
    pd.DataFrame(
        [
            {
                "station_id": "S2",
                "timestamp": "2026-07-23T12:00:00Z",
                "ph": 7.0,
                "do_mg_l": 6.0,
                "bod_mg_l": 2.0,
                "cod_mg_l": 9.0,
                "turbidity_ntu": 4.0,
                "conductivity_us_cm": 380.0,
                "nitrate_mg_l": 1.0,
                "chloride_mg_l": 22.0,
                "temperature_c": 22.0,
            }
        ]
    ).to_parquet(parquet_path, index=False)

    handler = type("TestStationsHandler", (StationsHandler,), {"parquet_path": parquet_path})
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_address[1]}"

    try:
        with urlopen(f"{base_url}/api/stations", timeout=5) as response:
            assert response.status == 200
            payload = json.loads(response.read())
        assert payload["stations"][0]["station_id"] == "S2"

        try:
            urlopen(f"{base_url}/does-not-exist", timeout=5)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("unexpected success for missing route")

        parquet_path.unlink()
        try:
            urlopen(f"{base_url}/api/stations", timeout=5)
        except HTTPError as exc:
            assert exc.code == 404
        else:
            raise AssertionError("unexpected success for missing Parquet file")
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()
