#!/usr/bin/env python3
"""Build Messi/Ronaldo performance against league-top-four opposition.

Outputs:
* La Liga 2014/15-2017/18, Understat shot-level G/A/xG/xA, split by
  opponent tier (all opponents vs that season's final top four).
* StatsBomb 2015/16 La Liga advanced player-match data for the same split.
* UCL 2016/17-2017/18 goals/assists against top-four domestic-league teams
  (the only UCL seasons with a local per-player goal/assist event table).
* A Chinese figure and the CSV files consumed by ``validate.py``.

The script is deliberately explicit about what the source data cannot support:
UCL 2014/15-2015/16 has no local per-match player goals/assists, and UCL has no
per-player xG/xA in the available public source. Missing values are left blank,
never filled with zero.
"""
from __future__ import annotations

import io
import sys
import unicodedata
import zipfile
from functools import lru_cache
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False

UNDERSTAT_DIR = ROOT / "data/understat_kaggle/understats"
UNDERSTAT_LEAGUES = ["EPL", "La_Liga", "Bundesliga", "Serie_A", "Ligue_1"]
PLAYER_MATCH = ROOT / "data/processed/player_match_stats.csv"
MATCHES = ROOT / "data/processed/matches.csv"
CONTINUOUS_SEASONS = ROOT / "data/processed/continuous_player_seasons.csv"
UCL_ZIP = ROOT / "data/kaggle_datasets/cbxkgl__uefa-champions-league-2016-2022-data.zip"
OUT_LALIGA_SEASONS = ROOT / "data/processed/strong_opponents_laliga_seasons.csv"
OUT_LALIGA_WINDOWS = ROOT / "data/processed/strong_opponents_laliga_windows.csv"
OUT_ADVANCED = ROOT / "data/processed/strong_opponents_laliga_advanced_2015_16.csv"
OUT_MATCHES = ROOT / "data/processed/strong_opponents_laliga_matches_2015_16.csv"
OUT_UCL_SEASONS = ROOT / "data/processed/strong_opponents_ucl_seasons.csv"
OUT_UCL_WINDOWS = ROOT / "data/processed/strong_opponents_ucl_windows.csv"
FIG = ROOT / "figures/strong_opponents.png"

LALIGA_SEASONS = [2014, 2015, 2016, 2017]
UCL_STRONG_SEASONS = ["2016-2017", "2017-2018"]
PLAYERS = {
    "Lionel Messi": {
        "zh": "梅西",
        "sb_id": 5503,
        "ucl_id": "ply740",
        "team_laliga": "Barcelona",
        "team_ucl": "FC Barcelona",
    },
    "Cristiano Ronaldo": {
        "zh": "C罗",
        "sb_id": 5207,
        "ucl_id": "ply699",
        "team_laliga": "Real Madrid",
        "team_ucl": "Real Madrid",
    },
}
# Understat domestic team name -> UCL data team name.
UCL_TEAM_MAP = {
    "Chelsea": "Chelsea FC",
    "Tottenham": "Tottenham Hotspur",
    "Manchester City": "Manchester City",
    "Liverpool": "Liverpool FC",
    "Manchester United": "Manchester United",
    "Real Madrid": "Real Madrid",
    "Barcelona": "FC Barcelona",
    "Atletico Madrid": "Atlético Madrid",
    "Sevilla": "Sevilla FC",
    "Valencia": "Valencia",
    "Bayern Munich": "Bayern München",
    "RasenBallsport Leipzig": "RB Leipzig",
    "Borussia Dortmund": "Borussia Dortmund",
    "Hoffenheim": "1899 Hoffenheim",
    "Schalke 04": "FC Schalke 04",
    "Juventus": "Juventus",
    "Roma": "AS Roma",
    "Napoli": "SSC Napoli",
    "Atalanta": "Atalanta",
    "Lazio": "Lazio",
    "Monaco": "AS Monaco",
    "Paris Saint Germain": "Paris Saint-Germain",
    "Nice": "OGC Nice",
    "Lyon": "Olympique Lyon",
    "Marseille": "Olympique Marseille",
}
LALIGA_FIELDS = [
    "player", "player_zh", "competition", "competition_zh", "season", "season_order",
    "team", "opponent_tier", "opponent_tier_zh", "tier_definition", "top4_teams",
    "team_matches_vs_tier", "matches_with_shot_or_assist", "shots", "goals", "xg",
    "assists", "xa", "goals_minus_xg", "goals_per_xg", "goals_minus_xg_per_xg",
    "assists_minus_xa", "assists_per_xa", "assists_minus_xa_per_xa",
    "xg_per_shot", "goals_per_shot", "share_of_team_matches_pct",
    "share_of_goals_pct", "share_of_xg_pct", "share_of_shots_pct",
    "share_of_assists_pct", "share_of_xa_pct",
    "share_of_matches_with_shot_or_assist_pct", "source", "notes",
]
ADVANCED_FIELDS = [
    "player", "player_zh", "competition", "competition_zh", "season", "season_order",
    "team", "opponent_tier", "opponent_tier_zh", "tier_definition", "top4_teams",
    "team_matches_vs_tier", "matches", "starts", "minutes", "goals", "assists",
    "xg", "xa", "shots", "shots_on_target", "npg", "npxg", "progressive_passes",
    "progressive_carries", "key_passes", "passes", "passes_completed",
    "final_third_passes", "passes_into_box", "dribbles_completed",
    "dribbles_attempted", "carries_final_third", "carries_into_box",
    "ball_receipts", "turnovers", "tackles", "interceptions",
    "pass_success_pct", "dribble_success_pct", "goals_per90", "assists_per90",
    "xg_per90", "xa_per90", "progressive_passes_per90",
    "progressive_carries_per90", "key_passes_per90", "dribbles_per90",
    "goals_minus_xg", "goals_per_xg", "goals_minus_xg_per_xg",
    "assists_minus_xa", "assists_per_xa", "assists_minus_xa_per_xa",
    "share_of_team_matches_pct", "share_of_matches_pct", "share_of_minutes_pct",
    "share_of_goals_pct", "share_of_xg_pct", "share_of_assists_pct",
    "share_of_xa_pct", "share_of_shots_pct", "share_of_progressive_passes_pct",
    "share_of_progressive_carries_pct", "share_of_dribbles_completed_pct",
    "source", "notes",
]
UCL_FIELDS = [
    "player", "player_zh", "competition", "competition_zh", "season", "season_order",
    "team", "opponent_tier", "opponent_tier_zh", "tier_definition", "top4_teams",
    "team_matches_vs_tier", "matches", "minutes", "goals", "assists",
    "matches_with_goal_or_assist", "goals_minus_xg", "goals_per_xg",
    "goals_minus_xg_per_xg", "assists_minus_xa", "assists_per_xa",
    "assists_minus_xa_per_xa", "xg", "xa", "share_of_team_matches_pct",
    "share_of_goals_pct", "share_of_assists_pct",
    "share_of_matches_with_goal_or_assist_pct", "source", "notes",
]


