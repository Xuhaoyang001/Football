#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Consistency checks for top-four opponent and key-goal extensions."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from season_scope import is_complete_season

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
CATEGORIES = ["league", "champions_league", "world_cup", "national_other",
              "national_team", "overall"]


def close(a, b, tolerance=1e-6):
    if pd.isna(a) and pd.isna(b):
        return True
    if pd.isna(a) or pd.isna(b):
        return False
    return abs(float(a) - float(b)) <= tolerance


def main():
    matches = pd.read_csv(PROCESSED / "career_match_log.csv")
    totals = pd.read_csv(PROCESSED / "career_totals.csv")
    strong = pd.read_csv(PROCESSED / "career_strong_totals.csv")
    strong_groups = pd.read_csv(PROCESSED / "career_strong_group_totals.csv")
    key = pd.read_csv(PROCESSED / "career_key_goal_totals.csv")
    key_groups = pd.read_csv(PROCESSED / "career_key_goal_group_totals.csv")
    errors = []

    def check(condition, message):
        if not condition:
            errors.append(message)

    check(len(matches) == 1167, f"unexpected match rows: {len(matches)}")
    check(len(strong) == 4, f"unexpected strong total rows: {len(strong)}")
    check(len(strong_groups) == 43, f"unexpected strong group rows: {len(strong_groups)}")
    check(len(key) == 12, f"unexpected key-goal total rows: {len(key)}")
    check(len(key_groups) == 93, f"unexpected key-goal group rows: {len(key_groups)}")

    for table_name, frame in [
        ("match log", matches),
        ("strong groups", strong_groups),
        ("key-goal groups", key_groups),
    ]:
        incomplete = frame[
            ~frame.apply(
                lambda row: is_complete_season(row["category"], row["tournament"], row["season"]),
                axis=1,
            )
        ]
        check(len(incomplete) == 0, f"{table_name}: incomplete seasons present")
    check(
        pd.to_numeric(matches["top4_provisional"], errors="coerce").fillna(0).sum() == 0,
        "strong-opponent rows use a provisional table from an incomplete season",
    )

    required_match = [
        "opponent_league", "opponent_league_rank", "is_top4_opponent",
        "top4_scope", "top4_status", "top4_provisional",
        "key_goal_status", "espn_event_id", "espn_score",
        "timeline_player_goals", "key_goals", "equalizing_goals",
        "go_ahead_goals", "key_goals_broad", "goals_while_trailing",
        "goals_while_tied", "key_goal_evaluated", "timeline_score_matches",
    ]
    missing = [c for c in required_match if c not in matches.columns]
    check(not missing, f"match log missing columns: {missing}")
    if missing:
        print("VALIDATION FAILED")
        for err in errors:
            print("-", err)
        raise SystemExit(1)

    check(not matches.duplicated(["player_key", "match_id"]).any(), "duplicate match rows")
    check(not strong.duplicated(["player_key", "category"]).any(), "duplicate strong rows")
    check(not strong_groups.duplicated(
        ["player_key", "category", "season", "tournament"]).any(), "duplicate strong group rows")
    check(not key.duplicated(["player_key", "category"]).any(), "duplicate key-goal rows")

    check(set(matches["top4_status"]) <= {
        "top4", "not_top4", "not_big_five", "not_applicable", "standings_unavailable",
        "team_not_in_standings",
    }, "unknown top4 status")
    check(not (matches["top4_status"] == "team_not_in_standings").any(),
          "some opponents were not matched to standings")
    check((matches.loc[matches.is_top4_opponent, "opponent_league_rank"].dropna() <= 4).all(),
          "is_top4_opponent true but rank > 4")
    check((matches.loc[matches.is_top4_opponent, "top4_status"] == "top4").all(),
          "is_top4_opponent true but status != top4")
    check(set(matches.loc[matches.top4_status == "not_applicable", "category"])
          <= {"world_cup", "national_other"}, "club match marked not_applicable")

    goal_rows = matches[pd.to_numeric(matches["goals"], errors="coerce") > 0]
    check(set(goal_rows["key_goal_status"]) <= {"ok", "timeline_goal_count_mismatch",
                                                "timeline_match_not_found",
                                                "timeline_unavailable"},
          "unexpected key-goal status for a scoring match")
    check(not (goal_rows["key_goal_status"] == "timeline_match_not_found").any(),
          "a scoring match still has no ESPN match")
    check(not (goal_rows["key_goal_status"] == "timeline_goal_count_mismatch").any(),
          "a scoring match has a goal-count mismatch")
    evaluated = matches["key_goal_status"].isin(["ok", "no_goals"])
    check((matches["key_goal_evaluated"].astype(str).str.lower() == "true").equals(evaluated),
          "key_goal_evaluated disagrees with key_goal_status")

    # Top-four totals must equal the corresponding subset of the match log.
    for _, row in strong.iterrows():
        subset = matches[
            (matches.player_key == row.player_key)
            & (matches.category == row.category)
            & (matches.is_top4_opponent == True)  # noqa: E712
        ]
        check(len(subset) == int(row["matches"]),
              f"strong matches mismatch {row.player_key}/{row.category}")
        for field in ["minutes", "goals", "assists", "xg_event", "xa_event",
                      "progressive_carries_event", "shots", "key_passes"]:
            vals = pd.to_numeric(subset[field], errors="coerce").dropna()
            expected = vals.sum() if len(vals) else None
            check(close(row[field], expected),
                  f"strong sum mismatch {row.player_key}/{row.category}/{field}")
        for field, denominator in [
            ("goals", "minutes"), ("assists", "minutes"),
            ("xg_event", "xg_event_minutes"), ("xa_event", "xa_event_minutes"),
            ("progressive_carries_event", "progressive_carries_event_minutes"),
        ]:
            minutes = row.get(denominator)
            expected = (row[field] / minutes * 90) if pd.notna(row[field]) and minutes else None
            check(close(row.get(f"{field}_per90"), expected),
                  f"strong per90 mismatch {row.player_key}/{row.category}/{field}")
        check(int(row["xg_event_matches"]) == int(subset["xg_event"].notna().sum()),
              f"strong xG coverage mismatch {row.player_key}/{row.category}")

    # Strong group rows must add up to the 4 summary rows.
    for _, row in strong.iterrows():
        subset = strong_groups[
            (strong_groups.player_key == row.player_key)
            & (strong_groups.category == row.category)
        ]
        check(int(subset["matches"].sum()) == int(row["matches"]),
              f"strong group matches mismatch {row.player_key}/{row.category}")

    # Key-goal totals must equal evaluated rows in the match log.
    for _, row in key.iterrows():
        if row.category == "overall":
            subset = matches[matches.player_key == row.player_key]
        elif row.category == "national_team":
            subset = matches[(matches.player_key == row.player_key)
                             & matches.category.isin(["world_cup", "national_other"])]
        else:
            subset = matches[(matches.player_key == row.player_key)
                              & (matches.category == row.category)]
        eval_subset = subset[subset["key_goal_status"].isin(["ok", "no_goals"])]
        check(len(subset) == int(row["matches"]), f"key matches mismatch {row.player_key}/{row.category}")
        check(int(eval_subset.shape[0]) == int(row["key_goal_evaluated_matches"]),
              f"key evaluated matches mismatch {row.player_key}/{row.category}")
        for field in ["key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
                      "goals_while_trailing", "goals_while_tied"]:
            expected = pd.to_numeric(eval_subset[field], errors="coerce").sum()
            check(close(row[field], expected), f"key sum mismatch {row.player_key}/{row.category}/{field}")
        minutes = row["key_goal_minutes"]
        expected_per90 = row["key_goals"] / minutes * 90 if minutes else None
        check(close(row["key_goals_per90"], expected_per90),
              f"key per90 mismatch {row.player_key}/{row.category}")
        evaluated_goals = row["key_goal_evaluated_goals"]
        expected_share = row["key_goals"] / evaluated_goals if evaluated_goals else None
        check(close(row["key_goal_share"], expected_share),
              f"key share mismatch {row.player_key}/{row.category}")

    # The totals table must carry the same key-goal values as the key table.
    totals_idx = totals.set_index(["player_key", "category"])
    key_idx = key.set_index(["player_key", "category"])
    check(len(totals_idx) == len(totals), "totals has duplicate player/category keys")
    for field in ["key_goals", "equalizing_goals", "go_ahead_goals", "key_goals_broad",
                  "key_goals_per90", "key_goal_share", "key_goal_coverage_goals"]:
        if field not in totals_idx.columns:
            check(False, f"totals missing key field {field}")
            continue
        mismatches = []
        for idx in key_idx.index:
            if idx in totals_idx.index:
                if not close(totals_idx.at[idx, field], key_idx.at[idx, field]):
                    mismatches.append(idx)
        check(not mismatches, f"totals/key mismatch {field}: {mismatches[:2]}")

    if errors:
        print("VALIDATION FAILED")
        for err in errors:
            print("-", err)
        raise SystemExit(1)

    print("VALIDATION PASSED")
    print(f"strong: {len(strong)} totals, {len(strong_groups)} groups; "
          f"top-four matches: {int(strong['matches'].sum())}")
    print(f"key goals: {len(key)} totals, {len(key_groups)} groups; "
          f"evaluated matches: {int(matches['key_goal_status'].isin(['ok', 'no_goals']).sum())}")
    print("key-goal status:")
    print(matches["key_goal_status"].fillna("goals_missing").value_counts().to_string())


if __name__ == "__main__":
    main()
