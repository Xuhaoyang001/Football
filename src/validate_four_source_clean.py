#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Validate the normalized four-source tables against their snapshots."""
from __future__ import annotations

import json
import math
from pathlib import Path

import pandas as pd

from season_scope import is_complete_season


ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "clean"
SOURCES = ROOT / "data" / "sources"
PROCESSED = ROOT / "data" / "processed"


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def assert_common(frame, name):
    require(len(frame) > 0, f"{name}: empty table")
    require(not frame.columns.duplicated().any(), f"{name}: duplicate column names")
    require(
        set(frame["player_key"].dropna()) <= {"messi", "ronaldo"},
        f"{name}: unexpected player_key",
    )
    require(frame["season_start"].notna().all(), f"{name}: missing season_start")
    require((frame["season_start"] >= 2014).all(), f"{name}: pre-2014 rows")
    require(
        frame["season"].astype(str).str[:4].astype(int).eq(frame["season_start"]).all(),
        f"{name}: season label does not match season_start",
    )


def main():
    sofa = pd.read_csv(CLEAN / "sofascore_player_seasons.csv")
    understat = pd.read_csv(CLEAN / "understat_player_seasons.csv")
    fbref = pd.read_csv(CLEAN / "fbref_player_seasons.csv")
    whoscored = pd.read_csv(CLEAN / "whoscored_player_seasons.csv")
    manifest = json.loads((CLEAN / "manifest.json").read_text(encoding="utf-8"))

    for frame, name in [
        (sofa, "SofaScore"),
        (understat, "Understat"),
        (fbref, "FBref"),
        (whoscored, "WhoScored"),
    ]:
        assert_common(frame, name)
        categories = frame["category"] if "category" in frame else "league"
        tournaments = frame["tournament"] if "tournament" in frame else frame["league"]
        require(
            all(
                is_complete_season(category, tournament, season)
                for category, tournament, season in zip(categories, tournaments, frame["season"])
            ),
            f"{name}: incomplete season present",
        )
        require(
            manifest["files"][f"{name.lower()}_player_seasons.csv"]["rows"] == len(frame),
            f"{name}: manifest row count mismatch",
        )

    require(
        not sofa.duplicated(
            ["player_key", "tournament_id", "season", "team_id"]
        ).any(),
        "SofaScore: duplicate player-tournament-season-team keys",
    )
    require(
        not understat.duplicated(
            ["player_key", "league", "season", "team"]
        ).any(),
        "Understat: duplicate player-league-season-team keys",
    )
    require(
        not fbref.duplicated(["player_key", "league", "season", "team"]).any(),
        "FBref: duplicate player-league-season-team keys",
    )
    require(
        not whoscored.duplicated(["player_key", "league", "season", "team"]).any(),
        "WhoScored: duplicate player-league-season-team keys",
    )

    # Every 2014+ snapshot row is accounted for: collapse one cached SofaScore
    # duplicate, then drop six competition-seasons that are not complete at
    # the snapshot cutoff.
    require(
        len(sofa) + manifest["sofascore_processing"]["cached_duplicates_removed"]
        + manifest["sofascore_processing"]["incomplete_seasons_removed"]
        == manifest["sofascore_processing"]["raw_files"],
        "SofaScore: row accounting mismatch",
    )
    require(len(understat) == len(pd.read_csv(SOURCES / "understat_messi_ronaldo_2014_2022.csv")), "Understat: row count changed")
    require(len(fbref) == len(pd.read_csv(SOURCES / "fbref_messi_ronaldo_2017_2023.csv")), "FBref: row count changed")
    require(len(whoscored) == len(pd.read_csv(SOURCES / "whoscored_messi_ronaldo_2014_2019.csv")), "WhoScored: row count changed")

    # Cross-check the normalized SofaScore rows against the existing career
    # grouping. The career table may fill missing season-file fields with
    # event-stat fallback, so only non-blank clean values are compared.
    groups = pd.read_csv(PROCESSED / "career_group_totals.csv")
    matched = groups.merge(
        sofa[sofa["in_career_scope"]],
        on=["player_key", "category", "tournament", "season"],
        how="inner",
        suffixes=("_career", "_clean"),
    )
    require(len(matched) == 75, "SofaScore: expected 75 overlapping career groups")
    comparisons = {
        "matches": "appearances",
        "minutes_career": "minutes_clean",
        "goals_career": "goals_clean",
        "assists_career": "assists_clean",
        "shots_career": "shots_clean",
        "key_passes_career": "key_passes_clean",
        "passes": "total_passes",
        "passes_completed": "accurate_passes",
        "big_chances_created_career": "big_chances_created_clean",
    }
    for career_col, clean_col in comparisons.items():
        pair = matched[[career_col, clean_col]].dropna()
        if pair.empty:
            continue
        difference = (pair[career_col] - pair[clean_col]).abs()
        require(
            (difference < 1e-8).all(),
            f"SofaScore: {clean_col} disagrees with career totals",
        )

    # FBref season code is the authoritative season start; verify the known
    # corrected cases and a few normalized fields.
    fb1718 = fbref[(fbref["player_key"] == "messi") & (fbref["season"] == "2017/18")]
    require(len(fb1718) == 1 and int(fb1718.iloc[0]["season_start"]) == 2017, "FBref: 1718 season mapping")
    require(
        math.isclose(float(fb1718.iloc[0]["xg"]), 27.1, abs_tol=1e-8),
        "FBref: xG normalization",
    )
    us1415 = understat[(understat["player_key"] == "messi") & (understat["season"] == "2014/15")]
    require(len(us1415) == 1 and math.isclose(float(us1415.iloc[0]["xg"]), 35.891770, abs_tol=1e-6), "Understat: season/xG normalization")
    ws1415 = whoscored[(whoscored["player_key"] == "messi") & (whoscored["season"] == "2014/15")]
    require(len(ws1415) == 1 and float(ws1415.iloc[0]["dribbles_per_game"]) == 4.6, "WhoScored: rate normalization")

    print("rows:", len(sofa), len(understat), len(fbref), len(whoscored))
    print("SofaScore career groups cross-checked:", len(matched))
    print("VALIDATION PASSED")


if __name__ == "__main__":
    main()
