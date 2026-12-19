#!/usr/bin/env python3
"""Build the expanded match selection from StatsBomb Open Data.

The analysis now uses *complete* seasons rather than selected clubs:
  * La Liga 2015/16        (competition 11, season 27, 380 matches)
  * Premier League 2015/16 (competition 2,  season 27, 380 matches)
  * Serie A 2015/16        (competition 12, season 27, 380 matches)
  * FIFA World Cup 2018    (competition 43, season 3,   64 matches)
  * FIFA World Cup 2022    (competition 43, season 106, 64 matches)

In addition, all La Liga Clásicos from 2009/10 through 2017/18 are tagged with
the supplementary `clasico` scope (the two 2015/16 meetings are deduplicated
against the complete season). Scopes written to the match list are later
expanded to one-hot columns by `build_dataset.py`. `complete_season` marks the
three full league seasons; `world_cup` marks both international tournaments.
"""
from __future__ import annotations

import argparse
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

SEASONS = [
    {
        "competition_id": 11,
        "season_id": 27,
        "competition": "La Liga",
        "season": "2015/2016",
        "season_key": "laliga_2015_16",
        "expected": 380,
        "scopes": ["laliga_2015_16", "complete_season"],
        "season_type": "league",
    },
    {
        "competition_id": 2,
        "season_id": 27,
        "competition": "Premier League",
        "season": "2015/2016",
        "season_key": "premier_league_2015_16",
        "expected": 380,
        "scopes": ["premier_league_2015_16", "complete_season"],
        "season_type": "league",
    },
    {
        "competition_id": 12,
        "season_id": 27,
        "competition": "Serie A",
        "season": "2015/2016",
        "season_key": "serie_a_2015_16",
        "expected": 380,
        "scopes": ["serie_a_2015_16", "complete_season"],
        "season_type": "league",
    },
    {
        "competition_id": 43,
        "season_id": 3,
        "competition": "FIFA World Cup",
        "season": "2018",
        "season_key": "world_cup_2018",
        "expected": 64,
        "scopes": ["world_cup_2018", "world_cup"],
        "season_type": "tournament",
    },
    {
        "competition_id": 43,
        "season_id": 106,
        "competition": "FIFA World Cup",
        "season": "2022",
        "season_key": "world_cup_2022",
        "expected": 64,
        "scopes": ["world_cup_2022", "world_cup"],
        "season_type": "tournament",
    },
]

# La Liga season IDs with the historical Clásico matches included by StatsBomb.
# These seasons are not complete in Open Data, so they only contribute a
# supplementary `clasico` scope and are not part of `complete_season`.
CLASICO_SEASONS = [
    (21, "2009/2010"),
    (22, "2010/2011"),
    (23, "2011/2012"),
    (24, "2012/2013"),
    (25, "2013/2014"),
    (26, "2014/2015"),
    (27, "2015/2016"),
    (2, "2016/2017"),
    (1, "2017/2018"),
]
CLASICO_TEAMS = {"Barcelona", "Real Madrid"}


def fetch_json(url: str, timeout: int = 90, retries: int = 3) -> object:
    last_error = ""
    for attempt in range(retries):
        for mirror in MIRRORS:
            request = urllib.request.Request(
                f"{mirror}/gh/hudl/open-data@master/{url}",
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; football-open-data/2.0)",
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
                time.sleep(2)
        time.sleep(min(8, 2 * (attempt + 1)))
    raise RuntimeError(f"Could not fetch {url}: {last_error}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=Path("data/selected_matches.json")
    )
    args = parser.parse_args()

    selected = []
    print("Season selection check:")
    for item in SEASONS:
        matches = fetch_json(
            f"data/matches/{item['competition_id']}/{item['season_id']}.json"
        )
        count = len(matches)
        status = "OK" if count == item["expected"] else "UNEXPECTED"
        print(
            f"  {item['competition']} {item['season']}: {count} matches "
            f"(expected {item['expected']}) [{status}]"
        )
        if count != item["expected"]:
            raise SystemExit(
                f"Incomplete season for {item['competition']} {item['season']}: "
                f"got {count}, expected {item['expected']}. Refusing to label it "
                "complete."
            )
        for match in matches:
            selected.append(
                {
                    "match_id": str(match["match_id"]),
                    "date": match.get("match_date"),
                    "competition": item["competition"],
                    "season": item["season"],
                    "season_key": item["season_key"],
                    "season_type": item["season_type"],
                    "home": match["home_team"]["home_team_name"],
                    "away": match["away_team"]["away_team_name"],
                    "scopes": item["scopes"],
                }
            )

    print("Adding historical Clásico scope:")
    existing = {row["match_id"]: row for row in selected}
    clasico_count = 0
    for season_id, season_name in CLASICO_SEASONS:
        matches = fetch_json(f"data/matches/11/{season_id}.json")
        for match in matches:
            teams = {
                match["home_team"]["home_team_name"],
                match["away_team"]["away_team_name"],
            }
            if teams != CLASICO_TEAMS:
                continue
            match_id = str(match["match_id"])
            if match_id in existing:
                row = existing[match_id]
                if "clasico" not in row["scopes"]:
                    row["scopes"].append("clasico")
            else:
                row = {
                    "match_id": match_id,
                    "date": match.get("match_date"),
                    "competition": "La Liga",
                    "season": season_name,
                    "season_key": "laliga_" + season_name[:4] + "_" + season_name[-2:],
                    "season_type": "league",
                    "home": match["home_team"]["home_team_name"],
                    "away": match["away_team"]["away_team_name"],
                    "scopes": ["clasico"],
                }
                selected.append(row)
                existing[match_id] = row
            clasico_count += 1
        print(f"  La Liga {season_name}: {clasico_count} Clásicos so far")
    if clasico_count != 18:
        print(f"  WARNING: found {clasico_count} Clásicos, expected 18")

    selected.sort(key=lambda row: (row["date"], int(row["match_id"])))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(selected, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(selected)} matches to {args.output}")


if __name__ == "__main__":
    main()