def norm(value):
    text = str(value).replace("\u00a0", " ").strip()
    return "".join(
        c for c in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(c)
    ).casefold()


def num(value):
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return np.nan
    if isinstance(value, str):
        value = value.strip().replace(",", ".")
        if value in {"", "-", "—", "N/A", "nan"}:
            return np.nan
    try:
        return float(value)
    except (TypeError, ValueError):
        return np.nan


def ratio(numerator, denominator):
    numerator = num(numerator)
    denominator = num(denominator)
    if np.isnan(numerator) or np.isnan(denominator) or denominator <= 0:
        return np.nan
    return numerator / denominator


def pct(numerator, denominator):
    value = ratio(numerator, denominator)
    return np.nan if np.isnan(value) else 100.0 * value


def per90(value, minutes):
    value = num(value)
    minutes = num(minutes)
    if np.isnan(value) or np.isnan(minutes) or minutes <= 0:
        return np.nan
    return 90.0 * value / minutes


def season_label(year):
    return f"{year}/{str(year + 1)[-2:]}"


@lru_cache(maxsize=None)
def read_understat(league, filename):
    return pd.read_csv(
        UNDERSTAT_DIR / league / filename, sep=None, engine="python"
    )


def top4_in_league(league, season):
    matches = read_understat(league, "match_info.csv")
    table = matches[matches["season"] == season]
    standings = []
    teams = sorted(set(table["team_h"]).union(set(table["team_a"])))
    for team in teams:
        team_matches = table[
            (table["team_h"] == team) | (table["team_a"] == team)
        ]
        points = goals_for = goals_against = 0
        for row in team_matches.itertuples(index=False):
            if row.team_h == team:
                goals_for += row.h_goals
                goals_against += row.a_goals
            else:
                goals_for += row.a_goals
                goals_against += row.h_goals
            if row.h_goals == row.a_goals:
                points += 1
            elif (
                (row.h_goals > row.a_goals and row.team_h == team)
                or (row.a_goals > row.h_goals and row.team_a == team)
            ):
                points += 3
        standings.append(
            (points, goals_for - goals_against, goals_for, team)
        )
    standings.sort(key=lambda row: (-row[0], -row[1], -row[2], row[3]))
    return [row[3] for row in standings[:4]]


@lru_cache(maxsize=None)
def laliga_top4(season):
    return tuple(top4_in_league("La_Liga", season))


@lru_cache(maxsize=None)
def ucl_top4(season):
    result = set()
    for league in UNDERSTAT_LEAGUES:
        for team in top4_in_league(league, season):
            result.add(UCL_TEAM_MAP.get(team, team))
    return tuple(sorted(result))


