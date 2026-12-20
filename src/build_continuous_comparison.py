#!/usr/bin/env python3
"""Build continuous Messi/Ronaldo comparisons across consecutive seasons.

Outputs a per-season table, a per-competition window table, and four Chinese
figures.  The aim is to answer the "same competition, consecutive seasons"
question without pooling unrelated leagues.

Sources:
* La Liga: Understat (G/A/xG/xA/xGChain/xGBuildup/key passes) + WhoScored
  (per-game dribbles, passes, through balls); FBref 2017/18 for exact
  progressive carries/passes and take-ons.
* Champions League: Sofascore season statistics (G/A, successful dribbles,
  attempted dribbles, opposition-half passes, key passes, shots).
* World Cup: Sofascore for 2014 G/A/dribbles/opposition-half passes and for
  2018/2022 opposition-half passes; StatsBomb for 2018 and 2022 xG/xA,
  progressive passes/carries, dribbles and G/A.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import zipfile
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

PLAYERS = {
    "Lionel Messi": {"zh": "梅西", "sf": "lionel-messi", "sb_id": 5503,
                     "team_laliga": "FC Barcelona", "team_ucl": "FC Barcelona",
                     "team_wc": "Argentina"},
    "Cristiano Ronaldo": {"zh": "C罗", "sf": "cristiano-ronaldo", "sb_id": 5207,
                          "team_laliga": "Real Madrid", "team_ucl": "Real Madrid",
                          "team_wc": "Portugal"},
}
COLORS = {"Lionel Messi": "#1f77b4", "Cristiano Ronaldo": "#d62728"}

LALIGA_SEASONS = ["2014/15", "2015/16", "2016/17", "2017/18"]
UCL_SEASONS = ["2014/15", "2015/16", "2016/17", "2017/18"]
WC_SEASONS = ["2014", "2018", "2022"]

UNDERSTAT = ROOT / "data/understat_kaggle/understats/La_Liga/player.csv"
WHOSCORED_ZIP = ROOT / "data/kaggle_datasets/suwadith__europes-top-5-league-player-stats.zip"
FBREF_CSV = ROOT / "data/kaggle_datasets/emrey3lmaz/Top5_League_Players_2017to2024_dataset.csv"
SCOPE_CSV = ROOT / "data/processed/player_scope_stats.csv"
SOFA_DIR = ROOT / "data/raw/continuous/sofascore"

OUT_SEASONS = ROOT / "data/processed/continuous_player_seasons.csv"
OUT_WINDOWS = ROOT / "data/processed/continuous_player_windows.csv"
OUT_AVAIL = ROOT / "data/processed/continuous_data_availability.csv"
FIG_DIR = ROOT / "figures"

SEASON_COLUMNS = [
    "player", "player_zh", "competition", "competition_zh", "season", "season_order",
    "team", "position", "matches", "minutes", "goals", "assists", "xg", "xa",
    "goals_minus_xg", "goals_per_xg", "goals_minus_xg_per_xg",
    "assists_minus_xa", "assists_per_xa", "assists_minus_xa_per_xa",
    "goals_per90", "assists_per90", "xg_per90", "xa_per90", "shots", "shots_per90",
    "xg_chain", "xg_buildup", "xg_chain_per90", "xg_buildup_per90",
    "progressive_passes", "progressive_passes_per90", "progressive_carries",
    "progressive_carries_per90", "opposition_half_passes",
    "opposition_half_passes_per90", "key_passes", "key_passes_per90",
    "passes_per_match", "pass_success_pct", "through_balls_per_match",
    "dribbles_completed", "dribbles_attempted", "dribbles_per90",
    "dribbles_per_match", "dribble_success_pct",
    "fbref_progressive_carries", "fbref_progressive_passes",
    "fbref_take_ons_attempted", "fbref_take_ons_completed",
    "fbref_take_on_success_pct",
    "source_goals", "source_xg", "source_xa", "source_progression",
    "source_dribbles", "notes",
]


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


def per90(value, minutes):
    value = num(value)
    minutes = num(minutes)
    if np.isnan(value) or np.isnan(minutes) or minutes <= 0:
        return np.nan
    return 90.0 * value / minutes


def ratio(numerator, denominator):
    numerator = num(numerator)
    denominator = num(denominator)
    if np.isnan(numerator) or np.isnan(denominator) or denominator <= 0:
        return np.nan
    return numerator / denominator


def base_row(player: str, competition: str, season: str, season_order: int,
             team: str, position: str = "FW") -> dict:
    row = {column: np.nan for column in SEASON_COLUMNS}
    row.update({
        "player": player,
        "player_zh": PLAYERS[player]["zh"],
        "competition": competition,
        "competition_zh": {"La Liga": "西甲", "UEFA Champions League": "欧冠",
                            "FIFA World Cup": "世界杯"}[competition],
        "season": season,
        "season_order": season_order,
        "team": team,
        "position": position,
    })
    return row


def finish_row(row: dict) -> dict:
    row["goals_per90"] = per90(row["goals"], row["minutes"])
    row["assists_per90"] = per90(row["assists"], row["minutes"])
    row["xg_per90"] = per90(row["xg"], row["minutes"])
    row["xa_per90"] = per90(row["xa"], row["minutes"])
    row["goals_minus_xg"] = (
        num(row["goals"]) - num(row["xg"])
        if not np.isnan(num(row["goals"])) and not np.isnan(num(row["xg"])) else np.nan
    )
    row["assists_minus_xa"] = (
        num(row["assists"]) - num(row["xa"])
        if not np.isnan(num(row["assists"])) and not np.isnan(num(row["xa"])) else np.nan
    )
    row["goals_per_xg"] = ratio(row["goals"], row["xg"])
    row["assists_per_xa"] = ratio(row["assists"], row["xa"])
    row["goals_minus_xg_per_xg"] = ratio(row["goals_minus_xg"], row["xg"])
    row["assists_minus_xa_per_xa"] = ratio(row["assists_minus_xa"], row["xa"])
    for quantity in ["xg_chain", "xg_buildup", "progressive_passes",
                     "progressive_carries", "opposition_half_passes",
                     "key_passes"]:
        row[f"{quantity}_per90"] = per90(row[quantity], row["minutes"])
    row["shots_per90"] = per90(row["shots"], row["minutes"])
    return row


def parse_apps(value):
    match = re.match(r"\s*(\d+)(?:\((\d+)\))?", str(value))
    if not match:
        return np.nan, np.nan, np.nan
    starts = float(match.group(1))
    subs = float(match.group(2) or 0)
    return starts + subs, starts, subs


def load_whoscored() -> dict:
    out = {}
    with zipfile.ZipFile(WHOSCORED_ZIP) as archive:
        for season in LALIGA_SEASONS:
            start = season[:4]
            end = "20" + season[-2:]
            tag = f"{start}-{end}"
            files = {kind: f"LaLiga-{kind}-{tag}.csv"
                     for kind in ["Offensive", "Passing"]}
            tables = {}
            for kind, name in files.items():
                if name not in archive.namelist():
                    continue
                rows = list(csv.DictReader(io.StringIO(
                    archive.read(name).decode("utf-8-sig")
                )))
                tables[kind] = {row.get("Name"): row for row in rows}
            for player in PLAYERS:
                offensive = tables.get("Offensive", {}).get(player)
                passing = tables.get("Passing", {}).get(player)
                if not offensive:
                    continue
                key = (player, season)
                out[key] = {"offensive": offensive, "passing": passing}
    return out


def load_fbref() -> dict:
    df = pd.read_csv(FBREF_CSV, sep=";", decimal=",", low_memory=False,
                     on_bad_lines="skip")
    df = df[(df["league"] == "ESP-La Liga") &
            (df["season"].astype(str) == "1718")].copy()
    out = {}
    for player in PLAYERS:
        match = df[df["player"] == player]
        if not match.empty:
            out[(player, "2017/18")] = match.iloc[0]
    return out


def build_laliga() -> list[dict]:
    understat = pd.read_csv(UNDERSTAT)
    whoscored = load_whoscored()
    fbref = load_fbref()
    rows = []
    for player in PLAYERS:
        subset = understat[(understat["player_name"] == player) &
                           (understat["year"].between(2014, 2017))].copy()
        for _, record in subset.sort_values("year").iterrows():
            year = int(record["year"])
            season = f"{year}/{str(year + 1)[-2:]}"
            row = base_row(player, "La Liga", season, year,
                           PLAYERS[player]["team_laliga"], str(record.get("position", "FW")))
            row.update({
                "matches": num(record["games"]),
                "minutes": num(record["time"]),
                "goals": num(record["goals"]),
                "assists": num(record["assists"]),
                "xg": num(record["xG"]),
                "xa": num(record["xA"]),
                "xg_chain": num(record["xGChain"]),
                "xg_buildup": num(record["xGBuildup"]),
                "key_passes": num(record["key_passes"]),
                "shots": num(record["shots"]),
                "source_goals": "Understat",
                "source_xg": "Understat",
                "source_xa": "Understat",
                "source_progression": "Understat xGChain/xGBuildup/key passes; WhoScored per-game dribbles/passing",
                "source_dribbles": "WhoScored per-game",
                "notes": "西甲完整赛季；G/A/xG/xA/推进参与为 Understat 口径；过人与传球为 WhoScored 每场数据",
            })
            ws = whoscored.get((player, season))
            if ws:
                off, passing = ws["offensive"], ws["passing"] or {}
                apps, starts, subs = parse_apps(off.get("Apps"))
                minutes_ws = num(off.get("Minutes"))
                for metric, source_key, target in [
                    ("dribbles", "Dribbles per game", "dribbles_per_match"),
                    ("shots", "Shots per game", "shots_per_match"),
                ]:
                    per_match = num(off.get(source_key))
                    row[target] = per_match
                    if not np.isnan(per_match) and minutes_ws > 0 and not np.isnan(apps):
                        row[f"{metric}_per90"] = per_match * apps / minutes_ws * 90.0
                row["passes_per_match"] = num(passing.get("Passes per game"))
                row["pass_success_pct"] = num(passing.get("Pass success percentage"))
                row["through_balls_per_match"] = num(passing.get("Through balls per game"))
            fb = fbref.get((player, season))
            if fb is not None:
                prgc = num(fb.get("Progression_PrgC"))
                prgp = num(fb.get("Progression_PrgP"))
                take_att = num(fb.get("Take-Ons_Att"))
                take_succ = num(fb.get("Take-Ons_Succ"))
                row.update({
                    "progressive_carries": prgc,
                    "progressive_passes": prgp,
                    "fbref_progressive_carries": prgc,
                    "fbref_progressive_passes": prgp,
                    "fbref_take_ons_attempted": take_att,
                    "fbref_take_ons_completed": take_succ,
                    "fbref_take_on_success_pct": num(fb.get("Take-Ons_Succ%")),
                })
                row["source_progression"] = (
                    "Understat xGChain/xGBuildup; FBref 2017/18 精确 progressive carries/passes"
                )
                row["notes"] += "；2017/18 另附 FBref 精确推进与过人数据（仅此一季）"
            rows.append(finish_row(row))
    return rows


def load_sofascore() -> dict:
    out = {}
    for path in sorted(SOFA_DIR.glob("*.json")):
        # ucl_2014-15_lionel-messi.json
        stem = path.stem
        for player, meta in PLAYERS.items():
            suffix = "_" + meta["sf"]
            if not stem.endswith(suffix):
                continue
            prefix = stem[: -len(suffix)]
            if prefix.startswith("ucl_"):
                competition = "UEFA Champions League"
                season = prefix[len("ucl_"):].replace("-", "/")
            elif prefix.startswith("world_cup_"):
                competition = "FIFA World Cup"
                season = prefix[len("world_cup_"):]
            else:
                continue
            out[(player, competition, season)] = json.loads(
                path.read_text(encoding="utf-8")
            )
    return out


def build_ucl(sofa: dict) -> list[dict]:
    rows = []
    for player in PLAYERS:
        for season in UCL_SEASONS:
            stats = sofa.get((player, "UEFA Champions League", season))
            if not stats:
                continue
            row = base_row(player, "UEFA Champions League", season,
                           int(season[:4]), PLAYERS[player]["team_ucl"])
            minutes = num(stats.get("minutesPlayed"))
            matches = num(stats.get("appearances"))
            dribbles = num(stats.get("successfulDribbles"))
            contests = num(stats.get("totalContest"))
            row.update({
                "matches": matches,
                "minutes": minutes,
                "goals": num(stats.get("goals")),
                "assists": num(stats.get("assists")),
                "shots": num(stats.get("totalShots")),
                "dribbles_completed": dribbles,
                "dribbles_attempted": contests,
                "dribbles_per90": per90(dribbles, minutes),
                "dribbles_per_match": dribbles / matches if matches > 0 else np.nan,
                "dribble_success_pct": num(stats.get("successfulDribblesPercentage")),
                "opposition_half_passes": num(stats.get("accurateOppositionHalfPasses")),
                "key_passes": num(stats.get("keyPasses")),
                "passes_per_match": (num(stats.get("totalPasses")) / matches
                                      if matches > 0 else np.nan),
                "pass_success_pct": num(stats.get("accuratePassesPercentage")),
                "source_goals": "Sofascore",
                "source_xg": "",
                "source_xa": "",
                "source_progression": "Sofascore 对方半场成功传球（推进代理）",
                "source_dribbles": "Sofascore",
                "notes": "欧冠 2014/15–2017/18 公开逐球员数据无 xG/xA；G/A/带球/对方半场传球/关键传球来自 Sofascore",
            })
            rows.append(finish_row(row))
    return rows


def build_world_cup(sofa: dict) -> list[dict]:
    scope = pd.read_csv(SCOPE_CSV)
    rows = []
    # 2014: Sofascore only; no per-player xG/xA.
    for player in PLAYERS:
        stats = sofa.get((player, "FIFA World Cup", "2014"))
        if not stats:
            continue
        row = base_row(player, "FIFA World Cup", "2014", 2014,
                       PLAYERS[player]["team_wc"])
        minutes = num(stats.get("minutesPlayed"))
        matches = num(stats.get("appearances"))
        row.update({
            "matches": matches,
            "minutes": minutes,
            "goals": num(stats.get("goals")),
            "assists": num(stats.get("assists")),
            "shots": num(stats.get("totalShots")),
            "dribbles_completed": num(stats.get("successfulDribbles")),
            "dribbles_attempted": num(stats.get("totalContest")),
            "dribbles_per90": per90(stats.get("successfulDribbles"), minutes),
            "dribbles_per_match": (num(stats.get("successfulDribbles")) / matches
                                    if matches > 0 else np.nan),
            "dribble_success_pct": num(stats.get("successfulDribblesPercentage")),
            "opposition_half_passes": num(stats.get("accurateOppositionHalfPasses")),
            "key_passes": num(stats.get("keyPasses")),
            "passes_per_match": (num(stats.get("totalPasses")) / matches
                                  if matches > 0 else np.nan),
            "pass_success_pct": num(stats.get("accuratePassesPercentage")),
            "source_goals": "Sofascore",
            "source_xg": "",
            "source_xa": "",
            "source_progression": "Sofascore 对方半场成功传球（推进代理；无 progressive passes/carries）",
            "source_dribbles": "Sofascore",
            "notes": "2014 世界杯无逐球员 xG/xA 与 progressive passes/carries；G/A/带球/传球来自 Sofascore",
        })
        rows.append(finish_row(row))

    # 2018/2022: StatsBomb event aggregation from existing project tables.
    for player in PLAYERS:
        player_id = PLAYERS[player]["sb_id"]
        subset = scope[
            (scope["player_id"] == player_id) &
            (scope["scope"].isin(["world_cup_2018", "world_cup_2022"]))
        ]
        for _, record in subset.iterrows():
            year = 2018 if "2018" in str(record["scope"]) else 2022
            season = str(year)
            stats = sofa.get((player, "FIFA World Cup", season), {})
            row = base_row(player, "FIFA World Cup", season, year,
                           PLAYERS[player]["team_wc"])
            minutes = num(record["minutes"])
            matches = num(record["appearances"])
            row.update({
                "matches": matches,
                "minutes": minutes,
                "goals": num(record["goals"]),
                "assists": num(record["assists"]),
                "xg": num(record["xg"]),
                "xa": num(record["xa"]),
                "shots": num(record["shots"]),
                "progressive_passes": num(record["progressive_passes"]),
                "progressive_carries": num(record["progressive_carries"]),
                "key_passes": num(record["key_passes"]),
                "passes_per_match": (num(record["passes"]) / matches
                                      if matches > 0 else np.nan),
                "pass_success_pct": (100.0 * num(record["passes_completed"]) /
                                     num(record["passes"])
                                     if num(record["passes"]) > 0 else np.nan),
                "dribbles_completed": num(record["dribbles_completed"]),
                "dribbles_attempted": num(record["dribbles_attempted"]),
                "dribbles_per90": per90(record["dribbles_completed"], minutes),
                "dribbles_per_match": (num(record["dribbles_completed"]) / matches
                                        if matches > 0 else np.nan),
                "dribble_success_pct": (100.0 * num(record["dribbles_completed"]) /
                                        num(record["dribbles_attempted"])
                                        if num(record["dribbles_attempted"]) > 0 else np.nan),
                "opposition_half_passes": num(stats.get("accurateOppositionHalfPasses")),
                "source_goals": "StatsBomb",
                "source_xg": "StatsBomb",
                "source_xa": "StatsBomb（关键传球对应射门 xG 汇总）",
                "source_progression": "StatsBomb progressive passes/carries; Sofascore 对方半场传球",
                "source_dribbles": "StatsBomb",
                "notes": "2018/2022 世界杯使用 StatsBomb 事件数据；xG 为 StatsBomb xG，xA 为关键传球对应射门 xG 合计；带球为 StatsBomb 事件",
            })
            rows.append(finish_row(row))
    return rows


def weighted(values, weights):
    pair = [(num(v), num(w)) for v, w in zip(values, weights)]
    pair = [(v, w) for v, w in pair if not np.isnan(v) and not np.isnan(w) and w > 0]
    if not pair:
        return np.nan
    total = sum(w for _, w in pair)
    return sum(v * w for v, w in pair) / total


def coverage_text(rows: list[dict], column: str, season_noun: str) -> str:
    available = [str(r["season"]) for r in rows if not np.isnan(num(r.get(column)))]
    if not available:
        return "0/" + str(len(rows))
    return f"{len(available)}/{len(rows)}（{', '.join(available)}）"


def aggregate_window(rows: list[dict], player: str, competition: str) -> dict:
    subset = [row for row in rows
              if row["player"] == player and row["competition"] == competition]
    subset = sorted(subset, key=lambda row: row["season_order"])
    row = base_row(player, competition, "", 0,
                   subset[0]["team"] if subset else "")
    row["window"] = (
        "2014/15–2017/18（4个连续赛季）"
        if competition != "FIFA World Cup"
        else "2014、2018、2022（3届连续世界杯）"
    )
    row["season"] = "、".join(str(x["season"]) for x in subset)
    sum_fields = [
        "matches", "minutes", "goals", "assists", "xg", "xa", "shots",
        "xg_chain", "xg_buildup", "progressive_passes", "progressive_carries",
        "opposition_half_passes", "key_passes", "dribbles_completed", "dribbles_attempted",
        "fbref_progressive_carries", "fbref_progressive_passes",
    ]
    for field in sum_fields:
        values = [num(x.get(field)) for x in subset if not np.isnan(num(x.get(field)))]
        row[field] = float(sum(values)) if values else np.nan
    row["xg_coverage"] = coverage_text(subset, "xg", "赛季")
    row["xa_coverage"] = coverage_text(subset, "xa", "赛季")
    row["progression_coverage"] = coverage_text(subset, "progressive_passes", "赛季")
    row["dribbles_per90"] = weighted(
        [x.get("dribbles_per90") for x in subset],
        [x.get("minutes") for x in subset],
    )
    row["opposition_half_passes_per90"] = weighted(
        [x.get("opposition_half_passes_per90") for x in subset],
        [x.get("minutes") for x in subset],
    )
    for field in ["xg", "xa"]:
        covered_rows = [x for x in subset if not np.isnan(num(x.get(field)))]
        covered_minutes = sum(num(x["minutes"]) for x in covered_rows)
        row[f"{field}_per90"] = (
            90.0 * num(row[field]) / covered_minutes
            if covered_minutes > 0 else np.nan
        )
    for field in ["xg_chain", "xg_buildup", "key_passes"]:
        covered_rows = [x for x in subset if not np.isnan(num(x.get(field)))]
        covered_minutes = sum(num(x["minutes"]) for x in covered_rows)
        row[f"{field}_per90"] = (
            90.0 * num(row[field]) / covered_minutes
            if covered_minutes > 0 else np.nan
        )
    if (not np.isnan(num(row["dribbles_completed"]))
            and not np.isnan(num(row["dribbles_attempted"]))
            and num(row["dribbles_attempted"]) > 0):
        row["dribble_success_pct"] = (
            100.0 * num(row["dribbles_completed"]) / num(row["dribbles_attempted"])
        )
    covered_goals = sum(num(x["goals"]) for x in subset
                        if not np.isnan(num(x["xg"])))
    covered_assists = sum(num(x["assists"]) for x in subset
                          if not np.isnan(num(x["xa"])))
    row["goals_in_xg_window"] = covered_goals
    row["assists_in_xa_window"] = covered_assists
    row["goals_per_xg"] = (
        covered_goals / num(row["xg"]) if num(row["xg"]) > 0 else np.nan
    )
    row["assists_per_xa"] = (
        covered_assists / num(row["xa"]) if num(row["xa"]) > 0 else np.nan
    )
    row["goals_minus_xg"] = (
        covered_goals - num(row["xg"]) if not np.isnan(num(row["xg"])) else np.nan
    )
    row["assists_minus_xa"] = (
        covered_assists - num(row["xa"]) if not np.isnan(num(row["xa"])) else np.nan
    )
    row["goals_minus_xg_per_xg"] = ratio(row["goals_minus_xg"], row["xg"])
    row["assists_minus_xa_per_xa"] = ratio(row["assists_minus_xa"], row["xa"])
    covered_minutes = sum(num(x["minutes"]) for x in subset
                          if not np.isnan(num(x["progressive_passes"])))
    row["progressive_passes_per90"] = (
        90.0 * num(row["progressive_passes"]) / covered_minutes
        if covered_minutes > 0 else np.nan
    )
    covered_minutes = sum(num(x["minutes"]) for x in subset
                          if not np.isnan(num(x["progressive_carries"])))
    row["progressive_carries_per90"] = (
        90.0 * num(row["progressive_carries"]) / covered_minutes
        if covered_minutes > 0 else np.nan
    )
    row["source_goals"] = "；".join(sorted({str(x["source_goals"]) for x in subset}))
    row["source_xg"] = "；".join(sorted({str(x["source_xg"]) for x in subset if x["source_xg"]}))
    row["source_xa"] = "；".join(sorted({str(x["source_xa"]) for x in subset if x["source_xa"]}))
    row["source_progression"] = "；".join(sorted({str(x["source_progression"]) for x in subset}))
    row["source_dribbles"] = "；".join(sorted({str(x["source_dribbles"]) for x in subset}))
    if competition == "FIFA World Cup":
        row["notes"] = (
            "世界杯窗口的 G/A/带球来自 2014 Sofascore 与 2018/2022 StatsBomb；"
            "xG/xA 仅覆盖 2018、2022，因此 G/xG 与 A/xA 仅在这两届有数据时计算"
        )
    elif competition == "UEFA Champions League":
        row["notes"] = "欧冠窗口无可用逐球员 xG/xA；G/xG、A/xA 不计算"
    else:
        row["notes"] = "西甲窗口的 xG/xA 覆盖全部4季；2017/18 另有 FBref 精确推进数据"
    return row


def prepare_frames(season_rows, window_rows):
    seasons = pd.DataFrame(season_rows, columns=SEASON_COLUMNS)
    seasons = seasons.sort_values(
        ["competition", "player", "season_order"]
    ).reset_index(drop=True)
    seasons.to_csv(OUT_SEASONS, index=False, encoding="utf-8-sig")
    windows = pd.DataFrame(window_rows)
    windows.to_csv(OUT_WINDOWS, index=False, encoding="utf-8-sig")
    availability = []
    for competition in ["La Liga", "UEFA Champions League", "FIFA World Cup"]:
        subset = seasons[seasons["competition"] == competition]
        availability.append({
            "competition": competition,
            "competition_zh": {"La Liga": "西甲", "UEFA Champions League": "欧冠",
                                "FIFA World Cup": "世界杯"}[competition],
            "seasons": "、".join(subset["season"].drop_duplicates().tolist()),
            "xg_coverage": f"{subset['xg'].notna().sum()}/{len(subset)} 球员-赛季行",
            "xa_coverage": f"{subset['xa'].notna().sum()}/{len(subset)} 球员-赛季行",
            "progressive_passes_coverage": (
                f"{subset['progressive_passes'].notna().sum()}/{len(subset)} 球员-赛季行"
            ),
            "dribbles_coverage": f"{subset['dribbles_per90'].notna().sum()}/{len(subset)} 球员-赛季行",
            "sources": {
                "La Liga": "Understat + WhoScored（2017/18 另加 FBref）",
                "UEFA Champions League": "Sofascore",
                "FIFA World Cup": "2014 Sofascore；2018/2022 StatsBomb",
            }[competition],
            "notes": {
                "La Liga": "完整4季有 xG/xA；推进有 Understat xGChain/xGBuildup 全窗口；精确 progressive 仅 2017/18",
                "UEFA Champions League": "有 G/A、带球、对方半场传球、关键传球；没有逐球员 xG/xA 与 progressive carries/passes",
                "FIFA World Cup": "2014 无 xG/xA/progressive；2018/2022 有 StatsBomb xG/xA/progressive；G/A 来源随届次变化",
            }[competition],
        })
    pd.DataFrame(availability).to_csv(OUT_AVAIL, index=False, encoding="utf-8-sig")
    return seasons, windows


def season_series(seasons, player, competition, field):
    subset = seasons[
        (seasons["player"] == player) & (seasons["competition"] == competition)
    ].sort_values("season_order")
    return subset["season"].tolist(), subset[field].tolist()


def plot_laliga(seasons):
    subset = seasons[seasons["competition"] == "La Liga"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    panels = [
        (axes[0, 0], "goals", "xg", "实际进球 vs 预期进球", "G / xG"),
        (axes[0, 1], "goals_per_xg", None, "实际进球 ÷ 预期进球", "G/xG"),
        (axes[1, 0], "assists", "xa", "实际助攻 vs 预期助攻", "A / xA"),
        (axes[1, 1], "assists_per_xa", None, "实际助攻 ÷ 预期助攻", "A/xA"),
    ]
    seasons_list = LALIGA_SEASONS
    for ax, actual, expected, title, ylabel in panels:
        for player in PLAYERS:
            color = COLORS[player]
            if expected:
                xs, ys = season_series(subset, player, "La Liga", actual)
                xe, ye = season_series(subset, player, "La Liga", expected)
                actual_label = {"goals": "实际进球", "assists": "实际助攻"}[actual]
                ax.plot(xs, ys, marker="o", color=color, label=f"{PLAYERS[player]['zh']} {actual_label}")
                expected_label = "xG" if expected == "xg" else "xA"
                ax.plot(xe, ye, marker="s", linestyle="--", color=color, alpha=0.65,
                        label=f"{PLAYERS[player]['zh']} {expected_label}")
            else:
                xs, ys = season_series(subset, player, "La Liga", actual)
                ax.plot(xs, ys, marker="o", color=color, label=PLAYERS[player]["zh"])
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.set_xticks(range(len(seasons_list)))
        ax.set_xticklabels(seasons_list, rotation=20)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8, ncol=2)
    fig.suptitle("西甲连续4季：梅西与C罗的实际产出和 xG/xA（Understat）", fontsize=14)
    fig.text(0.01, 0.01, "说明：G=实际进球，xG=预期进球；A=实际助攻，xA=预期助攻。数据：Understat，2014/15–2017/18。",
             fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 0.97])
    fig.savefig(FIG_DIR / "continuous_laliga_xg_goals.png", dpi=200)
    plt.close(fig)


def plot_laliga_progression(seasons):
    subset = seasons[seasons["competition"] == "La Liga"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    for ax, field, title, ylabel in [
        (axes[0, 0], "xg_chain_per90", "进攻推进参与：xGChain/90", "xGChain/90"),
        (axes[0, 1], "xg_buildup_per90", "组织推进参与：xGBuildup/90", "xGBuildup/90"),
        (axes[1, 0], "dribbles_per90", "突破：成功过人/90", "成功过人/90"),
    ]:
        for player in PLAYERS:
            xs, ys = season_series(subset, player, "La Liga", field)
            ax.plot(xs, ys, marker="o", color=COLORS[player], label=PLAYERS[player]["zh"])
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.set_xticks(range(len(LALIGA_SEASONS)))
        ax.set_xticklabels(LALIGA_SEASONS, rotation=20)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    # 2017/18 exact FBref progressive data
    ax = axes[1, 1]
    fbref_rows = subset[subset["season"] == "2017/18"]
    labels = ["推进带球\nPrgC", "推进传球\nPrgP"]
    x = np.arange(len(labels))
    width = 0.34
    for i, player in enumerate(PLAYERS):
        values = []
        for field in ["fbref_progressive_carries", "fbref_progressive_passes"]:
            match = fbref_rows[fbref_rows["player"] == player]
            values.append(num(match.iloc[0][field]) if not match.empty else np.nan)
        offsets = x + (i - 0.5) * width
        ax.bar(offsets, values, width=width, color=COLORS[player], label=PLAYERS[player]["zh"])
        for offset, value in zip(offsets, values):
            if not np.isnan(value):
                ax.text(offset, value + 3, f"{int(value)}", ha="center", fontsize=8)
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_title("2017/18 精确推进（FBref）")
    ax.set_ylabel("赛季合计")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(fontsize=8)
    fig.suptitle("西甲连续4季：推进与突破（Understat / WhoScored / FBref）", fontsize=14)
    fig.text(0.01, 0.01, "说明：xGChain/xGBuildup 为 Understat 口径；成功过人为 WhoScored 每场数据按分钟换算；右下为 2017/18 FBref 精确数据。",
             fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 0.97])
    fig.savefig(FIG_DIR / "continuous_laliga_progression.png", dpi=200)
    plt.close(fig)


def plot_ucl(seasons):
    subset = seasons[seasons["competition"] == "UEFA Champions League"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    panels = [
        ("goals", "欧冠进球", "G"),
        ("assists", "欧冠助攻", "A"),
        ("dribbles_per90", "欧冠成功过人/90", "成功过人/90"),
        ("opposition_half_passes_per90", "欧冠对方半场成功传球/90（推进代理）", "次/90"),
    ]
    for ax, (field, title, ylabel) in zip(axes.flat, panels):
        for player in PLAYERS:
            xs, ys = season_series(subset, player, "UEFA Champions League", field)
            ax.plot(xs, ys, marker="o", color=COLORS[player], label=PLAYERS[player]["zh"])
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.set_xticks(range(len(UCL_SEASONS)))
        ax.set_xticklabels(UCL_SEASONS, rotation=20)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("欧冠连续4季：梅西与C罗的进球、助攻、突破与推进（Sofascore）", fontsize=14)
    fig.text(0.01, 0.01, "说明：2014/15–2017/18 的欧冠逐球员公开数据没有 xG/xA，故本图不计算 G/xG、A/xA；推进使用对方半场成功传球作为代理。",
             fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 0.97])
    fig.savefig(FIG_DIR / "continuous_ucl.png", dpi=200)
    plt.close(fig)


def plot_world_cup(seasons):
    subset = seasons[seasons["competition"] == "FIFA World Cup"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))
    # G vs xG
    for ax, actual, expected, title, ylabel in [
        (axes[0, 0], "goals", "xg", "世界杯进球 vs xG", "G / xG"),
        (axes[0, 1], "assists", "xa", "世界杯助攻 vs xA", "A / xA"),
    ]:
        for player in PLAYERS:
            color = COLORS[player]
            xs, ys = season_series(subset, player, "FIFA World Cup", actual)
            ax.plot(xs, ys, marker="o", color=color, label=f"{PLAYERS[player]['zh']} 实际")
            xe, ye = season_series(subset, player, "FIFA World Cup", expected)
            ax.plot(xe, ye, marker="s", linestyle="--", color=color, alpha=0.65,
                    label=f"{PLAYERS[player]['zh']} {'xG' if expected == 'xg' else 'xA'}")
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.set_xticks(range(len(WC_SEASONS)))
        ax.set_xticklabels(WC_SEASONS)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7, ncol=2)
        ax.text(0.02, 0.96, "2014 无 xG/xA" if expected == "xg" else "2014 无 xA",
                transform=ax.transAxes, va="top", fontsize=8, color="0.35")
    # Progressive passes/carries (2018/22 only)
    ax = axes[1, 0]
    for field, linestyle, label in [
        ("progressive_passes_per90", "-", "推进传球/90"),
        ("progressive_carries_per90", "--", "推进带球/90"),
    ]:
        for player in PLAYERS:
            xs, ys = season_series(subset, player, "FIFA World Cup", field)
            # keep only values with data
            pairs = [(x, y) for x, y in zip(xs, ys) if not np.isnan(y)]
            if pairs:
                ax.plot([p[0] for p in pairs], [p[1] for p in pairs],
                        marker="o" if linestyle == "-" else "s", linestyle=linestyle,
                        color=COLORS[player], label=f"{PLAYERS[player]['zh']} {label}")
    ax.set_title("世界杯推进传球/带球（2018、2022，StatsBomb）")
    ax.set_ylabel("次/90")
    ax.set_xticks(range(len(WC_SEASONS)))
    ax.set_xticklabels(WC_SEASONS)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7, ncol=2)
    ax.text(0.02, 0.96, "2014 无此数据", transform=ax.transAxes, va="top",
            fontsize=8, color="0.35")
    # Dribbles per90
    ax = axes[1, 1]
    for player in PLAYERS:
        xs, ys = season_series(subset, player, "FIFA World Cup", "dribbles_per90")
        ax.plot(xs, ys, marker="o", color=COLORS[player], label=PLAYERS[player]["zh"])
    ax.set_title("世界杯成功过人/90")
    ax.set_ylabel("成功过人/90")
    ax.set_xticks(range(len(WC_SEASONS)))
    ax.set_xticklabels(WC_SEASONS)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    fig.suptitle("连续三届世界杯：梅西与C罗的产出、xG/xA、推进与突破", fontsize=14)
    fig.text(0.01, 0.01, "说明：2014 G/A/带球为 Sofascore；2018/2022 G/A、xG/xA、progressive 为 StatsBomb。2014 无 xG/xA 与 progressive，缺失处不补零。",
             fontsize=8)
    fig.tight_layout(rect=[0, 0.04, 1, 0.97])
    fig.savefig(FIG_DIR / "continuous_worldcup.png", dpi=200)
    plt.close(fig)


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    sofa = load_sofascore()
    season_rows = []
    season_rows.extend(build_laliga())
    season_rows.extend(build_ucl(sofa))
    season_rows.extend(build_world_cup(sofa))
    window_rows = []
    for player in PLAYERS:
        for competition in ["La Liga", "UEFA Champions League", "FIFA World Cup"]:
            window_rows.append(aggregate_window(season_rows, player, competition))
    seasons, windows = prepare_frames(season_rows, window_rows)
    print("season rows:", len(seasons), "window rows:", len(windows))
    print(seasons[["player_zh", "competition_zh", "season", "matches", "minutes",
                   "goals", "assists", "xg", "xa", "goals_per_xg", "assists_per_xa",
                   "dribbles_per90"]].to_string(index=False))
    print("\nWindow summary:")
    print(windows[["player_zh", "competition_zh", "window", "matches", "minutes",
                   "goals", "assists", "xg", "xa", "xg_coverage", "goals_per_xg",
                   "assists_per_xa", "dribbles_per90"]].to_string(index=False))
    plot_laliga(seasons)
    plot_laliga_progression(seasons)
    plot_ucl(seasons)
    plot_world_cup(seasons)
    print("\nWrote", OUT_SEASONS, OUT_WINDOWS, OUT_AVAIL)


if __name__ == "__main__":
    main()
