#!/usr/bin/env python3
"""Build the expanded shot-level dataset for the xG project.

Two source-native tables are produced so provider xG values are never mixed:

* ``league_shots.csv`` — Understat shots for four complete top-five league
  histories from 2014/15 through 2023/24, plus Ligue 1 from 2017/18 onward.
  Two missing matches are restored from a second public Understat snapshot.
  Any league season with fewer matches than its completed format requires is
  excluded in full (for example the curtailed 2019/20 Ligue 1 season).
* ``statsbomb_international_shots.csv`` — senior men's World Cup and other
  international tournament shots from the complete editions available in the
  selected StatsBomb Open Data manifest.

Raw Kaggle downloads are intentionally kept outside Git. The local paths used
for this build are documented in ``data/model/README.md``.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
LEAGUES = {
    "EPL": ("Premier League", "epl", 2014),
    "La_Liga": ("La Liga", "la_liga", 2014),
    "Bundesliga": ("Bundesliga", "bundesliga", 2014),
    "Serie_A": ("Serie A", "serie_a", 2014),
    "Ligue_1": ("Ligue 1", "ligue_1", 2017),
}
REPAIR_MATCHES = {13215: "Serie_A", 10862: "Ligue_1"}


def read_understat_csv(path: Path) -> pd.DataFrame:
    """Read the heterogeneous Kaggle copies of Understat's shot tables."""
    first = path.read_text(encoding="utf-8-sig").splitlines()[0]
    if first.startswith(";"):
        names = first.lstrip(";").split(";")
        frame = pd.read_csv(path, sep=";", skiprows=1, names=names, low_memory=False)
    else:
        frame = pd.read_csv(path, low_memory=False)
        frame = frame.drop(columns=["Unnamed: 0"], errors="ignore")
    frame = frame.rename(columns={"xG": "xg"})
    if "xG Understat" in frame.columns:
        frame = frame.rename(columns={"xG Understat": "xg"})
    required = {
        "id", "minute", "result", "X", "Y", "xg", "player", "h_a", "player_id",
        "situation", "season", "shotType", "match_id", "h_team", "a_team",
        "h_goals", "a_goals", "date", "player_assisted", "lastAction",
    }
    missing = required - set(frame.columns)
    if missing:
        raise ValueError(f"{path}: missing columns {sorted(missing)}")
    return frame[list(required)]


def expected_played_matches(league: str, season: int) -> int:
    if league == "Bundesliga":
        return 306
    if league == "Ligue_1" and season == 2023:
        return 306  # 18-team, two-round format completed in 2023/24
    return 380


def normalise_understat(frame: pd.DataFrame, league: str, source: str) -> pd.DataFrame:
    out = frame.copy()
    out["league"] = league
    out["season"] = pd.to_numeric(out["season"], errors="raise").astype(int)
    out["match_id"] = pd.to_numeric(out["match_id"], errors="raise").astype(int)
    out["shot_id"] = pd.to_numeric(out["id"], errors="raise").astype(int)
    out["match_date"] = pd.to_datetime(out["date"], errors="coerce")
    for col in ("X", "Y", "xg", "minute"):
        out[col] = pd.to_numeric(out[col], errors="coerce")
    out["xg"] = out["xg"].clip(0, 1)
    out["x"] = out["X"].clip(0, 1)
    out["y"] = out["Y"].clip(0, 1)
    # Match StatsBomb's 120 x 80 pitch-coordinate scale so the two providers
    # can share distance/angle features in one cross-provider xG model.
    x_pitch = out["x"] * 120.0
    y_pitch = out["y"] * 80.0
    out["distance"] = np.sqrt((120.0 - x_pitch) ** 2 + (y_pitch - 40.0) ** 2)
    out["angle_deg"] = np.degrees(np.arctan2((y_pitch - 40.0).abs(), (120.0 - x_pitch).clip(lower=1e-4)))
    out["abs_y"] = (y_pitch - 40.0).abs()
    out["is_goal"] = out["result"].eq("Goal").astype(int)
    out["is_own_goal"] = out["result"].eq("OwnGoal").astype(int)
    out["shot_type"] = out["shotType"].fillna("Unknown").astype(str)
    out["body_part_understat"] = out["shotType"].map(
        {"RightFoot": "Right Foot", "LeftFoot": "Left Foot", "Head": "Head", "OtherBodyPart": "Other"}
    ).fillna("Unknown")
    out["situation"] = out["situation"].fillna("Unknown").astype(str)
    out["last_action"] = out["lastAction"].fillna("NoAction").replace({"None": "NoAction"}).astype(str)
    out["h_a"] = out["h_a"].fillna("Unknown").astype(str)
    out["player_assisted"] = out["player_assisted"].fillna("Unassisted").replace({"None": "Unassisted"}).astype(str)
    out["assisted"] = (~out["player_assisted"].isin(["Unassisted", "", "nan"])).astype(int)
    out["provider"] = "Understat"
    out["source_snapshot"] = source
    slug = LEAGUES[league][1]
    out["season_key"] = out.apply(lambda row: f"{slug}_{row['season']}_{str(row['season'] + 1)[-2:]}", axis=1)
    out["season_label"] = out.apply(lambda row: f"{row['season']}/{str(row['season'] + 1)[-2:]}", axis=1)
    return out


