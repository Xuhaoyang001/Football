#!/usr/bin/env python3
"""Build pooled career totals for Messi and Ronaldo by competition.

The table intentionally does NOT split by season: each player gets one row for
league football (La Liga/Ligue 1/Serie A/Premier League, 2014/15–2022/23), one
row for the Champions League, and one row for the available senior national-team
tournaments.  xG/xA are left empty where no public per-player source exists.

Sources:
* League: Understat (G/A/xG/xA/xGChain/xGBuildup/key passes), WhoScored/Kaggle
  (2014/15–2016/17 successful dribbles per game), FBref/Kaggle
  (2017/18–2022/23 progressive passes/carries and take-ons).
* Champions League: Kaggle UEFA Champions League player statistics 2003–2026
  (SofaScore-derived season and match tables).
* National team: StatsBomb Open Data for the 2018/2022 World Cups and Euro 2020;
  Sofascore 2014 World Cup totals for the events that have no xG/xA or
  progressive data.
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
    "Lionel Messi": {
        "zh": "梅西",
        "ucl_id": 12994,
        "sb_name": "Lionel Andrés Messi Cuccittini",
        "sf_2014": "world_cup_2014_lionel-messi.json",
    },
    "Cristiano Ronaldo": {
        "zh": "C罗",
        "ucl_id": 750,
        "sb_name": "Cristiano Ronaldo dos Santos Aveiro",
        "sf_2014": "world_cup_2014_cristiano-ronaldo.json",
    },
}
COLORS = {"Lionel Messi": "#1f77b4", "Cristiano Ronaldo": "#d62728"}
COLORS_LIGHT = {"Lionel Messi": "#9ecae1", "Cristiano Ronaldo": "#fb6a4a"}

UNDERSTAT_DIR = ROOT / "data/understat_kaggle/understats"
WHOSCORED_ZIP = ROOT / "data/kaggle_datasets/suwadith__europes-top-5-league-player-stats.zip"
FBREF_CSV = ROOT / "data/kaggle_datasets/emrey3lmaz/Top5_League_Players_2017to2024_dataset.csv"
UCL_ZIP = ROOT / "data/kaggle_datasets/ucl_player_2003_2026.zip"
SCOPE_CSV = ROOT / "data/processed/player_scope_stats.csv"
SOFA_DIR = ROOT / "data/raw/continuous/sofascore"

OUT_TOTALS = ROOT / "data/processed/career_category_totals.csv"
OUT_COVERAGE = ROOT / "data/processed/career_category_coverage.csv"
FIG_LEAGUE = ROOT / "figures/career_totals.png"
FIG_CATEGORIES = ROOT / "figures/career_categories.png"

LEAGUE_NAMES = {
    "La_Liga": "西甲",
    "Ligue_1": "法甲",
    "Serie_A": "意甲",
    "EPL": "英超",
    "Bundesliga": "德甲",
    "RFPL": "俄超",
}
NATIONAL_TOURNAMENTS = {
    "Lionel Messi": [
        ("2014 世界杯", "world_cup_2014"),
        ("2018 世界杯", "world_cup_2018"),
        ("2022 世界杯", "world_cup_2022"),
    ],
    "Cristiano Ronaldo": [
        ("2014 世界杯", "world_cup_2014"),
        ("2018 世界杯", "world_cup_2018"),
        ("2020 欧洲杯", "euro_2020"),
        ("2022 世界杯", "world_cup_2022"),
    ],
}

TOTALS_COLUMNS = [
    "player", "player_zh", "competition", "competition_zh", "period",
    "seasons_count", "competitions_included", "matches", "minutes", "goals",
    "assists", "xg", "xa", "goals_in_xg_window", "assists_in_xa_window",
    "goals_minus_xg", "goals_per_xg", "goals_minus_xg_per_xg",
    "assists_minus_xa", "assists_per_xa", "assists_minus_xa_per_xa",
    "goals_per90", "assists_per90", "xg_per90", "xa_per90", "shots",
    "shots_per90", "key_passes", "key_passes_per90", "xg_chain",
    "xg_chain_per90", "xg_buildup", "xg_buildup_per90",
    "progressive_passes", "progressive_passes_per90", "progressive_carries",
    "progressive_carries_per90", "dribbles_completed", "dribbles_attempted",
    "dribbles_per90", "dribble_success_pct", "passes", "passes_completed",
    "pass_accuracy", "passes_per90", "big_chances_created", "xg_minutes",
    "progression_minutes", "dribbles_minutes", "source_goals", "source_xg",
    "source_xa", "source_progression", "source_dribbles", "notes",
]
COVERAGE_COLUMNS = [
    "player", "player_zh", "competition", "competition_zh", "period",
    "seasons_count", "competitions_included", "xg_coverage", "xa_coverage",
    "progression_coverage", "dribbles_coverage", "xg_minutes",
    "progression_minutes", "dribbles_minutes", "source_goals", "source_xg",
    "source_xa", "source_progression", "source_dribbles", "notes",
]
ROW_COLUMNS = list(dict.fromkeys(TOTALS_COLUMNS + COVERAGE_COLUMNS))


def num(value):
    if value is None:
        return np.nan
    if isinstance(value, float) and np.isnan(value):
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


def parse_apps(value):
    match = re.match(r"\s*(\d+)(?:\((\d+)\))?", str(value))
    if not match:
        return np.nan
    return float(match.group(1)) + float(match.group(2) or 0)


def season_label(year: int) -> str:
    return f"{year}/{str(year + 1)[-2:]}"


def ucl_season_label(code: str) -> str:
    return f"20{code[:2]}/{code[-2:]}"


def base_row(player: str, competition: str) -> dict:
    row = {column: np.nan for column in ROW_COLUMNS}
    row.update({
        "player": player,
        "player_zh": PLAYERS[player]["zh"],
        "competition": competition,
        "competition_zh": {
            "League": "联赛",
            "Champions League": "欧冠",
            "National team": "国家队",
        }[competition],
    })
    return row


def finish_row(row: dict) -> dict:
    """Compute ratios and per-90 values from explicit coverage windows."""
    row["goals_minus_xg"] = (
        num(row["goals_in_xg_window"]) - num(row["xg"])
        if not np.isnan(num(row["goals_in_xg_window"]))
        and not np.isnan(num(row["xg"]))
        else np.nan
    )
    row["assists_minus_xa"] = (
        num(row["assists_in_xa_window"]) - num(row["xa"])
        if not np.isnan(num(row["assists_in_xa_window"]))
        and not np.isnan(num(row["xa"]))
        else np.nan
    )
    row["goals_per_xg"] = ratio(row["goals_in_xg_window"], row["xg"])
    row["assists_per_xa"] = ratio(row["assists_in_xa_window"], row["xa"])
    row["goals_minus_xg_per_xg"] = ratio(row["goals_minus_xg"], row["xg"])
    row["assists_minus_xa_per_xa"] = ratio(row["assists_minus_xa"], row["xa"])
    row["goals_per90"] = per90(row["goals"], row["minutes"])
    row["assists_per90"] = per90(row["assists"], row["minutes"])
    row["xg_per90"] = per90(row["xg"], row["xg_minutes"])
    row["xa_per90"] = per90(row["xa"], row["xg_minutes"])
    row["shots_per90"] = per90(row["shots"], row["minutes"])
    row["key_passes_per90"] = per90(row["key_passes"], row["minutes"])
    row["passes_per90"] = per90(row["passes"], row["minutes"])
    row["xg_chain_per90"] = per90(row["xg_chain"], row["minutes"])
    row["xg_buildup_per90"] = per90(row["xg_buildup"], row["minutes"])
    row["progressive_passes_per90"] = per90(
        row["progressive_passes"], row["progression_minutes"]
    )
    row["progressive_carries_per90"] = per90(
        row["progressive_carries"], row["progression_minutes"]
    )
    row["dribbles_per90"] = per90(
        row["dribbles_completed"], row["dribbles_minutes"]
    )
    if (
        np.isnan(num(row["pass_accuracy"]))
        and not np.isnan(num(row["passes"]))
        and not np.isnan(num(row["passes_completed"]))
    ):
        row["pass_accuracy"] = 100.0 * ratio(
            row["passes_completed"], row["passes"]
        )
    return row


def load_understat() -> pd.DataFrame:
    frames = []
    for path in sorted(UNDERSTAT_DIR.glob("*/player.csv")):
        frame = pd.read_csv(path)
        frame["league_file"] = path.parent.name
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def load_whoscored() -> dict:
    out = {player: {"dribbles_completed": 0.0, "seasons": []} for player in PLAYERS}
    with zipfile.ZipFile(WHOSCORED_ZIP) as archive:
        for season in ["2014-2015", "2015-2016", "2016-2017"]:
            name = f"LaLiga-Offensive-{season}.csv"
            rows = list(csv.DictReader(io.StringIO(
                archive.read(name).decode("utf-8-sig")
            )))
            for item in rows:
                player = item.get("Name")
                if player not in out:
                    continue
                apps = parse_apps(item.get("Apps"))
                per_match = num(item.get("Dribbles per game"))
                if not np.isnan(apps) and not np.isnan(per_match):
                    out[player]["dribbles_completed"] += apps * per_match
                    out[player]["seasons"].append(season)
    return out


def load_fbref() -> dict:
    frame = pd.read_csv(
        FBREF_CSV,
        sep=";",
        decimal=",",
        low_memory=False,
        on_bad_lines="skip",
    )
    frame["season"] = frame["season"].astype(str)
    frame = frame[frame["season"].isin(
        ["1718", "1819", "1920", "2021", "2122", "2223"]
    )]
    out = {}
    for player in PLAYERS:
        subset = frame[frame["player"].eq(player)]
        out[player] = {
            "minutes": num(subset["Playing Time_Min"].sum()),
            "progressive_carries": num(subset["Progression_PrgC"].sum()),
            "progressive_passes": num(subset["Progression_PrgP"].sum()),
            "take_ons_attempted": num(subset["Take-Ons_Att"].sum()),
            "take_ons_completed": num(subset["Take-Ons_Succ"].sum()),
            "rows": len(subset),
            "seasons": sorted(subset["season"].unique()),
        }
    return out


def load_ucl() -> dict:
    with zipfile.ZipFile(UCL_ZIP) as archive:
        ids = pd.read_csv(archive.open("player_id_map.csv"))
        season = pd.read_csv(archive.open("player_season_performance.csv"))
        match = pd.read_csv(archive.open("player_match_performance.csv"))
    out = {}
    for player, meta in PLAYERS.items():
        player_ids = ids[
            ids["OriginalPlayerID"].eq(meta["ucl_id"])
            & ids["Season"].ge("14-15")
        ].copy()
        seasons = sorted(
            player_ids["Season"].unique(),
            key=lambda value: int(value[:2]),
        )
        season_rows = season[season["PlayerID"].isin(player_ids["PlayerID"])]
        match_rows = match[match["PlayerID"].isin(player_ids["PlayerID"])]
        out[player] = {
            "seasons": seasons,
            "season": season_rows.sum(numeric_only=True),
            "match": match_rows.sum(numeric_only=True),
        }
    return out


def load_scope_stats() -> pd.DataFrame:
    return pd.read_csv(SCOPE_CSV, low_memory=False)


def build_league(player, understat, whoscored, fbref) -> dict:
    subset = understat[
        understat["player_name"].eq(player)
        & understat["year"].between(2014, 2022)
    ].copy()
    years = sorted(subset["year"].astype(int).unique())
    leagues = sorted({
        LEAGUE_NAMES.get(item, item)
        for item in subset["league_file"].unique()
    })
    row = base_row(player, "League")
    row.update({
        "period": f"{season_label(years[0])}–{season_label(years[-1])}",
        "seasons_count": len(years),
        "competitions_included": "、".join(leagues),
        "matches": num(subset["games"].sum()),
        "minutes": num(subset["time"].sum()),
        "goals": num(subset["goals"].sum()),
        "assists": num(subset["assists"].sum()),
        "xg": num(subset["xG"].sum()),
        "xa": num(subset["xA"].sum()),
        "goals_in_xg_window": num(subset["goals"].sum()),
        "assists_in_xa_window": num(subset["assists"].sum()),
        "shots": num(subset["shots"].sum()),
        "key_passes": num(subset["key_passes"].sum()),
        "xg_chain": num(subset["xGChain"].sum()),
        "xg_buildup": num(subset["xGBuildup"].sum()),
        "progressive_passes": fbref[player]["progressive_passes"],
        "progressive_carries": fbref[player]["progressive_carries"],
        "dribbles_completed": (
            whoscored[player]["dribbles_completed"]
            + fbref[player]["take_ons_completed"]
        ),
        "dribbles_attempted": fbref[player]["take_ons_attempted"],
        "dribble_success_pct": 100.0 * ratio(
            fbref[player]["take_ons_completed"],
            fbref[player]["take_ons_attempted"],
        ),
        "xg_minutes": num(subset["time"].sum()),
        "progression_minutes": fbref[player]["minutes"],
        "dribbles_minutes": num(subset["time"].sum()),
        "xg_coverage": f"{len(years)}/{len(years)} 赛季",
        "xa_coverage": f"{len(years)}/{len(years)} 赛季",
        "progression_coverage": (
            f"xGChain/xGBuildup {len(years)}/{len(years)}；"
            f"PrgP/PrgC {len(fbref[player]['seasons'])}/{len(years)}"
            "（2017/18–2022/23）"
        ),
        "dribbles_coverage": (
            f"{len(years)}/{len(years)} 赛季（2014/15–2016/17 WhoScored "
            "每场成功过人×出场数估算；2017/18–2022/23 FBref take-on）"
        ),
        "source_goals": "Understat",
        "source_xg": "Understat",
        "source_xa": "Understat",
        "source_progression": (
            "Understat xGChain/xGBuildup（9季）+ FBref PrgP/PrgC"
            "（2017/18–2022/23）"
        ),
        "source_dribbles": (
            "WhoScored 每场成功过人×出场（2014/15–2016/17）+ FBref take-on"
            "（2017/18–2022/23）"
        ),
        "notes": (
            "联赛合并西甲、法甲（梅西）/西甲、意甲、英超（C罗），"
            "2014/15–2022/23 不分年累计；C罗含 2021/22 赛季意甲 1 场 28 分钟；"
            "xG/xA 为 Understat 口径，不是联赛官方统一模型。"
        ),
    })
    return finish_row(row)


def build_ucl(player, ucl) -> dict:
    info = ucl[player]
    seasons = info["seasons"]
    season_stats = info["season"]
    match_stats = info["match"]
    n = len(seasons)
    row = base_row(player, "Champions League")
    row.update({
        "period": f"{ucl_season_label(seasons[0])}–{ucl_season_label(seasons[-1])}",
        "seasons_count": n,
        "competitions_included": "欧冠",
        "matches": num(season_stats.get("Appearances")),
        "minutes": num(season_stats.get("MinutesPlayed")),
        "goals": num(season_stats.get("Goals")),
        "assists": num(season_stats.get("Assists")),
        "shots": num(season_stats.get("TotalShots")),
        "key_passes": num(match_stats.get("keyPass")),
        "passes": num(match_stats.get("totalPass")),
        "passes_completed": num(match_stats.get("accuratePass")),
        "big_chances_created": num(season_stats.get("BigChancesCreated")),
        "dribbles_completed": num(match_stats.get("wonContest")),
        "dribbles_attempted": num(match_stats.get("totalContest")),
        "dribble_success_pct": 100.0 * ratio(
            match_stats.get("wonContest"), match_stats.get("totalContest")
        ),
        "dribbles_minutes": num(season_stats.get("MinutesPlayed")),
        "xg_coverage": f"0/{n} 赛季（无公开逐球员 xG/xA）",
        "xa_coverage": f"0/{n} 赛季（无公开逐球员 xG/xA）",
        "progression_coverage": (
            f"0/{n} 赛季（无 PrgP/PrgC；关键传球/传球可作组织代理）"
        ),
        "dribbles_coverage": f"{n}/{n} 赛季（逐场 wonContest/totalContest）",
        "source_goals": "Kaggle UCL 2003–2026 球员逐季/逐场统计（SofaScore）",
        "source_xg": "无公开逐球员 xG/xA",
        "source_xa": "无公开逐球员 xG/xA",
        "source_progression": "无 PrgP/PrgC；仅有传球、关键传球",
        "source_dribbles": "Kaggle UCL 逐场 wonContest / totalContest",
        "notes": (
            f"欧冠 {seasons[0]} 至 {seasons[-1]} 累计；"
            "无 xG/xA 与 progressive，G/xG、A/xA 留空不补 0；"
            "进球/助攻/射门/分钟来自逐季表，传球/过人来自逐场表。"
        ),
    })
    return finish_row(row)


def build_national(player, scope_stats) -> dict:
    full_name = PLAYERS[player]["sb_name"]
    tournaments = NATIONAL_TOURNAMENTS[player]
    stats = {
        key: 0.0 for key in [
            "matches", "minutes", "goals", "assists", "shots", "key_passes",
            "passes", "passes_completed", "dribbles_completed",
            "dribbles_attempted", "progressive_passes", "progressive_carries",
            "xg", "xa",
        ]
    }
    covered_xg = 0
    covered_xa = 0
    covered_minutes = 0.0
    covered_progression = 0
    covered_dribbles = 0
    xg_goals = 0.0
    xa_assists = 0.0
    missing_xg = []

    for label, scope in tournaments:
        if scope == "world_cup_2014":
            payload = json.loads(
                (SOFA_DIR / PLAYERS[player]["sf_2014"]).read_text(encoding="utf-8")
            )
            stats["matches"] += num(payload.get("appearances"))
            stats["minutes"] += num(payload.get("minutesPlayed"))
            stats["goals"] += num(payload.get("goals"))
            stats["assists"] += num(payload.get("assists"))
            stats["shots"] += num(payload.get("totalShots"))
            stats["key_passes"] += num(payload.get("keyPasses"))
            stats["passes"] += num(payload.get("totalPasses"))
            stats["passes_completed"] += num(payload.get("accuratePasses"))
            stats["dribbles_completed"] += num(payload.get("successfulDribbles"))
            stats["dribbles_attempted"] += num(payload.get("totalContest"))
            covered_dribbles += 1
            missing_xg.append(label)
            continue

        subset = scope_stats[
            scope_stats["player_name"].eq(full_name)
            & scope_stats["scope"].eq(scope)
        ]
        if subset.empty:
            missing_xg.append(label)
            continue
        item = subset.iloc[0]
        stats["matches"] += num(item.get("appearances"))
        stats["minutes"] += num(item.get("minutes"))
        stats["goals"] += num(item.get("goals"))
        stats["assists"] += num(item.get("assists"))
        stats["shots"] += num(item.get("shots"))
        stats["key_passes"] += num(item.get("key_passes"))
        stats["passes"] += num(item.get("passes"))
        stats["passes_completed"] += num(item.get("passes_completed"))
        stats["dribbles_completed"] += num(item.get("dribbles_completed"))
        stats["dribbles_attempted"] += num(item.get("dribbles_attempted"))
        stats["progressive_passes"] += num(item.get("progressive_passes"))
        stats["progressive_carries"] += num(item.get("progressive_carries"))
        stats["xg"] += num(item.get("xg"))
        stats["xa"] += num(item.get("xa"))
        covered_xg += 1
        covered_xa += 1
        covered_progression += 1
        covered_dribbles += 1
        covered_minutes += num(item.get("minutes"))
        xg_goals += num(item.get("goals"))
        xa_assists += num(item.get("assists"))

    tournament_labels = [label for label, _ in tournaments]
    covered_labels = [
        label for label, scope in tournaments if scope != "world_cup_2014"
    ]
    covered_text = "、".join(covered_labels)
    types = []
    if any("世界杯" in label for label in tournament_labels):
        types.append("世界杯")
    if any("欧洲杯" in label for label in tournament_labels):
        types.append("欧洲杯")
    if any("美洲杯" in label for label in tournament_labels):
        types.append("美洲杯")

    row = base_row(player, "National team")
    row.update({
        "period": "2014–2022",
        "seasons_count": len(tournaments),
        "competitions_included": "、".join(types),
        **stats,
        "goals_in_xg_window": xg_goals,
        "assists_in_xa_window": xa_assists,
        "dribble_success_pct": 100.0 * ratio(
            stats["dribbles_completed"], stats["dribbles_attempted"]
        ),
        "xg_minutes": covered_minutes,
        "progression_minutes": covered_minutes,
        "dribbles_minutes": stats["minutes"],
        "xg_coverage": (
            f"{covered_xg}/{len(tournaments)} 届（{covered_text}；2014 缺失）"
        ),
        "xa_coverage": (
            f"{covered_xa}/{len(tournaments)} 届（{covered_text}；2014 缺失）"
        ),
        "progression_coverage": (
            f"{covered_progression}/{len(tournaments)} 届"
            f"（{covered_text}；2014 缺失）"
        ),
        "dribbles_coverage": (
            f"{covered_dribbles}/{len(tournaments)} 届（2014 SofaScore；"
            f"{covered_text} StatsBomb）"
        ),
        "source_goals": (
            f"StatsBomb {covered_text}；SofaScore 2014 世界杯"
        ),
        "source_xg": f"StatsBomb xG（{covered_text}）；2014 无",
        "source_xa": f"StatsBomb xA（{covered_text}）；2014 无",
        "source_progression": (
            f"StatsBomb PrgP/PrgC（{covered_text}）；2014 无"
        ),
        "source_dribbles": (
            f"SofaScore（2014 世界杯）+ StatsBomb（{covered_text}）"
        ),
        "notes": (
            "国家队仅汇总公开完整赛事：2014/2018/2022 世界杯；"
            "C罗另含 2020 欧洲杯。未含欧洲杯 2016、美洲杯 2015/16/19/21、"
            "欧国联、预选赛和友谊赛，因此不等于全部国家队比赛。"
            "2014 世界杯无 xG/xA/progressive，相关比率只使用 2018+ 覆盖赛事"
            "的进球/助攻，不能解释为全段 G/xG 或 A/xA。"
        ),
    })
    # Explicitly ensure missing xG/xA stays NA; the accumulated zeros are
    # overridden by the covered-window totals.
    row["xg"] = stats["xg"] if covered_xg else np.nan
    row["xa"] = stats["xa"] if covered_xa else np.nan
    return finish_row(row)


def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    understat = load_understat()
    whoscored = load_whoscored()
    fbref = load_fbref()
    ucl = load_ucl()
    scope_stats = load_scope_stats()

    rows = []
    for player in PLAYERS:
        rows.append(build_league(player, understat, whoscored, fbref))
        rows.append(build_ucl(player, ucl))
        rows.append(build_national(player, scope_stats))

    totals = pd.DataFrame(rows, columns=TOTALS_COLUMNS)
    coverage = pd.DataFrame(rows, columns=COVERAGE_COLUMNS)
    return totals, coverage


def annotate_bars(axis, bars, fmt="{:.0f}", offset=0.02):
    for bar in bars:
        height = bar.get_height()
        if np.isnan(height):
            continue
        axis.annotate(
            fmt.format(height),
            xy=(bar.get_x() + bar.get_width() / 2, height),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=8,
        )


def plot_league(totals: pd.DataFrame):
    league = totals[totals["competition"].eq("League")].set_index("player")
    players = list(PLAYERS)
    labels = [PLAYERS[p]["zh"] for p in players]
    colors = [COLORS[p] for p in players]
    x = np.arange(2)
    width = 0.36

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "梅西 vs C罗：联赛生涯累计（2014/15–2022/23，不分年）",
        fontsize=17,
        fontweight="bold",
    )

    ax = axes[0, 0]
    for i, player in enumerate(players):
        values = [num(league.loc[player, "goals"]), num(league.loc[player, "xg"])]
        bars = ax.bar(
            x + (i - 0.5) * width, values, width, color=colors[i], alpha=0.75,
            label=PLAYERS[player]["zh"],
        )
        annotate_bars(ax, bars, "{:.1f}")
    ax.set_xticks(x)
    ax.set_xticklabels(["进球 G", "预期进球 xG"])
    ax.set_ylabel("累计数量")
    ax.set_title("G 与 xG")
    ax.legend()

    ax = axes[0, 1]
    for i, player in enumerate(players):
        values = [num(league.loc[player, "assists"]), num(league.loc[player, "xa"])]
        bars = ax.bar(
            x + (i - 0.5) * width, values, width, color=colors[i], alpha=0.75,
            label=PLAYERS[player]["zh"],
        )
        annotate_bars(ax, bars, "{:.1f}")
    ax.set_xticks(x)
    ax.set_xticklabels(["助攻 A", "预期助攻 xA"])
    ax.set_ylabel("累计数量")
    ax.set_title("A 与 xA")
    ax.legend()

    ax = axes[1, 0]
    for i, player in enumerate(players):
        values = [
            num(league.loc[player, "goals_per_xg"]),
            num(league.loc[player, "assists_per_xa"]),
        ]
        bars = ax.bar(
            x + (i - 0.5) * width, values, width, color=colors[i], alpha=0.75,
            label=PLAYERS[player]["zh"],
        )
        annotate_bars(ax, bars, "{:.2f}")
    ax.axhline(1.0, color="gray", linestyle="--", linewidth=1, label="_nolegend_")
    ax.set_xticks(x)
    ax.set_xticklabels(["G/xG", "A/xA"])
    ax.set_ylabel("实际 / 预期")
    ax.set_title("实际产出 / 预期产出")
    ax.legend()

    ax = axes[1, 1]
    metric_keys = [
        ("progressive_passes_per90", "推进传球/90（6季）"),
        ("progressive_carries_per90", "推进带球/90（6季）"),
        ("dribbles_per90", "成功过人/90（9季）"),
    ]
    xs = np.arange(len(metric_keys))
    for i, player in enumerate(players):
        values = [num(league.loc[player, key]) for key, _ in metric_keys]
        bars = ax.bar(
            xs + (i - 0.5) * width, values, width, color=colors[i], alpha=0.75,
            label=PLAYERS[player]["zh"],
        )
        annotate_bars(ax, bars, "{:.2f}")
    ax.set_xticks(xs)
    ax.set_xticklabels([label for _, label in metric_keys])
    ax.set_ylabel("每 90 分钟")
    ax.set_title("推进与突破")
    ax.legend()

    fig.text(
        0.5,
        0.015,
        "数据来源：Understat（G/A/xG/xA/xGChain/xGBuildup）、FBref（2017/18–2022/23 PrgP/PrgC、take-on）、"
        "WhoScored（2014/15–2016/17 过人估算）。",
        ha="center",
        fontsize=9,
        color="#444444",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    fig.savefig(FIG_LEAGUE, dpi=180)
    plt.close(fig)


def plot_categories(totals: pd.DataFrame):
    order = ["League", "Champions League", "National team"]
    labels = ["联赛", "欧冠", "国家队"]
    players = list(PLAYERS)
    colors = [COLORS[p] for p in players]
    x = np.arange(len(order))
    width = 0.34

    fig, axes = plt.subplots(2, 2, figsize=(14, 10))
    fig.suptitle(
        "梅西 vs C罗：分赛事生涯累计（2014 起至退出五大联赛，不分年）",
        fontsize=17,
        fontweight="bold",
    )

    for ax, metric, title in [
        (axes[0, 0], "goals", "总进球"),
        (axes[0, 1], "assists", "总助攻"),
        (axes[1, 0], "dribbles_per90", "成功过人/90"),
    ]:
        for i, player in enumerate(players):
            values = []
            for competition in order:
                row = totals[
                    totals["player"].eq(player)
                    & totals["competition"].eq(competition)
                ]
                values.append(
                    num(row.iloc[0][metric]) if len(row) == 1 else np.nan
                )
            bars = ax.bar(
                x + (i - 0.5) * width, values, width,
                color=colors[i], alpha=0.75, label=PLAYERS[player]["zh"],
            )
            annotate_bars(ax, bars, "{:.2f}" if metric != "goals" and metric != "assists" else "{:.0f}")
        ax.set_xticks(x)
        ax.set_xticklabels(labels)
        ax.set_ylabel("累计" if metric in {"goals", "assists"} else "每 90 分钟")
        ax.set_title(title)
        ax.legend()

    ax = axes[1, 1]
    ratio_keys = [
        ("goals_per_xg", "G/xG"),
        ("assists_per_xa", "A/xA"),
    ]
    xs = np.arange(len(order))
    sub_width = 0.18
    for i, player in enumerate(players):
        for j, (key, label) in enumerate(ratio_keys):
            values = []
            for competition in order:
                row = totals[
                    totals["player"].eq(player)
                    & totals["competition"].eq(competition)
                ]
                values.append(
                    num(row.iloc[0][key]) if len(row) == 1 else np.nan
                )
            offset = (i * 2 + j - 1.5) * sub_width
            bars = ax.bar(xs + offset, values, sub_width,
                          color=colors[i] if j == 0 else COLORS_LIGHT[player],
                          alpha=0.85, label=f"{PLAYERS[player]['zh']} {label}")
            annotate_bars(ax, bars, "{:.2f}")
    ax.axhline(1.0, color="gray", linestyle="--", linewidth=1, label="_nolegend_")
    ax.set_xticks(xs)
    ax.set_xticklabels(labels)
    ax.set_ylabel("实际 / 预期")
    ax.set_title("G/xG 与 A/xA（欧冠无 xG/xA）")
    ax.legend(
        fontsize=7,
        ncol=1,
        loc="center",
        bbox_to_anchor=(0.5, 0.55),
        framealpha=0.9,
    )

    fig.text(
        0.5,
        0.015,
        "国家队仅含公开完整赛事：2014/2018/2022 世界杯；C罗另含 2020 欧洲杯。"
        "不包含欧洲杯 2016、美洲杯、欧国联、预选赛和友谊赛。",
        ha="center",
        fontsize=9,
        color="#444444",
    )
    fig.tight_layout(rect=(0, 0.04, 1, 0.96))
    fig.savefig(FIG_CATEGORIES, dpi=180)
    plt.close(fig)


def main():
    totals, coverage = build()
    totals.to_csv(OUT_TOTALS, index=False, encoding="utf-8-sig")
    coverage.to_csv(OUT_COVERAGE, index=False, encoding="utf-8-sig")
    plot_league(totals)
    plot_categories(totals)
    print(f"OK: career totals = {len(totals)} rows, {len(totals.columns)} columns")
    print(f"OK: career coverage = {len(coverage)} rows")
    for _, row in totals.iterrows():
        print(
            f"{row['player_zh']} | {row['competition_zh']} | "
            f"{int(row['seasons_count'])} 季/届 | {int(row['goals'])}G "
            f"{int(row['assists'])}A | "
            f"xG={row['xg']} xA={row['xa']} | "
            f"G/xG={row['goals_per_xg']:.3f} A/xA={row['assists_per_xa']:.3f}"
        )


if __name__ == "__main__":
    main()
