#!/usr/bin/env python3
"""Build shot-level and player-match tables from StatsBomb Open Data.

The dataset contains only complete men's senior seasons/tournaments:
  * complete domestic leagues: 2015/16 La Liga, Premier League and Serie A,
    plus the 2021/22 Indian Super League;
  * complete FIFA World Cups: 2018 and 2022;
  * complete other national-team tournaments: UEFA Euro 2020 and 2024,
    Copa America 2024 and the 2023 Africa Cup of Nations.

Every included competition season is verified against its full scheduled match
count by `build_selection.py`. Incomplete seasons (including UEFA Champions
League, for which Open Data only contains finals) are deliberately excluded.
Scopes provide both individual season keys and category aggregate keys (`league`,
`world_cup`, `national_team_other`, plus the empty audited `champions_league`),
so categories are never mixed accidentally.

`player_match_stats.csv` contains position metadata and a broad set of advanced
passing, carrying, defensive, pressing and goalkeeping counts.

Coordinates use the StatsBomb 120x80 convention; each team attacks toward x=120.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

BOX_X = 102.0
BOX_Y_MIN, BOX_Y_MAX = 18.0, 62.0
GOAL_X, GOAL_Y = 120.0, 40.0
LEFT_POST = (120.0, 36.0)
RIGHT_POST = (120.0, 44.0)

SCOPE_KEYS = [
    "laliga_2015_16",
    "premier_league_2015_16",
    "serie_a_2015_16",
    "indian_super_league_2021_22",
    "world_cup_2018",
    "world_cup_2022",
    "euro_2020",
    "euro_2024",
    "copa_america_2024",
    "afcon_2023",
    "league",
    "champions_league",
    "world_cup",
    "national_team_other",
    "overall",
]


def parse_time(value):
    """Parse a StatsBomb 'MM:SS' clock value into minutes."""
    if value is None:
        return None
    minute, second = str(value).split(":")
    return int(minute) + int(second) / 60.0


def in_box(x, y):
    return (
        x is not None
        and y is not None
        and x >= BOX_X
        and BOX_Y_MIN <= y <= BOX_Y_MAX
    )


def point_in_triangle(px, py, a, b, c):
    """Strict-ish barycentric point-in-triangle test."""
    ax, ay = a
    bx, by = b
    cx, cy = c
    d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
    d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
    d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
    has_neg = (d1 < 0) or (d2 < 0) or (d3 < 0)
    has_pos = (d1 > 0) or (d2 > 0) or (d3 > 0)
    return not (has_neg and has_pos)


def shot_angle_degrees(x, y):
    """Angle subtended by the two goal posts from the shot location."""
    sx, sy = x, y
    lx, ly = LEFT_POST
    rx, ry = RIGHT_POST
    v1x, v1y = lx - sx, ly - sy
    v2x, v2y = rx - sx, ry - sy
    n1 = math.hypot(v1x, v1y)
    n2 = math.hypot(v2x, v2y)
    if n1 == 0 or n2 == 0:
        return 0.0
    cos_angle = max(-1.0, min(1.0, (v1x * v2x + v1y * v2y) / (n1 * n2)))
    return math.degrees(math.acos(cos_angle))


def freeze_frame_features(shot, sx, sy):
    """Summarise the shot freeze frame relative to the shot and goal mouth."""
    frame = shot.get("freeze_frame")
    out = {
        "has_freeze_frame": 0,
        "ff_opponents_in_cone": float("nan"),
        "ff_teammates_in_cone": float("nan"),
        "ff_opponents_close": float("nan"),
        "ff_nearest_opponent": float("nan"),
        "ff_gk_distance_to_goal": float("nan"),
        "ff_gk_x": float("nan"),
    }
    if not frame:
        return out
    out["has_freeze_frame"] = 1
    opponents_cone = 0
    teammates_cone = 0
    opponents_close = 0
    nearest_opponent = None
    gk = None
    for player in frame:
        loc = player.get("location")
        if not loc or len(loc) < 2:
            continue
        px, py = float(loc[0]), float(loc[1])
        teammate = bool(player.get("teammate", False))
        if point_in_triangle(px, py, (sx, sy), LEFT_POST, RIGHT_POST):
            if teammate:
                teammates_cone += 1
            else:
                opponents_cone += 1
        if not teammate:
            distance = math.hypot(px - sx, py - sy)
            if distance <= 2.5:
                opponents_close += 1
            if nearest_opponent is None or distance < nearest_opponent:
                nearest_opponent = distance
            position_name = (player.get("position") or {}).get("name", "")
            if position_name == "Goalkeeper":
                gk = (px, py)
    out["ff_opponents_in_cone"] = float(opponents_cone)
    out["ff_teammates_in_cone"] = float(teammates_cone)
    out["ff_opponents_close"] = float(opponents_close)
    out["ff_nearest_opponent"] = (
        float(nearest_opponent) if nearest_opponent is not None else float("nan")
    )
    if gk is not None:
        out["ff_gk_distance_to_goal"] = math.hypot(gk[0] - GOAL_X, gk[1] - GOAL_Y)
        out["ff_gk_x"] = gk[0]
    return out


def get_player_minutes(player, match_end):
    """Sum on-pitch interval durations from StatsBomb lineup positions."""
    total = 0.0
    positions = player.get("positions") or []
    for position in positions:
        start = parse_time(position.get("from"))
        if start is None:
            continue
        end_raw = position.get("to")
        end = match_end if end_raw is None else parse_time(end_raw)
        if end is None:
            continue
        start = max(0.0, min(start, match_end))
        end = max(0.0, min(end, match_end))
        if end > start:
            total += end - start
    return round(min(total, match_end), 2)


def position_group(position_name):
    """Collapse StatsBomb's granular positions into GK / DF / MF / FW."""
    name = (position_name or "").strip()
    if not name:
        return "Unknown"
    if name == "Goalkeeper":
        return "GK"
    if "Back" in name or "Defender" in name:
        return "DF"
    if "Midfield" in name:
        return "MF"
    if "Wing" in name or "Forward" in name or "Striker" in name:
        return "FW"
    return "Other"