def build_league_table(understat_root: Path, repair_path: Path, processed_dir: Path, results_dir: Path):
    parts, coverage_rows = [], []
    missing_matches = []
    for league, (league_name, slug, first_season) in LEAGUES.items():
        path = understat_root / league / "shot_data.csv"
        frame = read_understat_csv(path)
        frame = frame[pd.to_numeric(frame["season"], errors="coerce").between(first_season, 2023)].copy()
        norm = normalise_understat(frame, league, "mexwell/understat-database")
        seen_matches = set(norm["match_id"].unique())
        for season in sorted(norm["season"].unique()):
            expected = expected_played_matches(league, int(season))
            have = norm.loc[norm["season"].eq(season), "match_id"].nunique()
            if have != expected:
                missing_matches.append((league, int(season), expected, have))
        parts.append(norm)

    repair = read_understat_csv(repair_path)
    repair = repair[pd.to_numeric(repair["match_id"], errors="coerce").isin(REPAIR_MATCHES)].copy()
    repair_parts = []
    for match_id, league in REPAIR_MATCHES.items():
        rows = repair[pd.to_numeric(repair["match_id"], errors="raise").eq(match_id)].copy()
        if rows.empty:
            raise ValueError(f"Repair snapshot lacks match {match_id}")
        repair_parts.append(
            normalise_understat(rows, league, "arkadiusz-karos/soccer-data-of-teams-players-and-shots-2018-2023")
        )
    repair_norm = pd.concat(repair_parts, ignore_index=True)

    league_shots = pd.concat(parts + [repair_norm], ignore_index=True)
    league_shots = league_shots.drop_duplicates(["league", "match_id", "shot_id"], keep="last")
    league_shots = league_shots.sort_values(["league", "season", "match_date", "match_id", "minute", "shot_id"])

    excluded_seasons = []
    excluded_pairs = set()
    for league, (league_name, slug, first_season) in LEAGUES.items():
        for season in range(first_season, 2024):
            rows = league_shots[league_shots["league"].eq(league) & league_shots["season"].eq(season)]
            expected = expected_played_matches(league, season)
            matches = rows["match_id"].nunique()
            if matches < expected:
                excluded_pairs.add((league, int(season)))
                excluded_seasons.append(
                    {
                        "league": league_name,
                        "season": f"{season}/{str(season + 1)[-2:]}",
                        "matches_available": int(matches),
                        "matches_required_for_complete_season": int(expected),
                    }
                )
                continue
            if matches > expected:
                raise AssertionError(f"{league} {season}: {matches} matches, expected {expected}")
            coverage_rows.append(
                {
                    "provider": "Understat",
                    "league": league_name,
                    "season": f"{season}/{str(season + 1)[-2:]}",
                    "season_start": season,
                    "matches_included": int(matches),
                    "matches_expected_official_played": int(expected),
                    "scheduled_league_matches": int(expected),
                    "shots": int(len(rows)),
                    "goals": int(rows["is_goal"].sum()),
                    "own_goals_excluded_from_model": int(rows["is_own_goal"].sum()),
                    "xg_total": float(rows["xg"].sum()),
                    "complete_for_model": int(matches == expected and rows["is_goal"].notna().all()),
                    "source": "; ".join(sorted(rows["source_snapshot"].unique())),
                }
            )
    excluded_rows = pd.MultiIndex.from_frame(league_shots[["league", "season"]]).isin(excluded_pairs)
    league_shots = league_shots.loc[~excluded_rows].copy()
    coverage = pd.DataFrame(coverage_rows)
    results_dir.mkdir(parents=True, exist_ok=True)
    processed_dir.mkdir(parents=True, exist_ok=True)
    coverage.to_csv(results_dir / "extended_league_coverage.csv", index=False, encoding="utf-8-sig")
    league_shots.to_csv(processed_dir / "league_shots.csv", index=False, encoding="utf-8-sig")
    print(
        f"league shots: {len(league_shots):,}; matches: {league_shots['match_id'].nunique():,}; "
        f"leagues: {league_shots['league'].nunique()}; seasons: {coverage.shape[0]}"
    )
    print(coverage.groupby("league").agg(seasons=("season", "size"), matches=("matches_included", "sum"), shots=("shots", "sum")).to_string())
    if excluded_seasons:
        print("Excluded incomplete league seasons:")
        for item in excluded_seasons:
            print(" ", item)
    if missing_matches:
        print("Match-count gaps before second-snapshot repair (incomplete seasons are dropped):")
        for league, season, expected, have in missing_matches:
            print(" ", league, season, f"{have}/{expected}")
    return league_shots, coverage, excluded_seasons