def set_shares(rows, keys, metrics):
    """Add top4/all share columns in-place; all rows are 100% for available metrics."""
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[k] for k in keys), []).append(row)
    for group in groups.values():
        all_row = next((r for r in group if r["opponent_tier"] == "all"), None)
        top4_row = next((r for r in group if r["opponent_tier"] == "top4"), None)
        for metric in metrics:
            if all_row is not None and pd.notna(all_row.get(metric)):
                all_row[f"share_of_{metric}_pct"] = 100.0
            else:
                all_row[f"share_of_{metric}_pct"] = np.nan
            if (
                all_row is not None
                and top4_row is not None
                and pd.notna(all_row.get(metric))
                and pd.notna(top4_row.get(metric))
                and num(all_row[metric]) > 0
            ):
                top4_row[f"share_of_{metric}_pct"] = pct(
                    top4_row[metric], all_row[metric]
                )
            else:
                if top4_row is not None:
                    top4_row[f"share_of_{metric}_pct"] = np.nan
    return rows


def build_laliga_seasons():
    shots = read_understat("La_Liga", "shot_data.csv")
    info = read_understat("La_Liga", "match_info.csv")
    rows = []
    for order, year in enumerate(LALIGA_SEASONS, start=1):
        top4 = laliga_top4(year)
        top4_norm = {norm(team) for team in top4}
        season_shots = shots[shots["season"] == year].copy()
        for player, cfg in PLAYERS.items():
            team = cfg["team_laliga"]
            season_shots["opponent_tmp"] = np.where(
                season_shots["h_team"].eq(team),
                season_shots["a_team"],
                season_shots["h_team"],
            )
            in_team_match = (
                season_shots["h_team"].eq(team) | season_shots["a_team"].eq(team)
            )
            season_team = season_shots[in_team_match]
            team_matches = info[
                (info["season"] == year)
                & ((info["team_h"] == team) | (info["team_a"] == team))
            ]
            for tier in ("all", "top4"):
                selected = season_team
                if tier == "top4":
                    selected = season_team[
                        season_team["opponent_tmp"].map(norm).isin(top4_norm)
                    ]
                scorer = selected[selected["player"] == player]
                assists = selected[
                    (selected["result"] == "Goal")
                    & (selected["player_assisted"] == player)
                ]
                involved = selected[
                    (selected["player"] == player)
                    | (selected["player_assisted"] == player)
                ]
                goals = int((scorer["result"] == "Goal").sum())
                xg = num(scorer["xG"].sum())
                xa = num(
                    selected.loc[
                        selected["player_assisted"] == player, "xG"
                    ].sum()
                )
                row = {
                    "player": player,
                    "player_zh": cfg["zh"],
                    "competition": "La Liga",
                    "competition_zh": "西甲",
                    "season": season_label(year),
                    "season_order": order,
                    "team": team,
                    "opponent_tier": tier,
                    "opponent_tier_zh": "联赛前四" if tier == "top4" else "全部对手",
                    "tier_definition": (
                        "对手为该赛季西甲最终前四"
                        if tier == "top4"
                        else "该赛季西甲全部对手"
                    ),
                    "top4_teams": (
                        "; ".join(top4)
                        if tier == "top4"
                        else "所有对手"
                    ),
                    "team_matches_vs_tier": (
                        int(
                            pd.Series(
                                np.where(
                                    team_matches["team_h"].eq(team),
                                    team_matches["team_a"],
                                    team_matches["team_h"],
                                ),
                                index=team_matches.index,
                            ).map(norm).isin(top4_norm).sum()
                        )
                        if tier == "top4"
                        else len(team_matches)
                    ),
                    "matches_with_shot_or_assist": int(
                        involved["match_id"].nunique()
                    ),
                    "shots": int(len(scorer)),
                    "goals": goals,
                    "xg": xg,
                    "assists": int(len(assists)),
                    "xa": xa,
                    "goals_minus_xg": goals - xg,
                    "goals_per_xg": ratio(goals, xg),
                    "goals_minus_xg_per_xg": ratio(goals - xg, xg),
                    "assists_minus_xa": int(len(assists)) - xa,
                    "assists_per_xa": ratio(len(assists), xa),
                    "assists_minus_xa_per_xa": ratio(
                        len(assists) - xa, xa
                    ),
                    "xg_per_shot": ratio(xg, len(scorer)),
                    "goals_per_shot": ratio(goals, len(scorer)),
                    "source": "Understat 射门/助攻明细（按对手分层汇总）",
                    "notes": (
                        "G/A/xG/xA/射门来自 Understat 射门级数据；"
                        "matches_with_shot_or_assist 只统计有射门或助攻的场次，"
                        "不是总出场；射门表没有逐场分钟"
                    ),
                }
                for metric in [
                    "team_matches_vs_tier", "matches_with_shot_or_assist", "shots",
                    "goals", "xg", "assists", "xa",
                ]:
                    row.setdefault(f"share_of_{metric}_pct", np.nan)
                rows.append(row)
    set_shares(
        rows,
        ["player", "season"],
        ["team_matches_vs_tier", "matches_with_shot_or_assist", "shots",
         "goals", "xg", "assists", "xa"],
    )
    return rows