def primary_position(player, match_end):
    """Return the position a player occupied for the most minutes in a match."""
    totals = {}
    for position in player.get("positions") or []:
        start = parse_time(position.get("from"))
        if start is None:
            continue
        end_raw = position.get("to")
        end = match_end if end_raw is None else parse_time(end_raw)
        if end is None:
            continue
        duration = max(0.0, min(end, match_end) - max(0.0, min(start, match_end)))
        if duration <= 0:
            continue
        name = (position.get("position") or "Unknown").strip()
        totals[name] = totals.get(name, 0.0) + duration
    if not totals:
        return "Unknown", "Unknown"
    name = max(totals, key=totals.get)
    return name, position_group(name)


def is_complete_pass(pass_data):
    """StatsBomb records no outcome when a pass is completed."""
    outcome = pass_data.get("outcome")
    if outcome is None:
        return True
    return outcome.get("name") == "Complete"


def build(selected_path: Path, events_dir: Path, lineups_dir: Path, out_dir: Path):
    selected = json.loads(selected_path.read_text(encoding="utf-8"))
    match_rows = []
    shot_rows = []
    player_rows = []
    missing_lineup_players = 0
    total_event_players = 0

    for match in selected:
        match_id = str(match["match_id"])
        events = json.loads((events_dir / f"{match_id}.json").read_text(encoding="utf-8"))
        lineups = json.loads(
            (lineups_dir / f"{match_id}.json").read_text(encoding="utf-8")
        )
        scopes = list(match.get("scopes") or [])
        if "overall" not in scopes:
            scopes.append("overall")
        scope_flags = {
            f"scope_{key}": int(key in scopes) for key in SCOPE_KEYS
        }

        # Exclude penalty-shootout periods (period 5) from match duration and stats.
        in_match = [event for event in events if event.get("period", 0) <= 4]
        match_end = max(
            (event.get("minute", 0) + event.get("second", 0) / 60.0 for event in in_match),
            default=90.0,
        )
        has_extra_time = any(event.get("period", 0) >= 3 for event in events)
        has_shootout = any(event.get("period", 0) >= 5 for event in events)

        match_rows.append(
            {
                "match_id": match_id,
                "match_date": match.get("date"),
                "competition": match.get("competition"),
                "season": match.get("season"),
                "season_key": match.get("season_key"),
                "season_type": match.get("season_type"),
                "category": match.get("category"),
                "home_team": match.get("home"),
                "away_team": match.get("away"),
                "scopes": "|".join(scopes),
                **scope_flags,
                "has_extra_time": int(has_extra_time),
                "has_shootout": int(has_shootout),
                "match_end_min": round(match_end, 2),
                "n_events": len(in_match),
                "n_shots": sum(
                    1 for event in in_match if event.get("type", {}).get("name") == "Shot"
                ),
                "n_goals": sum(
                    1
                    for event in in_match
                    if event.get("type", {}).get("name") == "Shot"
                    and (event.get("shot", {}).get("outcome") or {}).get("name") == "Goal"
                ),
            }
        )

        # Lineup metadata and minutes. Only players on the pitch for >0 minutes are
        # included in the player-match table.
        lineup_meta = {}
        player_stats = {}
        for team in lineups:
            team_id = team.get("team_id")
            team_name = team.get("team_name")
            for player in team.get("lineup", []):
                pid = int(player["player_id"])
                minutes = get_player_minutes(player, match_end)
                positions = player.get("positions") or []
                started = any(
                    pos.get("start_reason") == "Starting XI" for pos in positions
                )
                if minutes <= 0:
                    continue
                position, group = primary_position(player, match_end)
                lineup_meta[(match_id, pid)] = {
                    "player_name": player.get("player_name"),
                    "team_id": team_id,
                    "team_name": team_name,
                    "minutes": minutes,
                    "started": int(started),
                    "position": position,
                    "position_group": group,
                }

        # Create zero-filled rows for every player who was on the pitch, even if
        # that player did not record an event in this match.
        for (_, pid), meta in lineup_meta.items():
            player_stats[(match_id, pid)] = {
                "match_id": match_id,
                "player_id": pid,
                "player_name": meta["player_name"],
                "team_id": meta["team_id"],
                "team_name": meta["team_name"],
                "minutes": meta["minutes"],
                "started": meta["started"],
                "position": meta["position"],
                "position_group": meta["position_group"],
                **scope_flags,
                **{name: 0.0 for name in PLAYER_COUNTERS},
            }

        def stats_for(player_id):
            key = (match_id, player_id)
            if key not in player_stats:
                # Rare event player not present with minutes in the lineup file.
                # Skip the event rather than silently assigning 0 minutes.
                return None
            return player_stats[key]

        # Event-id map is used to resolve a shot's key pass to its passer.
        event_by_id = {event.get("id"): event for event in in_match}
        shot_records = []
        for event in in_match:
            if event.get("type", {}).get("name") != "Shot":
                continue
            shot = event.get("shot", {})
            loc = event.get("location") or [None, None]
            x = float(loc[0]) if loc and loc[0] is not None else float("nan")
            y = float(loc[1]) if loc and loc[1] is not None else float("nan")
            shot_type = (shot.get("type") or {}).get("name")
            outcome = (shot.get("outcome") or {}).get("name")
            goal = int(outcome == "Goal")
            penalties = int(shot_type == "Penalty")
            on_target = int(outcome in {"Goal", "Saved", "Saved to Post"})
            xg = float(shot.get("statsbomb_xg", 0.0))
            shooter = event.get("player") or {}
            key_pass = event_by_id.get(shot.get("key_pass_id")) if shot.get("key_pass_id") else None
            key_pass_player = (key_pass or {}).get("player") or {}
            features = freeze_frame_features(shot, x, y)
            shot_records.append(
                {
                    "match_id": match_id,
                    "match_date": match.get("date"),
                    "competition": match.get("competition"),
                    "season": match.get("season"),
                    "season_key": match.get("season_key"),
                    "season_type": match.get("season_type"),
                    "category": match.get("category"),
                    "home_team": match.get("home"),
                    "away_team": match.get("away"),
                    "scopes": "|".join(scopes),
                    **scope_flags,
                    "event_id": event.get("id"),
                    "event_index": event.get("index"),
                    "period": event.get("period"),
                    "minute": event.get("minute"),
                    "second": event.get("second"),
                    "team_id": (event.get("team") or {}).get("id"),
                    "team_name": (event.get("team") or {}).get("name"),
                    "player_id": shooter.get("id"),
                    "player_name": shooter.get("name"),
                    "location_x": x,
                    "location_y": y,
                    "distance": math.hypot(GOAL_X - x, GOAL_Y - y),
                    "angle_deg": shot_angle_degrees(x, y),
                    "abs_y": abs(y - GOAL_Y),
                    "statsbomb_xg": xg,
                    "shot_type": shot_type,
                    "body_part": (shot.get("body_part") or {}).get("name"),
                    "technique": (shot.get("technique") or {}).get("name"),
                    "outcome": outcome,
                    "is_goal": goal,
                    "is_penalty": penalties,
                    "shots_on_target": on_target,
                    "under_pressure": int(bool(event.get("under_pressure"))),
                    "first_time": int(bool(shot.get("first_time"))),
                    "deflected": int(bool(shot.get("deflected"))),
                    "one_on_one": int(bool(shot.get("one_on_one"))),
                    "aerial_won": int(bool(shot.get("aerial_won"))),
                    "open_goal": int(bool(shot.get("open_goal"))),
                    "follows_dribble": int(bool(shot.get("follows_dribble"))),
                    "redirect": int(bool(shot.get("redirect"))),
                    "key_pass_event_id": shot.get("key_pass_id"),
                    "key_pass_player_id": key_pass_player.get("id"),
                    "key_pass_player_name": key_pass_player.get("name"),
                    **features,
                }
            )

            # Shooter's shot/goal/xG totals.
            shooter_stats = stats_for(shooter.get("id")) if shooter.get("id") else None
            if shooter_stats is not None:
                shooter_stats["shots"] += 1
                shooter_stats["goals"] += goal
                shooter_stats["shots_on_target"] += on_target
                shooter_stats["penalties"] += penalties
                shooter_stats["penalty_goals"] += penalties * goal
                shooter_stats["npg"] += (1 - penalties) * goal
                shooter_stats["xg"] += xg
                shooter_stats["npxg"] += (1 - penalties) * xg
            # Passer's key-pass and xA totals.
            if key_pass_player.get("id"):
                passer_stats = stats_for(key_pass_player.get("id"))
                if passer_stats is not None:
                    passer_stats["key_passes"] += 1
                    passer_stats["xa"] += xg

        shot_rows.extend(shot_records)

        # Other actions. Historical matches can have event players missing from the
        # lineup file; report those rather than silently creating 0-minute rows.
        for event in in_match:
            player = event.get("player")
            if not player or player.get("id") is None:
                continue
            total_event_players += 1
            stats = stats_for(player["id"])
            if stats is None:
                missing_lineup_players += 1
                continue
            event_type = (event.get("type") or {}).get("name")
            loc = event.get("location")
            x = float(loc[0]) if loc and loc[0] is not None else None
            y = float(loc[1]) if loc and len(loc) > 1 and loc[1] is not None else None

            if event_type == "Pass":
                pass_data = event.get("pass") or {}
                stats["passes"] += 1
                under_pressure = int(bool(event.get("under_pressure")))
                if under_pressure:
                    stats["passes_under_pressure"] += 1
                if pass_data.get("cross"):
                    stats["crosses"] += 1
                if pass_data.get("switch"):
                    stats["switches"] += 1
                if pass_data.get("through_ball") or (
                    (pass_data.get("technique") or {}).get("name") == "Through Ball"
                ):
                    stats["through_balls"] += 1
                if pass_data.get("shot_assist"):
                    stats["shot_assists"] += 1
                if pass_data.get("cut_back"):
                    stats["cut_backs"] += 1
                completed = is_complete_pass(pass_data)
                if completed:
                    stats["passes_completed"] += 1
                    if under_pressure:
                        stats["passes_completed_under_pressure"] += 1
                    end_loc = pass_data.get("end_location")
                    if end_loc and len(end_loc) > 1:
                        end_x, end_y = float(end_loc[0]), float(end_loc[1])
                        if x is not None and end_x - x >= 10.0:
                            stats["progressive_passes"] += 1
                        if end_x >= 80.0:
                            stats["final_third_passes"] += 1
                        if in_box(end_x, end_y):
                            stats["passes_into_box"] += 1
                if pass_data.get("goal_assist"):
                    stats["assists"] += 1
            elif event_type == "Carry":
                carry_data = event.get("carry") or {}
                stats["carries"] += 1
                if event.get("under_pressure"):
                    stats["carries_under_pressure"] += 1
                end_loc = carry_data.get("end_location")
                if x is not None and end_loc and len(end_loc) > 1:
                    end_x, end_y = float(end_loc[0]), float(end_loc[1])
                    if end_x - x >= 10.0:
                        stats["progressive_carries"] += 1
                    if end_x >= 80.0:
                        stats["carries_final_third"] += 1
                    if in_box(end_x, end_y):
                        stats["carries_into_box"] += 1
            elif event_type == "Dribble":
                stats["dribbles_attempted"] += 1
                outcome = (event.get("dribble", {}).get("outcome") or {}).get("name")
                if outcome == "Complete":
                    stats["dribbles_completed"] += 1
            elif event_type == "Pressure":
                stats["pressures"] += 1
            elif event_type == "Ball Receipt*":
                stats["ball_receipts"] += 1
            elif event_type == "Ball Recovery":
                stats["ball_recoveries"] += 1
            elif event_type == "Dispossessed":
                stats["dispossessed"] += 1
                stats["turnovers"] += 1
            elif event_type == "Miscontrol":
                stats["miscontrols"] += 1
                stats["turnovers"] += 1
            elif event_type == "Duel":
                duel = event.get("duel") or {}
                duel_type = (duel.get("type") or {}).get("name")
                outcome = (duel.get("outcome") or {}).get("name")
                if duel_type == "Tackle":
                    stats["tackles"] += 1
                    if outcome in {"Won", "Success In Play", "Success Out"}:
                        stats["tackles_won"] += 1
                elif duel_type == "Aerial Lost":
                    stats["aerials_lost"] += 1
            elif event_type == "Interception":
                stats["interceptions"] += 1
                outcome = (event.get("interception", {}).get("outcome") or {}).get("name")
                if outcome in {"Won", "Success In Play", "Success Out"}:
                    stats["interceptions_won"] += 1
            elif event_type == "Block":
                stats["blocks"] += 1
            elif event_type == "Clearance":
                stats["clearances"] += 1
                clearance = event.get("clearance") or {}
                if clearance.get("head") or clearance.get("aerial_won"):
                    stats["headed_clearances"] += 1
            elif event_type == "Dribbled Past":
                stats["dribbled_past"] += 1
            elif event_type == "Foul Won":
                stats["fouls_won"] += 1
            elif event_type == "Foul Committed":
                stats["fouls_committed"] += 1
            elif event_type == "Bad Behaviour":
                card = (event.get("bad_behaviour") or {}).get("card") or {}
                card_name = card.get("name")
                if card_name == "Yellow Card":
                    stats["yellow_cards"] += 1
                elif card_name == "Red Card":
                    stats["red_cards"] += 1
            elif event_type == "Goal Keeper":
                goalkeeper = event.get("goalkeeper") or {}
                gk_type = (goalkeeper.get("type") or {}).get("name")
                if gk_type == "Shot Saved":
                    stats["gk_saves"] += 1
                elif gk_type == "Goal Conceded":
                    stats["gk_goals_conceded"] += 1
                elif gk_type == "Collected":
                    stats["gk_claims"] += 1
                elif gk_type == "Punch":
                    stats["gk_punches"] += 1
                elif gk_type == "Keeper Sweeper":
                    stats["gk_sweeper_actions"] += 1
                elif gk_type == "Smother":
                    stats["gk_smothers"] += 1
                elif gk_type == "Shot Faced":
                    stats["gk_shots_faced"] += 1

            if event.get("counterpress"):
                stats["counterpresses"] += 1

            if in_box(x, y):
                stats["box_actions"] += 1

        for (_, pid), stats in player_stats.items():
            team_name = stats["team_name"]
            if team_name == match.get("home"):
                opponent = match.get("away")
            elif team_name == match.get("away"):
                opponent = match.get("home")
            else:
                opponent = None
            stats.update(
                {
                    "match_date": match.get("date"),
                    "competition": match.get("competition"),
                    "season": match.get("season"),
                    "season_key": match.get("season_key"),
                    "season_type": match.get("season_type"),
                    "category": match.get("category"),
                    "home_team": match.get("home"),
                    "away_team": match.get("away"),
                    "scopes": "|".join(scopes),
                    "opponent": opponent,
                }
            )
            player_rows.append(stats)

    out_dir.mkdir(parents=True, exist_ok=True)
    matches_df = pd.DataFrame(match_rows)
    shots_df = pd.DataFrame(shot_rows)
    players_df = pd.DataFrame(player_rows)

    # Stable ordering and readable numeric formatting.
    matches_df = matches_df.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    shots_df = shots_df.sort_values(
        ["match_date", "match_id", "event_index"]
    ).reset_index(drop=True)
    players_df = players_df.sort_values(
        ["match_date", "match_id", "team_name", "player_name"]
    ).reset_index(drop=True)

    matches_df.to_csv(out_dir / "matches.csv", index=False)
    shots_df.to_csv(out_dir / "shots.csv", index=False)
    players_df.to_csv(out_dir / "player_match_stats.csv", index=False)

    print(f"matches: {len(matches_df)}")
    print(f"shots: {len(shots_df)}; goals: {int(shots_df['is_goal'].sum())}")
    print(f"player-match rows (minutes > 0): {len(players_df)}")
    print(f"missing-lineup event rows skipped: {missing_lineup_players}")
    print(f"event rows with player: {total_event_players}")
    print(f"extra-time matches: {int(matches_df['has_extra_time'].sum())}")
    print(f"shootout matches: {int(matches_df['has_shootout'].sum())}")