def parse_statsbomb(selected_path: Path, events_dir: Path):
    manifest = json.loads(selected_path.read_text(encoding="utf-8"))
    selected = [match for match in manifest if bool(match.get("edition_complete"))]
    if len(selected) != len(manifest):
        skipped = len(manifest) - len(selected)
        print(f"Excluded {skipped} incomplete-manifest international matches")
    if not selected:
        raise ValueError("No complete StatsBomb international editions selected")
    rows = []
    missing_files = []
    for match in selected:
        path = events_dir / f"{match['match_id']}.json"
        if not path.exists():
            missing_files.append(match["match_id"])
            continue
        events = json.loads(path.read_text(encoding="utf-8"))
        for event in events:
            if event.get("type", {}).get("name") != "Shot":
                continue
            # Shots in penalty shootouts (period 5) are not part of the open-play
            # shot model, matching the original StatsBomb project's convention.
            if int(event.get("period", 0)) > 4:
                continue
            shot = event.get("shot", {})
            location = event.get("location") or [np.nan, np.nan]
            x, y = float(location[0]), float(location[1])
            dx, dy = 120.0 - x, abs(y - 40.0)
            outcome = shot.get("outcome", {}).get("name", "Unknown")
            is_goal = int(outcome == "Goal")
            rows.append(
                {
                    "provider": "StatsBomb",
                    "match_id": str(match["match_id"]),
                    "match_date": match["match_date"],
                    "competition": match["competition"],
                    "season": match["season"],
                    "season_key": match["season_key"],
                    "category": match["category"],
                    "home_team": match["home"],
                    "away_team": match["away"],
                    "edition_available_matches": match["edition_available_matches"],
                    "edition_expected_matches": match["edition_expected_matches"],
                    "edition_complete": int(bool(match["edition_complete"])),
                    "event_id": event.get("id"),
                    "event_index": event.get("index"),
                    "period": event.get("period"),
                    "minute": event.get("minute"),
                    "second": event.get("second"),
                    "team_id": event.get("team", {}).get("id"),
                    "team_name": event.get("team", {}).get("name"),
                    "player_id": event.get("player", {}).get("id"),
                    "player_name": event.get("player", {}).get("name"),
                    "location_x": x,
                    "location_y": y,
                    "distance": float(math.hypot(dx, dy)) if math.isfinite(dx) and math.isfinite(dy) else np.nan,
                    "angle_deg": float(math.degrees(math.atan2(dy, max(dx, 0.0)))) if math.isfinite(dx) and math.isfinite(dy) else np.nan,
                    "abs_y": abs(y - 40.0),
                    "statsbomb_xg": float(shot.get("statsbomb_xg", np.nan)),
                    "shot_type": shot.get("type", {}).get("name", "Unknown"),
                    "body_part": shot.get("body_part", {}).get("name", "Unknown"),
                    "technique": shot.get("technique", {}).get("name", "Unknown"),
                    "play_pattern": event.get("play_pattern", {}).get("name", "Unknown"),
                    "outcome": outcome,
                    "is_goal": is_goal,
                    "is_penalty": int(shot.get("type", {}).get("name") == "Penalty"),
                    "shots_on_target": int(outcome in {"Goal", "Saved", "Saved to Post"}),
                    "under_pressure": int(bool(event.get("under_pressure"))),
                    "first_time": int(bool(shot.get("first_time"))),
                    "deflected": int(bool(shot.get("deflected"))),
                    "one_on_one": int(bool(shot.get("one_on_one"))),
                    "aerial_won": int(bool(shot.get("aerial_won"))),
                    "open_goal": int(bool(shot.get("open_goal"))),
                    "follows_dribble": int(bool(shot.get("follows_dribble"))),
                    "has_freeze_frame": int(bool(shot.get("freeze_frame"))),
                }
            )
    if missing_files:
        raise FileNotFoundError(f"{len(missing_files)} selected event files missing: {missing_files[:10]}")
    shots = pd.DataFrame(rows).sort_values(["category", "match_date", "match_id", "event_index"])
    return shots, selected


