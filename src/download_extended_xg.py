#!/usr/bin/env python3
"""Download the StatsBomb event files used by the extended xG project.

The extended project uses only complete senior men's international editions
available in StatsBomb Open Data: the 2018 and 2022 FIFA World Cups, UEFA Euro
2020/2024, Copa America 2024 and the 2023 African Cup of Nations. Older World
Cup editions in the catalogue are partial (only a handful of their matches are
present) and are therefore skipped rather than treated as complete editions.

The same StatsBomb event store as ``src/download_data.py`` is reused:
``data/model/raw/events/<match_id>.json``. Match lists and the selected-match
manifest are kept so the international sample can be audited without network
access after the first run.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CDN = "https://cdn.jsdelivr.net/gh/hudl/open-data@master/data"
RAW = "https://raw.githubusercontent.com/hudl/open-data/master/data"

# Official number of finals matches. Older World Cup editions are only partial
# in StatsBomb Open Data; keeping the source count lets the downloader reject
# those incomplete editions explicitly.
FULL_WORLD_CUP_MATCHES = {
    "1958": 35,
    "1962": 32,
    "1970": 32,
    "1974": 38,
    "1986": 52,
    "1990": 52,
    "2018": 64,
    "2022": 64,
}
FULL_OTHER_TOTAL = {
    ("UEFA Euro", "2020"): 51,
    ("UEFA Euro", "2024"): 51,
    ("Copa America", "2024"): 32,
    ("African Cup of Nations", "2023"): 52,
}


def get_json(url: str, timeout: int = 60):
    last = None
    for base in (CDN, RAW):
        for attempt in range(3):
            try:
                req = urllib.request.Request(
                    base + url,
                    headers={"User-Agent": "Mozilla/5.0 football-open-data/1.0"},
                )
                with urllib.request.urlopen(req, timeout=timeout) as response:
                    return json.loads(response.read())
            except Exception as error:  # noqa: BLE001 - retry the other mirror
                last = error
                time.sleep(1 + attempt)
    raise RuntimeError(f"could not fetch {url}: {last!r}")


def valid_json(path: Path) -> bool:
    try:
        return path.exists() and path.stat().st_size > 100 and json.loads(path.read_text(encoding="utf-8")) is not None
    except (OSError, ValueError):
        return False


def download_event(match_id: str, events_dir: Path) -> bool:
    target = events_dir / f"{match_id}.json"
    if valid_json(target):
        return False
    payload = get_json(f"/events/{match_id}.json")
    target.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=ROOT / "data/model/competitions_available.json")
    parser.add_argument("--out", type=Path, default=ROOT / "data/model")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    chosen = []
    for comp in catalog:
        if comp.get("competition_gender") != "male" or comp.get("competition_youth"):
            continue
        name = comp["competition_name"]
        season = str(comp["season_name"])
        if name == "FIFA World Cup":
            category = "world_cup"
        elif comp.get("competition_international") and name in {"UEFA Euro", "Copa America", "African Cup of Nations"}:
            category = "national_team_other"
        else:
            continue
        chosen.append((comp, category))

    selected = []
    skipped = []
    match_lists = {}
    for comp, category in chosen:
        cid, sid = comp["competition_id"], comp["season_id"]
        matches = get_json(f"/matches/{cid}/{sid}.json")
        season = str(comp["season_name"])
        token = season.replace("/", "_")
        if name := comp["competition_name"]:
            if name == "FIFA World Cup":
                season_key = f"world_cup_{token}"
                expected = FULL_WORLD_CUP_MATCHES.get(season)
            elif name == "UEFA Euro":
                season_key = f"euro_{token}"
                expected = FULL_OTHER_TOTAL.get((name, season))
            elif name == "Copa America":
                season_key = f"copa_america_{token}"
                expected = FULL_OTHER_TOTAL.get((name, season))
            else:
                season_key = f"afcon_{token}"
                expected = FULL_OTHER_TOTAL.get((name, season))
        if expected is None or len(matches) < expected:
            skipped.append(
                f"{name} {season}: {len(matches)} source matches / {expected} expected"
            )
            continue
        match_lists[f"{cid}_{sid}"] = matches
        for match in matches:
            selected.append(
                {
                    "match_id": str(match["match_id"]),
                    "match_date": match["match_date"],
                    "competition": name,
                    "competition_id": cid,
                    "season": season,
                    "season_id": sid,
                    "season_key": season_key,
                    "category": category,
                    "home": match["home_team"]["home_team_name"],
                    "away": match["away_team"]["away_team_name"],
                    "home_score": match.get("home_score"),
                    "away_score": match.get("away_score"),
                    "edition_available_matches": len(matches),
                    "edition_expected_matches": expected,
                    "edition_complete": bool(expected is not None and len(matches) >= expected),
                }
            )
    selected.sort(key=lambda row: (row["category"], row["match_date"], int(row["match_id"])))
    (args.out / "extended_selected_matches.json").write_text(
        json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    list_dir = args.out / "raw/extended_match_lists"
    list_dir.mkdir(parents=True, exist_ok=True)
    for key, matches in match_lists.items():
        (list_dir / f"{key}.json").write_text(json.dumps(matches, ensure_ascii=False), encoding="utf-8")
    print(f"Selected {len(selected)} international matches across {len(match_lists)} competitions")
    if skipped:
        print("Skipped incomplete editions:")
        for item in skipped:
            print("  " + item)

    events_dir = args.out / "raw/events"
    events_dir.mkdir(parents=True, exist_ok=True)
    fetched = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(download_event, row["match_id"], events_dir): row["match_id"] for row in selected}
        for n, fut in enumerate(concurrent.futures.as_completed(futures), start=1):
            if fut.result():
                fetched += 1
            if n % 25 == 0 or n == len(futures):
                print(f"events checked {n}/{len(futures)}; newly downloaded {fetched}", flush=True)
    missing = [row["match_id"] for row in selected if not valid_json(events_dir / f"{row['match_id']}.json")]
    if missing:
        raise SystemExit(f"Missing event files: {missing}")
    print(f"All event files ready in {events_dir}; newly downloaded {fetched}")


if __name__ == "__main__":
    main()