# Counters tracked for every player-match row.
PLAYER_COUNTERS = [
    "passes",
    "passes_completed",
    "passes_under_pressure",
    "passes_completed_under_pressure",
    "progressive_passes",
    "final_third_passes",
    "passes_into_box",
    "crosses",
    "switches",
    "through_balls",
    "shot_assists",
    "cut_backs",
    "assists",
    "carries",
    "carries_under_pressure",
    "progressive_carries",
    "carries_final_third",
    "carries_into_box",
    "dribbles_attempted",
    "dribbles_completed",
    "shots",
    "goals",
    "shots_on_target",
    "penalties",
    "penalty_goals",
    "npg",
    "xg",
    "npxg",
    "key_passes",
    "xa",
    "box_actions",
    "turnovers",
    "dispossessed",
    "miscontrols",
    "pressures",
    "counterpresses",
    "ball_recoveries",
    "ball_receipts",
    "fouls_won",
    "fouls_committed",
    "tackles",
    "tackles_won",
    "aerials_lost",
    "interceptions",
    "interceptions_won",
    "blocks",
    "clearances",
    "headed_clearances",
    "dribbled_past",
    "yellow_cards",
    "red_cards",
    "gk_saves",
    "gk_goals_conceded",
    "gk_claims",
    "gk_punches",
    "gk_sweeper_actions",
    "gk_smothers",
    "gk_shots_faced",
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selected", type=Path, default=Path("data/model/selected_matches.json"))
    parser.add_argument("--events-dir", type=Path, default=Path("data/model/raw/events"))
    parser.add_argument("--lineups-dir", type=Path, default=Path("data/model/raw/lineups"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/model/processed"))
    args = parser.parse_args()
    build(args.selected, args.events_dir, args.lineups_dir, args.out_dir)


if __name__ == "__main__":
    main()
