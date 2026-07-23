"""
Fetch CPCB-style CSV drops into data/incoming/ and run poll_cpcb.py.

Real CPCB credentials are not bundled with this scaffold. Provide a source URL
with --source-url or CPCB_CSV_URL, and optionally provide CPCB_AUTH_TOKEN for
an Authorization header if the configured endpoint requires it.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

from poll_cpcb import main as poll_main

logger = logging.getLogger("ingestion.fetch_cpcb")


def fetch_csv(source_url: str, incoming_dir: Path, auth_token: str | None = None) -> Path:
    incoming_dir.mkdir(parents=True, exist_ok=True)
    headers = {}
    if auth_token:
        headers["Authorization"] = f"Bearer {auth_token}"
    else:
        logger.warning("CPCB_AUTH_TOKEN is not set; fetching without credentials")

    request = Request(source_url, headers=headers)
    try:
        with urlopen(request, timeout=30) as response:
            content = response.read()
    except URLError as exc:
        raise RuntimeError(f"could not fetch CPCB CSV from {source_url}: {exc}") from exc

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_path = incoming_dir / f"cpcb_{timestamp}.csv"
    out_path.write_bytes(content)
    logger.info("fetched %d byte(s) into %s", len(content), out_path)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-url",
        default=os.environ.get("CPCB_CSV_URL"),
        help="Placeholder CPCB CSV URL; can also be set with CPCB_CSV_URL",
    )
    parser.add_argument(
        "--incoming-dir",
        type=Path,
        default=Path("data/incoming"),
        help="Directory for downloaded raw CSV drops (default: %(default)s)",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/cleaned.parquet"),
        help="Cleaned output path passed to poll_cpcb.py (default: %(default)s)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable debug logging")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    if not args.source_url:
        logger.error(
            "missing CPCB source configuration; set --source-url or CPCB_CSV_URL. "
            "No real credentials are bundled with this scaffold."
        )
        return 2

    try:
        fetch_csv(args.source_url, args.incoming_dir, os.environ.get("CPCB_AUTH_TOKEN"))
    except RuntimeError as exc:
        logger.error("%s", exc)
        return 1

    poll_args = ["--incoming-dir", str(args.incoming_dir), "--out", str(args.out)]
    if args.verbose:
        poll_args.append("--verbose")
    return poll_main(poll_args)


if __name__ == "__main__":
    sys.exit(main())