def build_laliga_windows(season_rows):
    metrics = [
        "team_matches_vs_tier", "matches_with_shot_or_assist", "shots",
        "goals", "xg", "assists", "xa",
    ]
    rows = []
    for player, cfg in PLAYERS.items():
        for tier in ("all", "top4"):
            selected = [
                row for row in season_rows
                if row["player"] == player and row["opponent_tier"] == tier
            ]
            values = {
                metric: float(np.nansum([row[metric] for row in selected]))
                for metric in metrics
            }
            goals = int(values["goals"])
            assists = int(values["assists"])
            xg = values["xg"]
            xa = values["xa"]
            row = {
                "player": player,
                "player_zh": cfg["zh"],
                "competition": "La Liga",
                "competition_zh": "西甲",
                "season": "2014/15–2017/18",
                "season_order": 1,
                "team": cfg["team_laliga"],
                "opponent_tier": tier,
                "opponent_tier_zh": "联赛前四" if tier == "top4" else "全部对手",
                "tier_definition": (
                    "对手为对应赛季西甲最终前四（逐季判定后合计）"
                    if tier == "top4"
                    else "对应四个赛季的全部西甲对手"
                ),
                "top4_teams": (
                    "各赛季最终前四，按赛季逐季判定"
                    if tier == "top4"
                    else "所有对手"
                ),
                **{metric: values[metric] for metric in metrics},
                "shots": int(values["shots"]),
                "goals": goals,
                "xg": xg,
                "assists": assists,
                "xa": xa,
                "goals_minus_xg": goals - xg,
                "goals_per_xg": ratio(goals, xg),
                "goals_minus_xg_per_xg": ratio(goals - xg, xg),
                "assists_minus_xa": assists - xa,
                "assists_per_xa": ratio(assists, xa),
                "assists_minus_xa_per_xa": ratio(assists - xa, xa),
                "xg_per_shot": ratio(xg, values["shots"]),
                "goals_per_shot": ratio(goals, values["shots"]),
                "source": "Understat 射门/助攻明细（4季窗口）",
                "notes": (
                    "4个连续赛季窗口；强队为每个赛季各自的最终前四；"
                    "场次为有射门或助攻的场次，不是总出场"
                ),
            }
            for metric in metrics:
                row.setdefault(f"share_of_{metric}_pct", np.nan)
            rows.append(row)
    set_shares(rows, ["player", "competition"], metrics)
    return rows


