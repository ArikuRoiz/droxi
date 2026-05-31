"""
Post all sample_data payloads in order against a running backend.

Usage:
    python backend/scripts/seed.py [--host http://localhost:8000]

Run from the repo root after `make up`.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path


SAMPLE_DIR = Path(__file__).parent.parent.parent / "sample_data"

SCENARIOS = [
    "01_group_multiple_open_items.json",
    "02_update_existing_item.json",
    "03_close_one_item_request_stays_open.json",
    "04_close_last_item_request_closes.json",
    "05_open_item_for_reassignment.json",
    "06_reassign_item_to_radiology.json",
    "07_new_item_after_closed_request.json",
]


def post_ingestion(host: str, payload: dict) -> dict:
    body = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"{host}/ingestions",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the clinic inbox demo data.")
    parser.add_argument("--host", default="http://localhost:8000")
    args = parser.parse_args()

    for filename in SCENARIOS:
        path = SAMPLE_DIR / filename
        payload = json.loads(path.read_text())
        result = post_ingestion(args.host, payload)
        print(f"  {filename}: {result}")

    print("\nDone. Open http://localhost:4200 and switch departments to explore.")


if __name__ == "__main__":
    main()