def build_statsbomb_table(selected_path: Path, events_dir: Path, processed_dir: Path, results_dir: Path):
    shots, selected = parse_statsbomb(selected_path, events_dir)
    matches_meta = pd.DataFrame(selected)
    coverage = (
        matches_meta.groupby(
            ["category", "competition", "season", "season_key", "edition_available_matches", "edition_expected_matches", "edition_complete"],
            as_index=False,
        )
        .agg(matches=("match_id", "nunique"), first_match=("match_date", "min"), last_match=("match_date", "max"))
    )
    shot_summary = (
        shots.groupby(["category", "competition", "season"])
        .agg(shots=("event_id", "size"), goals=("is_goal", "sum"), xg_total=("statsbomb_xg", "sum"))
        .reset_index()
    )
    coverage = coverage.merge(shot_summary, on=["category", "competition", "season"], how="left", validate="one_to_one")
    for category in ("world_cup", "national_team_other"):
        subset = coverage[coverage["category"].eq(category)].sort_values(["first_match", "season"])
        subset.to_csv(results_dir / (f"extended_{category}_coverage.csv"), index=False, encoding="utf-8-sig")
    processed_dir.mkdir(parents=True, exist_ok=True)
    shots.to_csv(processed_dir / "statsbomb_international_shots.csv", index=False, encoding="utf-8-sig")
    print(
        f"StatsBomb international shots: {len(shots):,}; matches: {shots['match_id'].nunique():,}; "
        f"editions: {shots['season_key'].nunique()}"
    )
    print(coverage.groupby("category").agg(editions=("season_key", "nunique"), matches=("matches", "sum"), shots=("shots", "sum")).to_string())
    return shots, coverage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--understat-root", type=Path, default=ROOT.parent / "understat_database/understats")
    parser.add_argument("--repair-shots", type=Path, default=ROOT.parent / "understat_shots_arkadiusz.csv")
    parser.add_argument("--selected", type=Path, default=ROOT / "data/model/extended_selected_matches.json")
    parser.add_argument("--events-dir", type=Path, default=ROOT / "data/model/raw/events")
    parser.add_argument("--processed-dir", type=Path, default=ROOT / "data/model/processed")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results/xg_extended")
    args = parser.parse_args()
    args.results_dir.mkdir(parents=True, exist_ok=True)
    league_shots, league_cov, excluded_seasons = build_league_table(
        args.understat_root, args.repair_shots, args.processed_dir, args.results_dir
    )
    sb_shots, sb_cov = build_statsbomb_table(args.selected, args.events_dir, args.processed_dir, args.results_dir)
    summary = {
        "providers": ["Understat", "StatsBomb"],
        "provider_xg_not_mixed": True,
        "league_shots": int(len(league_shots)),
        "league_matches": int(league_shots["match_id"].nunique()),
        "league_seasons": int(league_cov.shape[0]),
        "league_own_goals_kept_in_raw_but_excluded_from_model": int(league_shots["is_own_goal"].sum()),
        "statsbomb_international_shots": int(len(sb_shots)),
        "statsbomb_international_matches": int(sb_shots["match_id"].nunique()),
        "statsbomb_editions": int(sb_shots["season_key"].nunique()),
        "world_cup_editions": int(sb_cov.loc[sb_cov["category"].eq("world_cup"), "season_key"].nunique()),
        "national_other_editions": int(sb_cov.loc[sb_cov["category"].eq("national_team_other"), "season_key"].nunique()),
        "excluded_incomplete_league_seasons": excluded_seasons,
    }
    (args.results_dir / "extended_dataset_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