def build_statsbomb():
    player_match = pd.read_csv(PLAYER_MATCH, low_memory=False)
    matches = pd.read_csv(MATCHES, low_memory=False)
    top4 = laliga_top4(2015)
    top4_norm = {norm(team) for team in top4}
    base = player_match[
        player_match["scope_laliga_2015_16"].eq(1)
        & player_match["player_id"].isin([cfg["sb_id"] for cfg in PLAYERS.values()])
    ].copy()
    base["opponent_norm"] = base["opponent"].map(norm)
    rows = []
    match_rows = []
    for player, cfg in PLAYERS.items():
        player_rows = base[base["player_id"] == cfg["sb_id"]].copy()
        team_matches = matches[matches["scope_laliga_2015_16"].eq(1)].copy()
        team_matches["opponent_tmp"] = np.where(
            team_matches["home_team"].eq(cfg["team_laliga"]),
            team_matches["away_team"],
            team_matches["home_team"],
        )
        team_matches = team_matches[
            team_matches["home_team"].eq(cfg["team_laliga"])
            | team_matches["away_team"].eq(cfg["team_laliga"])
        ]
        for tier in ("all", "top4"):
            selected = player_rows
            if tier == "top4":
                selected = player_rows[player_rows["opponent_norm"].isin(top4_norm)]
            sums = {
                metric: num(selected[metric].sum())
                for metric in [
                    "goals", "assists", "xg", "xa", "shots", "shots_on_target",
                    "npg", "npxg", "progressive_passes", "progressive_carries",
                    "key_passes", "passes", "passes_completed", "final_third_passes",
                    "passes_into_box", "dribbles_completed", "dribbles_attempted",
                    "carries_final_third", "carries_into_box", "ball_receipts",
                    "turnovers", "tackles", "interceptions",
                ]
            }
            minutes = num(selected["minutes"].sum())
            matches_count = int(len(selected))
            goals = int(sums["goals"])
            assists = int(sums["assists"])
            row = {
                "player": player,
                "player_zh": cfg["zh"],
                "competition": "La Liga",
                "competition_zh": "西甲",
                "season": "2015/16",
                "season_order": 2,
                "team": cfg["team_laliga"],
                "opponent_tier": tier,
                "opponent_tier_zh": "联赛前四" if tier == "top4" else "全部对手",
                "tier_definition": (
                    "对手为2015/16西甲最终前四"
                    if tier == "top4"
                    else "2015/16西甲全部对手"
                ),
                "top4_teams": "; ".join(top4) if tier == "top4" else "所有对手",
                "team_matches_vs_tier": (
                    int(
                        team_matches["opponent_tmp"].map(norm).isin(top4_norm).sum()
                    )
                    if tier == "top4"
                    else len(team_matches)
                ),
                "matches": matches_count,
                "starts": num(selected["started"].sum()),
                "minutes": minutes,
                "goals": goals,
                "assists": assists,
                "xg": sums["xg"],
                "xa": sums["xa"],
                "shots": int(sums["shots"]),
                "shots_on_target": int(sums["shots_on_target"]),
                "npg": sums["npg"],
                "npxg": sums["npxg"],
                "progressive_passes": sums["progressive_passes"],
                "progressive_carries": sums["progressive_carries"],
                "key_passes": sums["key_passes"],
                "passes": sums["passes"],
                "passes_completed": sums["passes_completed"],
                "final_third_passes": sums["final_third_passes"],
                "passes_into_box": sums["passes_into_box"],
                "dribbles_completed": sums["dribbles_completed"],
                "dribbles_attempted": sums["dribbles_attempted"],
                "carries_final_third": sums["carries_final_third"],
                "carries_into_box": sums["carries_into_box"],
                "ball_receipts": sums["ball_receipts"],
                "turnovers": sums["turnovers"],
                "tackles": sums["tackles"],
                "interceptions": sums["interceptions"],
                "pass_success_pct": pct(
                    sums["passes_completed"], sums["passes"]
                ),
                "dribble_success_pct": pct(
                    sums["dribbles_completed"], sums["dribbles_attempted"]
                ),
                "goals_per90": per90(goals, minutes),
                "assists_per90": per90(assists, minutes),
                "xg_per90": per90(sums["xg"], minutes),
                "xa_per90": per90(sums["xa"], minutes),
                "progressive_passes_per90": per90(
                    sums["progressive_passes"], minutes
                ),
                "progressive_carries_per90": per90(
                    sums["progressive_carries"], minutes
                ),
                "key_passes_per90": per90(sums["key_passes"], minutes),
                "dribbles_per90": per90(sums["dribbles_completed"], minutes),
                "goals_minus_xg": goals - sums["xg"],
                "goals_per_xg": ratio(goals, sums["xg"]),
                "goals_minus_xg_per_xg": ratio(goals - sums["xg"], sums["xg"]),
                "assists_minus_xa": assists - sums["xa"],
                "assists_per_xa": ratio(assists, sums["xa"]),
                "assists_minus_xa_per_xa": ratio(assists - sums["xa"], sums["xa"]),
                "source": "StatsBomb 2015/16 西甲逐场事件聚合",
                "notes": (
                    "StatsBomb 2015/16 西甲；对手为当季最终前四；"
                    "对阵前四的场次有逐场事件与分钟；"
                    "StatsBomb 该赛季两人的可用行数分别为梅西33、C罗36"
                ),
            }
            for metric in [
                "team_matches_vs_tier", "matches", "minutes", "goals", "xg",
                "assists", "xa", "shots", "progressive_passes",
                "progressive_carries", "dribbles_completed",
            ]:
                row.setdefault(f"share_of_{metric}_pct", np.nan)
            rows.append(row)
        top4_matches = player_rows[player_rows["opponent_norm"].isin(top4_norm)]
        for _, record in top4_matches.iterrows():
            match_rows.append({
                "match_id": record["match_id"],
                "match_date": record["match_date"],
                "competition": "La Liga",
                "competition_zh": "西甲",
                "season": "2015/16",
                "player": player,
                "player_zh": cfg["zh"],
                "team": record["team_name"],
                "opponent": record["opponent"],
                "opponent_tier": "top4",
                "opponent_tier_zh": "联赛前四",
                "home_away": (
                    "主" if record["team_name"] == record["home_team"] else "客"
                ),
                "minutes": num(record["minutes"]),
                "started": num(record["started"]),
                "goals": num(record["goals"]),
                "assists": num(record["assists"]),
                "xg": num(record["xg"]),
                "npxg": num(record["npxg"]),
                "xa": num(record["xa"]),
                "shots": num(record["shots"]),
                "shots_on_target": num(record["shots_on_target"]),
                "key_passes": num(record["key_passes"]),
                "progressive_passes": num(record["progressive_passes"]),
                "progressive_carries": num(record["progressive_carries"]),
                "dribbles_completed": num(record["dribbles_completed"]),
                "dribbles_attempted": num(record["dribbles_attempted"]),
                "passes": num(record["passes"]),
                "passes_completed": num(record["passes_completed"]),
                "final_third_passes": num(record["final_third_passes"]),
                "passes_into_box": num(record["passes_into_box"]),
                "carries_final_third": num(record["carries_final_third"]),
                "carries_into_box": num(record["carries_into_box"]),
                "ball_receipts": num(record["ball_receipts"]),
                "turnovers": num(record["turnovers"]),
                "tackles": num(record["tackles"]),
                "interceptions": num(record["interceptions"]),
            })
    set_shares(
        rows,
        ["player", "season"],
        ["team_matches_vs_tier", "matches", "minutes", "goals", "xg", "assists",
         "xa", "shots", "progressive_passes", "progressive_carries",
         "dribbles_completed"],
    )
    return rows, match_rows


