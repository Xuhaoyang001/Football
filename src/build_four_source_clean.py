#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Normalize the four saved player-data sources into clean CSV tables.

Inputs
------
* SofaScore: local raw season snapshots in ``SOFASCORE_RAW_DIR/seasons`` and
  the matching ``*_seasons.json`` metadata files.
* Understat, FBref and WhoScored: the 2014+ extracts in ``data/sources/``.

The script performs no network requests. The source-site access attempts and
snapshot dates are recorded in the generated manifest and in the README.
Only competition-seasons that had finished by the snapshot date are kept;
this uses the same cutoff rule as the career build and validators.
"""
from __future__ import annotations

import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from season_scope import is_complete_season


ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "sources"
OUT_DIR = ROOT / "data" / "clean"
SOFASCORE_RAW_DIR = Path(
    os.environ.get("SOFASCORE_RAW_DIR", "D:/足球/sofascore_data")
)

SNAPSHOT_DATE = "2026-12-22"
LIVE_CHECK_DATE = "2026-12-24"

PLAYERS = {
    "messi": {
        "player": "Lionel Messi",
        "player_zh": "梅西",
        "sofascore_id": 12994,
    },
    "ronaldo": {
        "player": "Cristiano Ronaldo",
        "player_zh": "C罗",
        "sofascore_id": 750,
    },
}

# Mirrors the project's career-data scope. Anything not listed here is kept in
# the SofaScore table with category="other", so the different tournament
# categories remain auditable after the complete-season filter is applied.
CATEGORY = {
    "LaLiga": "league",
    "Ligue 1": "league",
    "Serie A": "league",
    "Premier League": "league",
    "MLS": "league",
    "Saudi Pro League": "league",
    "UEFA Champions League": "champions_league",
    "FIFA World Cup": "world_cup",
    "Copa América": "national_other",
    "EURO": "national_other",
    "EURO, Qualification": "national_other",
    "World Cup Qual. CONMEBOL": "national_other",
    "World Cup Qual. UEFA": "national_other",
    "International Friendly Games": "national_other",
    "UEFA Nations League": "national_other",
    "Confederations Cup": "national_other",
    "Finalissima": "national_other",
}
CATEGORY_ZH = {
    "league": "联赛",
    "champions_league": "欧冠",
    "world_cup": "世界杯",
    "national_other": "国家队其他比赛",
    "other": "其他赛事",
}
CAREER_SCOPE = {"league", "champions_league", "world_cup", "national_other"}


def clean_number(value):
    """Return a finite number or None (missing is never converted to zero)."""
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def season_label_from_start(year: int) -> str:
    return f"{year}/{str(year + 1)[-2:]}"


def normalize_season(year, name):
    """Return (display label, starting year) for a SofaScore season."""
    year_text = str(year or "").strip()
    name_text = str(name or "").strip()

    # Cross-year seasons use the format "24/25" or "14/15".
    short = re.match(r"^(\d{2})/(\d{2})$", year_text)
    if short:
        start = 2000 + int(short.group(1))
        return season_label_from_start(start), start
    long = re.match(r"^((?:19|20)\d{2})/(\d{2,4})$", year_text)
    if long:
        start = int(long.group(1))
        return season_label_from_start(start), start

    # Calendar-year tournaments carry the year explicitly in the name.
    # Prefer the name year because SofaScore sometimes labels e.g. Euro 2020
    # with season.year == 2021.
    years = re.findall(r"(?:19|20)\d{2}", name_text)
    if years:
        start = int(years[-1])
        return str(start), start
    years = re.findall(r"(?:19|20)\d{2}", year_text)
    if years:
        start = int(years[0])
        return str(start), start
    raise ValueError(f"Cannot normalize SofaScore season: year={year!r}, name={name!r}")


def load_sofascore_metadata(player_key: str):
    path = SOFASCORE_RAW_DIR / f"{player_key}_seasons.json"
    with path.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    result = {}
    for entry in payload.get("uniqueTournamentSeasons", []):
        tournament = entry["uniqueTournament"]
        for season in entry.get("seasons", []):
            result[int(season["id"])] = {
                "tournament": tournament["name"],
                "tournament_id": int(tournament["id"]),
                "year": season.get("year"),
                "name": season.get("name"),
            }
    return result


def build_sofascore():
    rows = []
    file_count = 0
    for player_key, identity in PLAYERS.items():
        metadata = load_sofascore_metadata(player_key)
        paths = sorted((SOFASCORE_RAW_DIR / "seasons").glob(f"{player_key}_*.json"))
        for path in paths:
            file_count += 1
            parts = path.stem.split("_")
            if len(parts) != 3:
                raise ValueError(f"Unexpected SofaScore season filename: {path.name}")
            team_id, season_id = int(parts[1]), int(parts[2])
            with path.open(encoding="utf-8") as fh:
                payload = json.load(fh)
            stats = payload.get("statistics") or {}
            team = payload.get("team") or {}
            meta = metadata.get(season_id)
            if meta is None:
                raise KeyError(f"No tournament metadata for {path.name}")
            season, season_start = normalize_season(meta["year"], meta["name"])
            if season_start < 2014:
                continue
            category = CATEGORY.get(meta["tournament"], "other")
            rows.append(
                {
                    "source": "SofaScore",
                    "player_key": player_key,
                    "player": identity["player"],
                    "player_zh": identity["player_zh"],
                    "sofascore_player_id": identity["sofascore_id"],
                    "category": category,
                    "category_zh": CATEGORY_ZH[category],
                    "in_career_scope": category in CAREER_SCOPE,
                    "tournament": meta["tournament"],
                    "tournament_id": meta["tournament_id"],
                    "season": season,
                    "season_start": season_start,
                    "season_id": season_id,
                    "team": team.get("name"),
                    "team_id": team.get("id", team_id),
                    "appearances": clean_number(stats.get("appearances")),
                    "starts": clean_number(stats.get("matchesStarted")),
                    "minutes": clean_number(stats.get("minutesPlayed")),
                    "goals": clean_number(stats.get("goals")),
                    "assists": clean_number(stats.get("assists")),
                    "penalty_goals": clean_number(stats.get("penaltyGoals")),
                    "shots": clean_number(stats.get("totalShots")),
                    "shots_on_target": clean_number(stats.get("shotsOnTarget")),
                    "key_passes": clean_number(stats.get("keyPasses")),
                    "big_chances_created": clean_number(stats.get("bigChancesCreated")),
                    "expected_goals": clean_number(stats.get("expectedGoals")),
                    "expected_assists": clean_number(stats.get("expectedAssists")),
                    "expected_goals_on_target": clean_number(
                        stats.get("expectedGoalsOnTarget")
                    ),
                    "total_passes": clean_number(stats.get("totalPasses")),
                    "accurate_passes": clean_number(stats.get("accuratePasses")),
                    "pass_accuracy_pct": clean_number(
                        stats.get("accuratePassesPercentage")
                    ),
                    "successful_dribbles": clean_number(
                        stats.get("successfulDribbles")
                    ),
                    "attempted_dribbles": clean_number(stats.get("totalContest")),
                    "dribble_success_pct": clean_number(
                        stats.get("successfulDribblesPercentage")
                    ),
                    "touches": clean_number(stats.get("touches")),
                    "average_rating": clean_number(stats.get("rating")),
                    "total_rating": clean_number(stats.get("totalRating")),
                    "rating_matches": clean_number(stats.get("countRating")),
                    "yellow_cards": clean_number(stats.get("yellowCards")),
                    "red_cards": clean_number(stats.get("redCards")),
                }
            )

    frame = pd.DataFrame(rows)
    # SofaScore occasionally exposes two cached season ids for the same
    # tournament-season (e.g. Ronaldo / Saudi Super Cup 2024/25). Keep the
    # most complete snapshot; do not add overlapping snapshots together.
    frame = frame.sort_values(
        [
            "player_key",
            "tournament_id",
            "season",
            "team_id",
            "appearances",
            "minutes",
            "season_id",
        ],
        ascending=[True, True, True, True, False, False, False],
        na_position="last",
    )
    before = len(frame)
    frame = frame.drop_duplicates(
        subset=["player_key", "tournament_id", "season", "team_id"], keep="first"
    )
    dropped_cached_duplicates = before - len(frame)
    complete_mask = frame.apply(
        lambda row: is_complete_season(
            row["category"], row["tournament"], row["season"]
        ),
        axis=1,
    )
    removed_incomplete = int((~complete_mask).sum())
    frame = frame.loc[complete_mask].copy()
    frame = frame.sort_values(
        ["player_key", "season_start", "season", "category", "tournament"],
        kind="stable",
    ).reset_index(drop=True)
    return frame, {
        "raw_files": file_count,
        "rows_after_normalization": before,
        "cached_duplicates_removed": dropped_cached_duplicates,
        "incomplete_seasons_removed": removed_incomplete,
        "rows": len(frame),
        "career_scope_rows": int(frame["in_career_scope"].sum().item()),
    }


def build_understat():
    raw = pd.read_csv(SOURCE_DIR / "understat_messi_ronaldo_2014_2022.csv")
    rows = []
    for row in raw.to_dict("records"):
        start = int(row["year"])
        rows.append(
            {
                "source": "Understat",
                "player_key": row["player_key"],
                "player": row["player_name"],
                "understat_player_id": int(row["id"]),
                "league": row["league"],
                "season_start": start,
                "season": season_label_from_start(start),
                "team": row["team_title"],
                "matches": clean_number(row["games"]),
                "minutes": clean_number(row["time"]),
                "goals": clean_number(row["goals"]),
                "assists": clean_number(row["assists"]),
                "shots": clean_number(row["shots"]),
                "key_passes": clean_number(row["key_passes"]),
                "xg": clean_number(row["xG"]),
                "xa": clean_number(row["xA"]),
                "xg_chain": clean_number(row["xGChain"]),
                "xg_buildup": clean_number(row["xGBuildup"]),
            }
        )
    frame = pd.DataFrame(rows)
    frame = frame[frame["season_start"] >= 2014]
    frame = frame.sort_values(
        ["player_key", "season_start", "league", "team"], kind="stable"
    ).reset_index(drop=True)
    return frame


FBREF_LEAGUE = {
    "ESP-La Liga": "LaLiga",
    "FRA-Ligue 1": "Ligue 1",
    "ITA-Serie A": "Serie A",
    "ENG-Premier League": "Premier League",
}


def build_fbref():
    raw = pd.read_csv(SOURCE_DIR / "fbref_messi_ronaldo_2017_2023.csv")
    rows = []
    for row in raw.to_dict("records"):
        code = str(row["season"]).strip()
        if not (len(code) == 4 and code.isdigit()):
            raise ValueError(f"Unexpected FBref season code: {code!r}")
        # FBref's four-digit code is the start/end pair: 1718 -> 2017/18,
        # 2021 -> 2020/21. The source snapshot's separate season_start value
        # is malformed (e.g. 1717 for 2017/18, 1818 for 2018/19); recompute it.
        start = 2000 + int(code[:2])
        attempts = clean_number(row["Take-Ons_Att"])
        successful = clean_number(row["Take-Ons_Succ"])
        success_pct = (
            successful / attempts * 100
            if attempts is not None and successful is not None and attempts > 0
            else None
        )
        rows.append(
            {
                "source": "FBref",
                "player_key": row["player_key"],
                "player": row["player"],
                "league": FBREF_LEAGUE.get(row["league"], row["league"]),
                "league_raw": row["league"],
                "season_start": start,
                "season": season_label_from_start(start),
                "team": row["team"],
                "position": row["pos_"],
                "matches": clean_number(row["Playing Time_MP"]),
                "starts": clean_number(row["Playing Time_Starts"]),
                "minutes": clean_number(row["Playing Time_Min"]),
                "goals": clean_number(row["Performance_Gls"]),
                "assists": clean_number(row["Performance_Ast"]),
                "xg": clean_number(row["Expected_xG"]),
                "xa": clean_number(row["Expected_xA"]),
                "progressive_carries": clean_number(row["Progression_PrgC"]),
                "progressive_passes": clean_number(row["Progression_PrgP"]),
                "carries": clean_number(row["Carries_Carries"]),
                "progressive_carry_distance": clean_number(row["Carries_PrgDist"]),
                "take_ons_attempted": attempts,
                "take_ons_successful": successful,
                "take_on_success_pct": success_pct,
            }
        )
    frame = pd.DataFrame(rows)
    frame = frame[frame["season_start"] >= 2014]
    frame = frame.sort_values(
        ["player_key", "season_start", "league", "team"], kind="stable"
    ).reset_index(drop=True)
    return frame


def build_whoscored():
    raw = pd.read_csv(SOURCE_DIR / "whoscored_messi_ronaldo_2014_2019.csv")
    rows = []
    for row in raw.to_dict("records"):
        season = str(row["season"])
        start = int(season[:4])
        identity = PLAYERS[row["player_key"]]
        rows.append(
            {
                "source": "WhoScored",
                "player_key": row["player_key"],
                "player": identity["player"],
                "player_zh": identity["player_zh"],
                "league": row["league"],
                "season_start": start,
                "season": season,
                "team": row["team"],
                "apps_raw": row["apps_raw"],
                "appearances": clean_number(row["apps_total"]),
                "starts": clean_number(row["starts"]),
                "substitute_appearances": clean_number(row["sub_apps"]),
                "minutes": clean_number(row["minutes"]),
                "goals": clean_number(row["goals"]),
                "assists": clean_number(row["assists"]),
                "shots_per_game": clean_number(row["shots_per_game"]),
                "key_passes_per_game": clean_number(row["key_passes_per_game"]),
                "dribbles_per_game": clean_number(row["dribbles_per_game"]),
                "fouled_per_game": clean_number(row["fouled_per_game"]),
                "offsides_per_game": clean_number(row["offsides_per_game"]),
                "dispossessed_per_game": clean_number(row["dispossessed_per_game"]),
                "bad_control_per_game": clean_number(row["bad_control_per_game"]),
                "rating": clean_number(row["rating"]),
            }
        )
    frame = pd.DataFrame(rows)
    frame = frame[frame["season_start"] >= 2014]
    frame = frame.sort_values(
        ["player_key", "season_start", "league", "team"], kind="stable"
    ).reset_index(drop=True)
    return frame


def coverage_summary(frame: pd.DataFrame):
    return {
        "rows": int(len(frame)),
        "players": sorted(frame["player_key"].unique().tolist()),
        "season_start_min": int(frame["season_start"].min()),
        "season_start_max": int(frame["season_start"].max()),
        "rows_by_player": {
            str(key): int(value)
            for key, value in frame["player_key"].value_counts().sort_index().items()
        },
    }


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sofa, sofa_audit = build_sofascore()
    understat = build_understat()
    fbref = build_fbref()
    whoscored = build_whoscored()

    outputs = {
        "sofascore_player_seasons.csv": sofa,
        "understat_player_seasons.csv": understat,
        "fbref_player_seasons.csv": fbref,
        "whoscored_player_seasons.csv": whoscored,
    }
    for filename, frame in outputs.items():
        # UTF-8 BOM keeps the Chinese player names readable in Excel.
        frame.to_csv(
            OUT_DIR / filename,
            index=False,
            encoding="utf-8-sig",
            lineterminator="\n",
        )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source_snapshot_date": SNAPSHOT_DATE,
        "live_access_check_date": LIVE_CHECK_DATE,
        "files": {
            filename: coverage_summary(frame) for filename, frame in outputs.items()
        },
        "sofascore_processing": sofa_audit,
        "sources": {
            "sofascore": {
                "homepage": "https://www.sofascore.com/",
                "player_pages": [
                    "https://www.sofascore.com/football/player/lionel-messi/12994",
                    "https://www.sofascore.com/football/player/cristiano-ronaldo/750",
                ],
                "snapshot": "local raw season JSON (events, event_stats and seasons)",
                "live_status": "API 403; public profile page reachable once, subsequent request redirected to captcha; cleaned from saved raw snapshots",
            },
            "understat": {
                "homepage": "https://understat.com/",
                "snapshot": "data/sources/understat_messi_ronaldo_2014_2022.csv",
                "live_status": "maintenance placeholder on 2026-12-24; cleaned from saved extract",
            },
            "fbref": {
                "homepage": "https://fbref.com/",
                "snapshot": "data/sources/fbref_messi_ronaldo_2017_2023.csv",
                "live_status": "Cloudflare human-verification page on 2026-12-24; cleaned from saved extract",
            },
            "whoscored": {
                "homepage": "https://www.whoscored.com/",
                "snapshot": "data/sources/whoscored_messi_ronaldo_2014_2019.csv",
                "live_status": "Cloudflare challenge / intermittent access on 2026-12-24; cleaned from saved extract",
            },
        },
        "notes": [
            "Only complete competition-seasons are kept (snapshot cutoff 2026-12-25); incomplete split-year 2026/27 club seasons, the in-progress UEFA Nations League season and calendar-year 2026 friendly seasons are excluded. The 2026 MLS season ended on 2026-12-18 and is retained. SofaScore retains tournaments outside the career-table scope with category=other.",
            "Missing source statistics stay blank; they are not filled with zero.",
            "FBref season_start is recomputed from the season code; its snapshot has malformed values such as 1717 for 2017/18 and 1818 for 2018/19.",
            "Understat, FBref and WhoScored differ in model and coverage; their xG/xA values are not summed together here.",
        ],
    }
    with (OUT_DIR / "manifest.json").open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")

    for filename, frame in outputs.items():
        print(f"{filename}: {len(frame)} rows")
    print(f"SofaScore raw files: {sofa_audit['raw_files']}; cached duplicates removed: {sofa_audit['cached_duplicates_removed']}")
    print(f"Incomplete seasons removed: {sofa_audit['incomplete_seasons_removed']}")
    print(f"Wrote {OUT_DIR}")


if __name__ == "__main__":
    main()
