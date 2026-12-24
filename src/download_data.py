#!/usr/bin/env python3
"""Download the event and lineup JSON files for the selected matches.

Source: StatsBomb Open Data (`hudl/open-data`). The match list is kept in
`data/model/selected_matches.json`; events and lineups are fetched from public
jsDelivr mirrors because direct raw.githubusercontent.com access is unreliable
on some networks. Scripts that consume the JSON are in this directory.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import json
import time
import urllib.request
import urllib.error
from pathlib import Path

MIRRORS = [
    "https://gcore.jsdelivr.net",
    "https://fastly.jsdelivr.net",
    "https://cdn.jsdelivr.net",
]
LINEUP_MIRRORS = [
    "https://fastly.jsdelivr.net",
    "https://gcore.jsdelivr.net",
    "https://cdn.jsdelivr.net",
]


def is_valid_json(path: Path) -> bool:
    if not path.exists() or path.stat().st_size < 100:
        return False
    try:
        with path.open("r", encoding="utf-8") as handle:
            json.load(handle)
        return True
    except (OSError, ValueError):
        return False


def fetch_one(
    kind: str,
    match_id: str,
    out_dir: Path,
    mirrors: list[str],
    timeout: int,
    retries: int,
) -> tuple[str, str, str]:
    target = out_dir / kind / f"{match_id}.json"
    if is_valid_json(target):
        return kind, match_id, "skip"
    target.parent.mkdir(parents=True, exist_ok=True)
    last_error = ""
    for attempt in range(retries):
        for mirror in mirrors:
            url = f"{mirror}/gh/hudl/open-data@master/data/{kind}/{match_id}.json"
            request = urllib.request.Request(
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; football-open-data/1.0)",
                    "Accept-Encoding": "gzip",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    raw = response.read()
                    if response.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                json.loads(raw)
                target.write_bytes(raw)
                return kind, match_id, f"ok ({len(raw):,} bytes)"
            except Exception as error:  # noqa: BLE001 - retry mirror/network failures
                last_error = f"{mirror.split('//')[1]}: {error!r}"
                # A 403/404 from one CDN should move to the next mirror
                # immediately; sleeping here makes a throttled mirror very slow.
                if isinstance(error, urllib.error.HTTPError) and error.code in (403, 404):
                    continue
                time.sleep(2)
        time.sleep(min(8, 2 * (attempt + 1)))
    return kind, match_id, f"FAIL {last_error}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--selected", type=Path, default=Path("data/model/selected_matches.json")
    )
    parser.add_argument("--out", type=Path, default=Path("data/model/raw"))
    parser.add_argument("--workers", type=int, default=10)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument(
        "--kind",
        choices=["events", "lineups", "both"],
        default="both",
        help="Download only one file kind (useful for parallel/resume runs).",
    )
    args = parser.parse_args()

    selected = json.loads(args.selected.read_text(encoding="utf-8"))
    kinds = ("events", "lineups") if args.kind == "both" else (args.kind,)
    tasks = [
        (kind, str(match["match_id"]))
        for match in selected
        for kind in kinds
    ]
    print(f"Selected matches: {len(selected)}; files to check: {len(tasks)}")
    failures = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        futures = {
            executor.submit(
                fetch_one,
                kind,
                match_id,
                args.out,
                LINEUP_MIRRORS if kind == "lineups" else MIRRORS,
                args.timeout,
                args.retries,
            ): (kind, match_id)
            for kind, match_id in tasks
        }
        for index, future in enumerate(
            concurrent.futures.as_completed(futures), start=1
        ):
            try:
                kind, match_id, status = future.result()
            except Exception as error:  # noqa: BLE001
                kind, match_id = futures[future]
                status = f"FAIL {error!r}"
            if status.startswith("FAIL"):
                failures.append((kind, match_id, status))
            if index % 10 == 0 or status.startswith("FAIL"):
                print(index, kind, match_id, status, flush=True)
    print(
        f"Done. Failures: {len(failures)}. "
        f"Events: {len(list((args.out / 'events').glob('*.json')))}. "
        f"Lineups: {len(list((args.out / 'lineups').glob('*.json')))}."
    )
    if failures:
        print("Re-run the script to retry failed files; existing valid JSON is skipped.")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