def read_ucl():
    with zipfile.ZipFile(UCL_ZIP) as archive:
        xlsx_name = next(
            name for name in archive.namelist() if name.endswith(".xlsx")
        )
        with archive.open(xlsx_name) as handle:
            workbook = pd.ExcelFile(io.BytesIO(handle.read()))
            matches = pd.read_excel(workbook, sheet_name="matches")
            goals = pd.read_excel(workbook, sheet_name="goals")
    return matches, goals


def build_ucl():
    continuous = pd.read_csv(CONTINUOUS_SEASONS, low_memory=False)
    ucl_matches, ucl_goals = read_ucl()
    rows = []
    for player, cfg in PLAYERS.items():
        for order, year in enumerate(LALIGA_SEASONS, start=1):
            season = season_label(year)
            ucl_season = f"{year}-{year + 1}"
            cont = continuous[
                continuous["player"].eq(player)
                & continuous["competition"].eq("UEFA Champions League")
                & continuous["season"].eq(season)
            ]
            if len(cont) != 1:
                raise ValueError(f"missing continuous UCL row for {player} {season}")
            cont = cont.iloc[0]
            has_events = ucl_season in UCL_STRONG_SEASONS
            top4 = ucl_top4(year) if has_events else tuple()
            top4_norm = {norm(team) for team in top4}
            matches = ucl_matches[ucl_matches["SEASON"] == ucl_season]
            team_matches = matches[
                matches["HOME_TEAM"].eq(cfg["team_ucl"])
                | matches["AWAY_TEAM"].eq(cfg["team_ucl"])
            ].copy()
            team_matches["opponent_tmp"] = np.where(
                team_matches["HOME_TEAM"].eq(cfg["team_ucl"]),
                team_matches["AWAY_TEAM"],
                team_matches["HOME_TEAM"],
            )
            strong_team_matches = int(
                team_matches["opponent_tmp"].map(norm).isin(top4_norm).sum()
            ) if has_events else np.nan
            match_lookup = matches.set_index("MATCH_ID")
            player_goal_rows = pd.DataFrame()
            player_assist_rows = pd.DataFrame()
            if has_events:
                season_goals = ucl_goals[
                    ucl_goals["MATCH_ID"].isin(matches["MATCH_ID"])
                ].copy()
                player_goal_rows = season_goals[
                    season_goals["PID"] == cfg["ucl_id"]
                ].copy()
                player_assist_rows = season_goals[
                    season_goals["ASSIST"] == cfg["ucl_id"]
                ].copy()
                for frame in (player_goal_rows, player_assist_rows):
                    frame["opponent"] = frame["MATCH_ID"].map(
                        lambda match_id: (
                            match_lookup.loc[match_id, "AWAY_TEAM"]
                            if match_lookup.loc[match_id, "HOME_TEAM"]
                            == cfg["team_ucl"]
                            else match_lookup.loc[match_id, "HOME_TEAM"]
                        )
                        if cfg["team_ucl"] in {
                            match_lookup.loc[match_id, "HOME_TEAM"],
                            match_lookup.loc[match_id, "AWAY_TEAM"],
                        } else np.nan
                    )
                    frame["opponent_norm"] = frame["opponent"].map(norm)
            strong_goals = (
                int(player_goal_rows["opponent_norm"].isin(top4_norm).sum())
                if has_events else np.nan
            )
            strong_assists = (
                int(player_assist_rows["opponent_norm"].isin(top4_norm).sum())
                if has_events else np.nan
            )
            all_goal_involvement = set()
            strong_goal_involvement = set()
            if has_events:
                all_goal_involvement = set(player_goal_rows["MATCH_ID"]).union(
                    set(player_assist_rows["MATCH_ID"])
                )
                strong_goal_involvement = set(
                    player_goal_rows.loc[
                        player_goal_rows["opponent_norm"].isin(top4_norm), "MATCH_ID"
                    ]
                ).union(
                    set(
                        player_assist_rows.loc[
                            player_assist_rows["opponent_norm"].isin(top4_norm),
                            "MATCH_ID",
                        ]
                    )
                )
            for tier in ("all", "top4"):
                row = {
                    "player": player,
                    "player_zh": cfg["zh"],
                    "competition": "UEFA Champions League",
                    "competition_zh": "欧冠",
                    "season": season,
                    "season_order": order,
                    "team": cfg["team_ucl"],
                    "opponent_tier": tier,
                    "opponent_tier_zh": "联赛前四" if tier == "top4" else "全部对手",
                    "tier_definition": (
                        "对手当赛季在五大联赛最终排名前四"
                        if tier == "top4"
                        else "该赛季欧冠全部对手"
                    ),
                    "top4_teams": (
                        "; ".join(top4) if tier == "top4" else "所有对手"
                    ),
                    "team_matches_vs_tier": (
                        strong_team_matches if tier == "top4" else (
                            len(team_matches) if has_events else np.nan
                        )
                    ),
                    "matches": num(cont["matches"]) if tier == "all" else np.nan,
                    "minutes": num(cont["minutes"]) if tier == "all" else np.nan,
                    "goals": (
                        int(cont["goals"]) if tier == "all" else strong_goals
                    ),
                    "assists": (
                        int(cont["assists"]) if tier == "all" else strong_assists
                    ),
                    "matches_with_goal_or_assist": (
                        len(all_goal_involvement) if tier == "all" and has_events
                        else len(strong_goal_involvement) if tier == "top4" and has_events
                        else np.nan
                    ),
                    "goals_minus_xg": np.nan,
                    "goals_per_xg": np.nan,
                    "goals_minus_xg_per_xg": np.nan,
                    "assists_minus_xa": np.nan,
                    "assists_per_xa": np.nan,
                    "assists_minus_xa_per_xa": np.nan,
                    "xg": np.nan,
                    "xa": np.nan,
                    "source": (
                        "UCL goals 2016/17–2017/18 Excel；全赛事 G/A 取 continuous_player_seasons.csv（Sofascore）"
                        if has_events else
                        "continuous_player_seasons.csv（Sofascore）；该赛季无逐场进球/助攻明细"
                    ),
                    "notes": (
                        "强队为对手所在联赛当赛季最终前四；"
                        "matches_with_goal_or_assist 只统计有进球或助攻的场次；"
                        "无逐场阵容，因此强队行没有 matches/minutes；无逐球员 xG/xA"
                        if has_events else
                        "2014/15–2015/16 没有本地逐场球员进球/助攻事件表，"
                        "无法按强队分层；保留该赛季全赛事 G/A，强队行留空"
                    ),
                }
                for metric in [
                    "team_matches_vs_tier", "goals", "assists",
                    "matches_with_goal_or_assist",
                ]:
                    row.setdefault(f"share_of_{metric}_pct", np.nan)
                rows.append(row)
    metric_names = [
        "team_matches_vs_tier", "goals", "assists",
        "matches_with_goal_or_assist",
    ]
    set_shares(rows, ["player", "season"], metric_names)

    windows = []
    for player, cfg in PLAYERS.items():
        for tier in ("all", "top4"):
            selected = [
                row for row in rows
                if row["player"] == player
                and row["opponent_tier"] == tier
                and row["season"] in {"2016/17", "2017/18"}
            ]
            if len(selected) != 2:
                raise ValueError("UCL strong window requires two seasons")
            goals = (
                int(np.nansum([row["goals"] for row in selected]))
            )
            assists = int(np.nansum([row["assists"] for row in selected]))
            row = {
                "player": player,
                "player_zh": cfg["zh"],
                "competition": "UEFA Champions League",
                "competition_zh": "欧冠",
                "season": "2016/17–2017/18",
                "season_order": 1,
                "team": cfg["team_ucl"],
                "opponent_tier": tier,
                "opponent_tier_zh": "联赛前四" if tier == "top4" else "全部对手",
                "tier_definition": (
                    "对手为该赛季所属联赛最终前四（逐季判定）"
                    if tier == "top4"
                    else "2016/17–2017/18欧冠全部对手"
                ),
                "top4_teams": (
                    "2016/17与2017/18五大联赛各赛季最终前四"
                    if tier == "top4"
                    else "所有对手"
                ),
                "team_matches_vs_tier": float(
                    np.nansum([row["team_matches_vs_tier"] for row in selected])
                ),
                "matches": (
                    float(np.nansum([row["matches"] for row in selected]))
                    if tier == "all" else np.nan
                ),
                "minutes": (
                    float(np.nansum([row["minutes"] for row in selected]))
                    if tier == "all" else np.nan
                ),
                "goals": goals,
                "assists": assists,
                "matches_with_goal_or_assist": int(
                    np.nansum([
                        row["matches_with_goal_or_assist"] for row in selected
                    ])
                ),
                "goals_minus_xg": np.nan,
                "goals_per_xg": np.nan,
                "goals_minus_xg_per_xg": np.nan,
                "assists_minus_xa": np.nan,
                "assists_per_xa": np.nan,
                "assists_minus_xa_per_xa": np.nan,
                "xg": np.nan,
                "xa": np.nan,
                "source": "UCL goals 2016/17–2017/18 Excel；全赛事 G/A 取 continuous_player_seasons.csv",
                "notes": (
                    "强队数据只有2016/17–2017/18两季；"
                    "UCL逐球员无xG/xA；强队行无出场/分钟，"
                    "matches_with_goal_or_assist只统计有进球或助攻的场次"
                ),
            }
            for metric in metric_names:
                row.setdefault(f"share_of_{metric}_pct", np.nan)
            windows.append(row)
    set_shares(windows, ["player", "competition"], metric_names)
    return rows, windows


