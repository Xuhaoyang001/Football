#!/usr/bin/env python3
"""Audit StatsBomb Open Data coverage and build the complete-matches selection.

Only complete men's senior seasons/tournaments are included.  A season is
considered complete only when its match list contains every scheduled match
of the competition's full format.  Incomplete seasons are recorded in
`data/coverage_audit.csv` but are never added to the analysis dataset.

Coverage classes:
  * league               - complete domestic league seasons (La Liga, Premier
                           League, Serie A, Indian Super League)
  * champions_league     - audited, but Open Data contains only finals
  * world_cup            - complete FIFA World Cups
  * national_team_other  - complete UEFA Euro, Copa America, AFCON tournaments

The selected match list writes one row per match with a season scope and a
category scope.  `build_dataset.py` expands those scopes into one-hot columns.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import csv
import gzip
import json
import time
import urllib.request
from pathlib import Path

MIRRORS = [
    "https://gcore.jsdelivr.net",
    "https://fastly.jsdelivr.net",
    "https://cdn.jsdelivr.net",
]
CATALOG_PATH = "data/competitions.json"

# Complete men's senior competitions in StatsBomb Open Data.  Expected counts
# are the official full-season match counts; the script refuses to label a
# season complete if the match list does not match.
COMPLETE_SEASONS = [
    {
        "competition_id": 11,
        "season_id": 27,
        "competition": "La Liga",
        "season": "2015/2016",
        "season_key": "laliga_2015_16",
        "expected": 380,
        "category": "league",
    },
    {
        "competition_id": 2,
        "season_id": 27,
        "competition": "Premier League",
        "season": "2015/2016",
        "season_key": "premier_league_2015_16",
        "expected": 380,
        "category": "league",
    },
    {
        "competition_id": 12,
        "season_id": 27,
        "competition": "Serie A",
        "season": "2015/2016",
        "season_key": "serie_a_2015_16",
        "expected": 380,
        "category": "league",
    },
    {
        "competition_id": 1238,
        "season_id": 108,
        "competition": "Indian Super League",
        "season": "2021/2022",
        "season_key": "indian_super_league_2021_22",
        "expected": 115,
        "category": "league",
    },
    {
        "competition_id": 43,
        "season_id": 3,
        "competition": "FIFA World Cup",
        "season": "2018",
        "season_key": "world_cup_2018",
        "expected": 64,
        "category": "world_cup",
    },
    {
        "competition_id": 43,
        "season_id": 106,
        "competition": "FIFA World Cup",
        "season": "2022",
        "season_key": "world_cup_2022",
        "expected": 64,
        "category": "world_cup",
    },
    {
        "competition_id": 55,
        "season_id": 43,
        "competition": "UEFA Euro",
        "season": "2020",
        "season_key": "euro_2020",
        "expected": 51,
        "category": "national_team_other",
    },
    {
        "competition_id": 55,
        "season_id": 282,
        "competition": "UEFA Euro",
        "season": "2024",
        "season_key": "euro_2024",
        "expected": 51,
        "category": "national_team_other",
    },
    {
        "competition_id": 223,
        "season_id": 282,
        "competition": "Copa America",
        "season": "2024",
        "season_key": "copa_america_2024",
        "expected": 32,
        "category": "national_team_other",
    },
    {
        "competition_id": 1267,
        "season_id": 107,
        "competition": "African Cup of Nations",
        "season": "2023",
        "season_key": "afcon_2023",
        "expected": 52,
        "category": "national_team_other",
    },
]

CATEGORY_LABELS = {
    "league": "联赛（完整赛季）",
    "champions_league": "欧冠（开放数据无完整赛季）",
    "world_cup": "世界杯（完整赛事）",
    "national_team_other": "国家队其他比赛（完整赛事）",
}


def fetch_json(url: str, timeout: int = 90, retries: int = 3) -> object:
    last_error = ""
    for attempt in range(retries):
        for mirror in MIRRORS:
            request = urllib.request.Request(
                f"{mirror}/gh/hudl/open-data@master/{url}",
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; football-open-data/3.0)",
                    "Accept-Encoding": "gzip",
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=timeout) as response:
                    raw = response.read()
                    if response.headers.get("Content-Encoding") == "gzip":
                        raw = gzip.decompress(raw)
                return json.loads(raw)
            except Exception as error:  # noqa: BLE001 - retry mirror/network failures
                last_error = f"{mirror.split('//')[1]}: {error!r}"
                time.sleep(1)
        time.sleep(min(8, 2 * (attempt + 1)))
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def load_catalog(path: Path) -> list[dict]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    catalog = fetch_json(CATALOG_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding="utf-8")
    return catalog


def load_match_list(
    competition_id: int,
    season_id: int,
    cache_dir: Path,
) -> list[dict]:
    cache_dir.mkdir(parents=True, exist_ok=True)
    target = cache_dir / f"{competition_id}_{season_id}.json"
    if target.exists():
        try:
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
        except (OSError, ValueError):
            pass
    data = fetch_json(f"data/matches/{competition_id}/{season_id}.json")
    target.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def coverage_category(entry: dict) -> str:
    name = entry["competition_name"]
    competition_id = int(entry["competition_id"])
    if entry.get("competition_youth"):
        return "youth"
    if entry.get("competition_gender") != "male":
        return "women"
    if competition_id == 16 or name == "Champions League":
        return "champions_league"
    if competition_id == 43 or name == "FIFA World Cup":
        return "world_cup"
    if entry.get("competition_international") and name in {
        "UEFA Euro",
        "Copa America",
        "African Cup of Nations",
    }:
        return "national_team_other"
    if name.lower() in {
        "la liga",
        "premier league",
        "serie a",
        "1. bundesliga",
        "ligue 1",
        "major league soccer",
        "indian super league",
        "liga profesional",
        "north american league",
    }:
        return "league"
    if name in {"Copa del Rey", "UEFA Europa League"}:
        return "other_club_cup"
    return "other"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--catalog", type=Path, default=Path("data/competitions.json")
    )
    parser.add_argument(
        "--cache-dir",
        type=Path,
        default=Path("data/audit/matches"),
        help="Cache of downloaded match-list JSON files (not needed after audit).",
    )
    parser.add_argument(
        "--output", type=Path, default=Path("data/selected_matches.json")
    )
    parser.add_argument(
        "--audit-output", type=Path, default=Path("data/coverage_audit.csv")
    )
    args = parser.parse_args()

    catalog = load_catalog(args.catalog)
    print(f"Catalog entries: {len(catalog)}")
    print("Fetching match lists for coverage audit...")

    counts: dict[tuple[int, int], int] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        futures = {
            executor.submit(
                load_match_list,
                int(entry["competition_id"]),
                int(entry["season_id"]),
                args.cache_dir,
            ): (int(entry["competition_id"]), int(entry["season_id"]))
            for entry in catalog
        }
        for future in concurrent.futures.as_completed(futures):
            key = futures[future]
            try:
                counts[key] = len(future.result())
            except Exception as error:  # noqa: BLE001
                counts[key] = -1
                print(f"  WARNING: {key}: {error!r}")

    selected_keys = {
        (int(item["competition_id"]), int(item["season_id"])): item
        for item in COMPLETE_SEASONS
    }

    audit_rows = []
    for entry in catalog:
        cid = int(entry["competition_id"])
        sid = int(entry["season_id"])
        key = (cid, sid)
        matches = counts.get(key, -1)
        category = coverage_category(entry)
        selected = key in selected_keys
        expected = selected_keys[key]["expected"] if selected else None
        if selected:
            complete = matches == expected
            included = complete
            reason = "完整赛季/赛事，纳入统计" if complete else (
                f"场次 {matches} 与预期 {expected} 不符，未纳入"
            )
        else:
            complete = False
            included = False
            if category in {"women", "youth"}:
                reason = "本分析口径限定为男足成年赛事，排除"
            elif category == "champions_league":
                reason = f"Open Data 仅 {matches} 场（每季决赛），无完整赛季，排除"
            elif category == "other_club_cup":
                reason = f"Open Data 仅 {matches} 场，非完整杯赛，排除"
            else:
                reason = f"Open Data 仅 {matches} 场，未达到完整赛季，排除"
        audit_rows.append(
            {
                "competition_id": cid,
                "season_id": sid,
                "competition": entry["competition_name"],
                "season": entry["season_name"],
                "country": entry.get("country_name"),
                "gender": entry.get("competition_gender"),
                "youth": bool(entry.get("competition_youth")),
                "international": bool(entry.get("competition_international")),
                "category": category,
                "matches": matches,
                "expected": expected if expected is not None else "",
                "complete": bool(complete),
                "included": bool(included),
                "reason": reason,
            }
        )

    args.audit_output.parent.mkdir(parents=True, exist_ok=True)
    with args.audit_output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(audit_rows[0].keys()))
        writer.writeheader()
        writer.writerows(sorted(
            audit_rows,
            key=lambda row: (
                row["competition"],
                row["season"],
                row["competition_id"],
                row["season_id"],
            ),
        ))

    print("\nSelected complete seasons:")
    selected = []
    for item in COMPLETE_SEASONS:
        key = (int(item["competition_id"]), int(item["season_id"]))
        matches = load_match_list(
            key[0], key[1], args.cache_dir
        )
        if len(matches) != item["expected"]:
            raise SystemExit(
                f"Incomplete season for {item['competition']} {item['season']}: "
                f"got {len(matches)}, expected {item['expected']}. Refusing to "
                "include a partial season."
            )
        print(
            f"  {item['competition']} {item['season']}: {len(matches)} matches "
            f"[{item['category']}]"
        )
        for match in matches:
            selected.append(
                {
                    "match_id": str(match["match_id"]),
                    "date": match.get("match_date"),
                    "competition": item["competition"],
                    "season": item["season"],
                    "season_key": item["season_key"],
                    "season_type": (
                        "league" if item["category"] == "league" else "tournament"
                    ),
                    "category": item["category"],
                    "home": match["home_team"]["home_team_name"],
                    "away": match["away_team"]["away_team_name"],
                    "scopes": [item["season_key"], item["category"]],
                }
            )

    # Guard against duplicate match ids across competitions/seasons.
    by_id = {}
    for row in selected:
        if row["match_id"] in by_id:
            raise SystemExit(f"Duplicate match id in selection: {row['match_id']}")
        by_id[row["match_id"]] = row

    selected.sort(key=lambda row: (row["date"], int(row["match_id"])))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(selected, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    category_counts = {}
    for row in selected:
        category_counts[row["category"]] = category_counts.get(row["category"], 0) + 1
    print(f"\nWrote {len(selected)} matches to {args.output}")
    print(f"Category counts: {category_counts}")
    print(f"Wrote coverage audit to {args.audit_output}")
    print("Champions League complete seasons: 0 (Open Data only contains finals)")


if __name__ == "__main__":
    main()