def plot_strong(laliga_windows, ucl_windows):
    players = list(PLAYERS)
    labels = [PLAYERS[p]["zh"] for p in players]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.8))
    positions = np.arange(len(players))
    width = 0.34
    for ax, metric, title in [
        (axes[0], "goals_per_xg", "西甲4季：G/xG"),
        (axes[1], "assists_per_xa", "西甲4季：A/xA"),
    ]:
        for index, (tier, color, label) in enumerate([
            ("all", "#9ecae1", "全部对手"),
            ("top4", "#1f77b4", "联赛前四"),
        ]):
            values = []
            for player in players:
                selected = [
                    row for row in laliga_windows
                    if row["player"] == player
                    and row["opponent_tier"] == tier
                    and row["competition"] == "La Liga"
                ]
                values.append(float(selected[0][metric]))
            ax.bar(
                positions + (index - 0.5) * width,
                values,
                width=width,
                color=color,
                label=label,
            )
        ax.set_xticks(positions, labels)
        ax.set_title(title)
        ax.set_ylabel("比率")
        ax.grid(axis="y", alpha=0.25)
    axes[0].legend(fontsize=8)
    share_data = {}
    for player in players:
        all_row = next(
            row for row in ucl_windows
            if row["player"] == player and row["opponent_tier"] == "all"
        )
        top4_row = next(
            row for row in ucl_windows
            if row["player"] == player and row["opponent_tier"] == "top4"
        )
        share_data[player] = {
            "进球": pct(top4_row["goals"], all_row["goals"]),
            "助攻": pct(top4_row["assists"], all_row["assists"]),
        }
    for index, (metric, color) in enumerate([
        ("进球", "#6baed6"), ("助攻", "#fd8d3c")
    ]):
        axes[2].bar(
            positions + (index - 0.5) * width,
            [share_data[player][metric] for player in players],
            width=width,
            color=color,
            label=metric,
        )
    axes[2].set_xticks(positions, labels)
    axes[2].set_ylim(0, 100)
    axes[2].set_title("欧冠2季：强队进球/助攻占比")
    axes[2].set_ylabel("占比（%）")
    axes[2].legend(fontsize=8)
    axes[2].grid(axis="y", alpha=0.25)
    fig.suptitle("梅西 vs C罗：面对联赛前四的产出", fontsize=14)
    fig.text(
        0.01, 0.01,
        "说明：西甲强队=该赛季最终前四，4季窗口；"
        "欧冠强队=对手所在联赛当赛季最终前四，仅2016/17–2017/18有逐场进球/助攻数据。"
        "欧冠无逐球员xG/xA，不以0替代。",
        fontsize=8, color="#555555",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.95))
    fig.savefig(FIG, dpi=200)
    plt.close(fig)


def main():
    laliga_seasons = build_laliga_seasons()
    laliga_windows = build_laliga_windows(laliga_seasons)
    advanced_rows, match_rows = build_statsbomb()
    ucl_seasons, ucl_windows = build_ucl()

    pd.DataFrame(laliga_seasons, columns=LALIGA_FIELDS).to_csv(
        OUT_LALIGA_SEASONS, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(laliga_windows, columns=LALIGA_FIELDS).to_csv(
        OUT_LALIGA_WINDOWS, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(advanced_rows, columns=ADVANCED_FIELDS).to_csv(
        OUT_ADVANCED, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(match_rows).to_csv(
        OUT_MATCHES, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(ucl_seasons, columns=UCL_FIELDS).to_csv(
        OUT_UCL_SEASONS, index=False, encoding="utf-8-sig"
    )
    pd.DataFrame(ucl_windows, columns=UCL_FIELDS).to_csv(
        OUT_UCL_WINDOWS, index=False, encoding="utf-8-sig"
    )
    plot_strong(laliga_windows, ucl_windows)

    print(
        f"La Liga strong-opponent seasons: {len(laliga_seasons)} rows; "
        f"windows: {len(laliga_windows)} rows"
    )
    print(
        f"StatsBomb 2015/16 advanced: {len(advanced_rows)} rows; "
        f"top4 matches: {len(match_rows)} rows"
    )
    print(
        f"UCL strong-opponent seasons: {len(ucl_seasons)} rows; "
        f"windows: {len(ucl_windows)} rows; "
        "xG/xA remain unavailable"
    )
    print(f"Wrote {FIG.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
