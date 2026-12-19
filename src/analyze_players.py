#!/usr/bin/env python3
"""Build player tables, Messi/Ronaldo comparisons and figures.

Data coverage is every complete men's senior season/tournament in StatsBomb
Open Data: four complete league seasons, two complete World Cups and four
complete other national-team tournaments. Player rows are reported both per
season/tournament and for separate category scopes (league, World Cup, other
national-team matches, overall), so categories are never mixed.

Player xG/xA from our model use match-grouped out-of-fold predictions for the
training pool and holdout predictions for the 2022 World Cup. StatsBomb xG is
kept as the provider benchmark. All per-90 values use actual on-pitch minutes
reconstructed from lineup intervals.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False

PLAYER_LABELS = {
    "Lionel Messi": "梅西",
    "Cristiano Ronaldo": "C罗",
}

TARGET_PLAYERS = {
    5503: "Lionel Messi",
    5207: "Cristiano Ronaldo",
}
PLAYER_COLORS = {
    "Lionel Messi": "#4C78A8",
    "Cristiano Ronaldo": "#E45756",
}

# scope key, English label, Chinese label, type
SCOPES = [
    ("laliga_2015_16", "La Liga 2015/16 (complete season)", "2015/16 西甲（完整赛季）", "season"),
    ("premier_league_2015_16", "Premier League 2015/16 (complete season)", "2015/16 英超（完整赛季）", "season"),
    ("serie_a_2015_16", "Serie A 2015/16 (complete season)", "2015/16 意甲（完整赛季）", "season"),
    ("indian_super_league_2021_22", "Indian Super League 2021/22 (complete season)", "2021/22 印度超级联赛（完整赛季）", "season"),
    ("world_cup_2018", "2018 World Cup (complete tournament)", "2018 世界杯（完整赛事）", "season"),
    ("world_cup_2022", "2022 World Cup (complete tournament)", "2022 世界杯（完整赛事）", "season"),
    ("euro_2020", "UEFA Euro 2020 (complete tournament)", "2020 欧洲杯（完整赛事）", "season"),
    ("euro_2024", "UEFA Euro 2024 (complete tournament)", "2024 欧洲杯（完整赛事）", "season"),
    ("copa_america_2024", "Copa America 2024 (complete tournament)", "2024 美洲杯（完整赛事）", "season"),
    ("afcon_2023", "AFCON 2023 (complete tournament)", "2023 非洲杯（完整赛事）", "season"),
    ("league", "All complete league seasons", "联赛（完整赛季合计）", "category"),
    ("champions_league", "UEFA Champions League (no complete season in Open Data)", "欧冠（开放数据无完整赛季）", "category"),
    ("world_cup", "World Cups 2018 + 2022", "世界杯（2018+2022）", "category"),
    ("national_team_other", "Other senior national-team tournaments", "国家队其他比赛", "category"),
    ("overall", "Overall dataset (all matches)", "全部数据总体", "aggregate"),
]

RAW_METRICS = [
    "goals",
    "assists",
    "shots",
    "shots_on_target",
    "penalties",
    "penalty_goals",
    "npg",
    "xg",
    "npxg",
    "xg_best",
    "npxg_best",
    "xa",
    "xa_best",
    "key_passes",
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
    "carries",
    "carries_under_pressure",
    "progressive_carries",
    "carries_final_third",
    "carries_into_box",
    "dribbles_attempted",
    "dribbles_completed",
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


def scope_mask(frame, scope, flag_column=None):
    column = flag_column if flag_column is not None else f"scope_{scope}"
    if column not in frame.columns:
        raise KeyError(f"Missing scope column: {column}")
    return frame[column].astype(int) == 1


def mode_value(series, default="Unknown"):
    values = [str(v) for v in series.dropna().tolist() if str(v).strip()]
    if not values:
        return default
    return Counter(values).most_common(1)[0][0]


def add_model_columns(player_match, shots):
    shots = shots.copy()
    shots["xg_best_nonpenalty"] = shots["xg_best"].where(shots["is_penalty"] == 0, 0.0)
    shooter = (
        shots.groupby(["match_id", "player_id"], as_index=False)
        .agg(xg_best=("xg_best", "sum"), npxg_best=("xg_best_nonpenalty", "sum"))
    )
    key_passes = (
        shots.dropna(subset=["key_pass_event_id"])
        .drop_duplicates(["match_id", "key_pass_event_id"])
        .groupby(["match_id", "key_pass_player_id"], as_index=False)
        .size()
        .rename(columns={"key_pass_player_id": "player_id", "size": "key_passes"})
    )
    passer = (
        shots.dropna(subset=["key_pass_player_id"])
        .groupby(["match_id", "key_pass_player_id"], as_index=False)
        .agg(xa_best=("xg_best", "sum"))
        .rename(columns={"key_pass_player_id": "player_id"})
    )
    for frame in [shooter, key_passes, passer]:
        frame["match_id"] = frame["match_id"].astype(str)
        frame["player_id"] = frame["player_id"].astype(int)
    player_match = player_match.copy()
    player_match["match_id"] = player_match["match_id"].astype(str)
    player_match["player_id"] = player_match["player_id"].astype(int)
    player_match = player_match.drop(columns=["key_passes"], errors="ignore")
    player_match = player_match.merge(shooter, on=["match_id", "player_id"], how="left")
    player_match = player_match.merge(key_passes, on=["match_id", "player_id"], how="left")
    player_match = player_match.merge(passer, on=["match_id", "player_id"], how="left")
    for column in ["xg_best", "npxg_best", "xa_best", "key_passes"]:
        player_match[column] = player_match[column].fillna(0.0)
    return player_match


def summarize_subset(subset):
    """Sum counters, compute per-90 and derived high-order ratios."""
    output = {
        "appearances": int(len(subset)),
        "starts": int(subset["started"].sum()),
        "minutes": float(subset["minutes"].sum()),
    }
    for metric in RAW_METRICS:
        if metric in subset.columns:
            output[metric] = float(pd.to_numeric(subset[metric], errors="coerce").fillna(0).sum())
        else:
            output[metric] = 0.0
    total_minutes = output["minutes"]
    for metric in RAW_METRICS:
        output[f"p90_{metric}"] = (
            90.0 * output[metric] / total_minutes if total_minutes > 0 else np.nan
        )

    def ratio(numerator, denominator):
        return (
            100.0 * output[numerator] / output[denominator]
            if output[denominator] > 0
            else np.nan
        )

    output["pass_pct"] = ratio("passes_completed", "passes")
    output["progressive_pass_pct"] = ratio("progressive_passes", "passes")
    output["final_third_pass_pct"] = ratio("final_third_passes", "passes")
    output["pass_into_box_pct"] = ratio("passes_into_box", "passes")
    output["cross_pct"] = ratio("crosses", "passes")
    output["pass_under_pressure_pct"] = ratio(
        "passes_completed_under_pressure", "passes_under_pressure"
    )
    output["dribble_pct"] = ratio("dribbles_completed", "dribbles_attempted")
    output["tackle_pct"] = ratio("tackles_won", "tackles")
    output["interception_pct"] = ratio("interceptions_won", "interceptions")
    output["shot_accuracy_pct"] = ratio("shots_on_target", "shots")
    output["conversion_pct"] = ratio("goals", "shots")
    output["xg_per_shot"] = (
        output["xg"] / output["shots"] if output["shots"] > 0 else np.nan
    )
    non_penalty_shots = output["shots"] - output["penalties"]
    output["npxg_per_shot"] = (
        output["npxg"] / non_penalty_shots if non_penalty_shots > 0 else np.nan
    )
    output["xa_per_pass"] = (
        output["xa"] / output["passes"] if output["passes"] > 0 else np.nan
    )
    output["goals_minus_xg"] = output["goals"] - output["xg"]
    output["npg_minus_npxg"] = output["npg"] - output["npxg"]
    output["p90_goals_minus_xg"] = (
        90.0 * output["goals_minus_xg"] / total_minutes if total_minutes > 0 else np.nan
    )
    output["p90_npg_minus_npxg"] = (
        90.0 * output["npg_minus_npxg"] / total_minutes if total_minutes > 0 else np.nan
    )
    return output


def aggregate_scope(player_match, matches, scope, label, label_zh, scope_type):
    subset_all = player_match[scope_mask(player_match, scope)].copy()
    if subset_all.empty:
        return []
    match_subset = matches[scope_mask(matches, scope)].copy()
    scope_matches = int(match_subset["match_id"].nunique())
    rows = []
    for player_id, group in subset_all.groupby("player_id", sort=False):
        team_names = sorted(set(group["team_name"].dropna().astype(str)))
        team_matches = int(
            match_subset[
                match_subset["home_team"].isin(team_names)
                | match_subset["away_team"].isin(team_names)
            ]["match_id"].nunique()
        )
        actual_name = mode_value(
            group.get("player_name", pd.Series(dtype=str)), str(player_id)
        )
        row = {
            "player": TARGET_PLAYERS.get(int(player_id), actual_name),
            "player_name": actual_name,
            "player_id": int(player_id),
            "team_name": "; ".join(team_names),
            "position": mode_value(group.get("position", pd.Series(dtype=str))),
            "position_group": mode_value(group.get("position_group", pd.Series(dtype=str))),
            "season_keys": "; ".join(sorted(set(group["season_key"].dropna().astype(str)))),
            "scope": scope,
            "scope_label": label,
            "scope_label_zh": label_zh,
            "scope_type": scope_type,
            "scope_matches": scope_matches,
            "team_matches": team_matches,
        }
        row.update(summarize_subset(group))
        rows.append(row)
    return rows


def aggregate_player(player_match, matches, player_id, scope, label):
    rows = aggregate_scope(player_match, matches, scope, label, label, "season")
    for row in rows:
        if row["player_id"] == player_id:
            return row
    return None


PERCENTILE_METRICS = [
    ("p90_npg", "非点球进球/90", "higher"),
    ("p90_npxg", "非点球 xG/90", "higher"),
    ("p90_xa", "xA/90", "higher"),
    ("p90_shots", "射门/90", "higher"),
    ("p90_key_passes", "关键传球/90", "higher"),
    ("p90_progressive_passes", "推进传球/90", "higher"),
    ("p90_passes_into_box", "传入禁区/90", "higher"),
    ("p90_progressive_carries", "推进带球/90", "higher"),
    ("p90_dribbles_completed", "成功过人/90", "higher"),
    ("p90_pressures", "压迫/90", "higher"),
    ("p90_tackles_won", "抢断成功/90", "higher"),
    ("p90_interceptions", "拦截/90", "higher"),
    ("p90_blocks", "封堵/90", "higher"),
    ("p90_clearances", "解围/90", "higher"),
    ("pass_pct", "传球成功率", "higher"),
    ("pass_under_pressure_pct", "受压传球成功率", "higher"),
    ("conversion_pct", "射门转化率", "higher"),
    ("p90_dispossessed", "被抢断/90", "lower"),
    ("p90_miscontrols", "停球失误/90", "lower"),
    ("p90_aerials_lost", "争顶失败/90", "lower"),
    ("p90_fouls_committed", "犯规/90", "lower"),
]


def plot_percentile_profile(player_scope_stats, out_csv, out_path):
    """Percentile ranks of the two targets among La Liga outfield regulars."""
    laliga = player_scope_stats[player_scope_stats["scope"] == "laliga_2015_16"].copy()
    peers = laliga[
        (laliga["minutes"] >= 900) & (laliga["position_group"] == "FW")
    ].copy()
    if len(peers) < 20:
        print("Not enough La Liga forward peers for percentile profile")
        return
    rows = []
    for player in ["Lionel Messi", "Cristiano Ronaldo"]:
        target = laliga[laliga["player"] == player]
        if target.empty:
            continue
        target = target.iloc[0]
        for column, label, direction in PERCENTILE_METRICS:
            value = target.get(column, np.nan)
            if pd.isna(value) or column not in peers.columns:
                continue
            peer_values = pd.to_numeric(peers[column], errors="coerce").dropna()
            if peer_values.empty:
                continue
            raw_pct = (peer_values <= float(value)).mean() * 100.0
            better_pct = raw_pct if direction == "higher" else 100.0 - raw_pct
            rows.append(
                {
                    "scope": "laliga_2015_16",
                    "player": player,
                    "metric": column,
                    "metric_label": label,
                    "direction": direction,
                    "value": float(value),
                    "raw_percentile": raw_pct,
                    "better_percentile": better_pct,
                    "peer_sample": int(len(peer_values)),
                }
            )
    profile = pd.DataFrame(rows)
    profile.to_csv(out_csv, index=False)

    metrics = [(c, label) for c, label, _ in PERCENTILE_METRICS]
    positions = np.arange(len(metrics))
    height = 0.38
    fig, ax = plt.subplots(figsize=(10, 8.5))
    for offset, player in [(-height / 2, "Lionel Messi"), (height / 2, "Cristiano Ronaldo")]:
        subset = profile[profile["player"] == player].set_index("metric")
        values = [float(subset.loc[c, "better_percentile"]) if c in subset.index else np.nan
                  for c, _ in metrics]
        ax.barh(
            positions + offset,
            values,
            height,
            label=PLAYER_LABELS[player],
            color=PLAYER_COLORS[player],
        )
        for y, value in zip(positions + offset, values):
            if np.isfinite(value):
                ax.text(value + 1, y, f"{value:.0f}", va="center", fontsize=7)
    ax.set_yticks(positions)
    ax.set_yticklabels(
        [label + (" ↓" if direction == "lower" else "") for _, label, direction in PERCENTILE_METRICS],
        fontsize=8,
    )
    ax.set_xlim(0, 108)
    ax.set_xlabel("在 2015/16 西甲前锋中的百分位（≥900 分钟）；越高越好")
    ax.set_title("完整赛季百分位画像：梅西 vs C罗")
    ax.invert_yaxis()
    ax.grid(axis="x", alpha=0.25)
    ax.legend(
        fontsize=8,
        loc="upper center",
        bbox_to_anchor=(0.5, -0.09),
        ncol=2,
        frameon=False,
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=160, bbox_inches="tight")
    plt.close(fig)


def plot_per90(comparison, out_path):
    laliga = comparison[comparison["scope"] == "laliga_2015_16"]
    metrics = [
        ("p90_npg", "非点球进球"),
        ("p90_npxg", "非点球 xG（StatsBomb）"),
        ("p90_xa", "xA（StatsBomb）"),
        ("p90_shots", "射门"),
        ("p90_progressive_passes", "推进传球"),
        ("p90_final_third_passes", "前场三区传球"),
        ("p90_passes_into_box", "传入禁区"),
        ("p90_progressive_carries", "推进带球"),
        ("p90_dribbles_completed", "成功过人"),
        ("p90_pressures", "压迫"),
    ]
    fig, axes = plt.subplots(2, 5, figsize=(18, 7))
    for ax, (column, title) in zip(axes.flat, metrics):
        values = []
        for player in ["Lionel Messi", "Cristiano Ronaldo"]:
            row = laliga[laliga["player"] == player]
            values.append(float(row[column].iloc[0]) if not row.empty else np.nan)
        bars = ax.bar(
            ["梅西", "C罗"],
            values,
            color=[PLAYER_COLORS["Lionel Messi"], PLAYER_COLORS["Cristiano Ronaldo"]],
        )
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("每 90 分钟")
        ax.grid(axis="y", alpha=0.25)
        for bar, value in zip(bars, values):
            if np.isfinite(value):
                ax.text(
                    bar.get_x() + bar.get_width() / 2,
                    value,
                    f"{value:.2f}",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                )
        finite_values = [v for v in values if np.isfinite(v)]
        ax.set_ylim(0, max(finite_values + [0.1]) * 1.22)
    fig.suptitle("梅西 vs C罗：2015/16 西甲完整赛季（每 90 分钟）", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_goals_vs_xg(comparison, out_path):
    laliga = comparison[comparison["scope"] == "laliga_2015_16"]
    metrics = [
        ("goals", "进球"),
        ("npg", "非点球进球"),
        ("xg", "xG（StatsBomb）"),
        ("npxg", "非点球 xG"),
        ("xa", "xA（StatsBomb）"),
    ]
    positions = np.arange(len(metrics))
    width = 0.36
    fig, ax = plt.subplots(figsize=(9, 5))
    for offset, player in [(-width / 2, "Lionel Messi"), (width / 2, "Cristiano Ronaldo")]:
        row = laliga[laliga["player"] == player]
        values = [float(row[column].iloc[0]) for column, _ in metrics]
        bars = ax.bar(
            positions + offset,
            values,
            width,
            label=PLAYER_LABELS[player],
            color=PLAYER_COLORS[player],
        )
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value,
                f"{value:.1f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    ax.set_xticks(positions)
    ax.set_xticklabels([label for _, label in metrics], fontsize=8)
    ax.set_ylabel("完整赛季总量")
    ax.set_title("2015/16 西甲完整赛季：实际产出与预期产出")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_scope_stability(comparison, out_path):
    scopes = [
        ("laliga_2015_16", "2015/16 西甲"),
        ("league", "联赛（完整赛季）"),
        ("champions_league", "欧冠（无完整赛季）"),
        ("world_cup_2018", "2018 世界杯"),
        ("world_cup_2022", "2022 世界杯"),
        ("world_cup", "世界杯合计"),
        ("national_team_other", "国家队其他比赛"),
        ("overall", "全部数据总体"),
    ]
    metrics = [
        ("p90_npg", "每 90 分钟非点球进球"),
        ("p90_xa", "每 90 分钟 xA"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.8))
    for ax, (column, title) in zip(axes, metrics):
        positions = np.arange(len(scopes))
        width = 0.36
        for offset, player in [(-width / 2, "Lionel Messi"), (width / 2, "Cristiano Ronaldo")]:
            values = []
            for scope, _ in scopes:
                row = comparison[
                    (comparison["player"] == player) & (comparison["scope"] == scope)
                ]
                values.append(float(row[column].iloc[0]) if not row.empty else np.nan)
            ax.bar(
                positions + offset,
                values,
                width,
                label=PLAYER_LABELS[player],
                color=PLAYER_COLORS[player],
            )
        ax.set_xticks(positions)
        ax.set_xticklabels([label for _, label in scopes], rotation=20, ha="right", fontsize=7)
        ax.set_title(title)
        ax.set_ylabel("每 90 分钟")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("梅西 vs C罗：联赛 / 欧冠 / 世界杯 / 国家队其他 / 总体（每 90 分钟）")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"))
    args = parser.parse_args()
    args.figures_dir.mkdir(parents=True, exist_ok=True)

    player_match = pd.read_csv(
        args.processed_dir / "player_match_stats.csv", low_memory=False
    )
    shots = pd.read_csv(args.processed_dir / "shots_with_xg.csv", low_memory=False)
    matches = pd.read_csv(args.processed_dir / "matches.csv", low_memory=False)

    player_match = add_model_columns(player_match, shots)

    all_rows = []
    for scope, label, label_zh, scope_type in SCOPES:
        print(f"Aggregating scope: {scope}")
        all_rows.extend(
            aggregate_scope(player_match, matches, scope, label, label_zh, scope_type)
        )
    player_scope_stats = pd.DataFrame(all_rows)
    player_scope_stats.to_csv(
        args.processed_dir / "player_scope_stats.csv", index=False
    )
    player_scope_stats[player_scope_stats["scope_type"] == "season"].to_csv(
        args.processed_dir / "player_season_stats.csv", index=False
    )
    player_scope_stats[player_scope_stats["scope_type"] != "season"].to_csv(
        args.processed_dir / "player_overall_stats.csv", index=False
    )

    comparison = player_scope_stats[
        player_scope_stats["player_id"].isin(TARGET_PLAYERS)
    ].copy()
    comparison.to_csv(args.processed_dir / "player_comparison.csv", index=False)

    # Head-to-head rows only where BOTH target players have data in the same
    # scope. Scopes where only one player appears are deliberately excluded.
    common_scope_counts = comparison.groupby("scope")["player_id"].nunique()
    common_scopes = common_scope_counts[
        common_scope_counts == len(TARGET_PLAYERS)
    ].index
    comparison[comparison["scope"].isin(common_scopes)].to_csv(
        args.processed_dir / "player_comparison_common.csv", index=False
    )

    # Scope metadata, useful for reading the tables.
    scope_rows = []
    for scope, label, label_zh, scope_type in SCOPES:
        mask = scope_mask(matches, scope)
        subset = matches[mask]
        scope_rows.append(
            {
                "scope": scope,
                "scope_label": label,
                "scope_label_zh": label_zh,
                "scope_type": scope_type,
                "competitions": "; ".join(
                    sorted(subset["competition"].dropna().astype(str).unique())
                ),
                "season_keys": "; ".join(
                    sorted(subset["season_key"].dropna().astype(str).unique())
                ),
                "matches": int(subset["match_id"].nunique()),
                "shots": int(subset["n_shots"].sum()),
                "goals": int(subset["n_goals"].sum()),
                "date_min": subset["match_date"].min(),
                "date_max": subset["match_date"].max(),
            }
        )
    pd.DataFrame(scope_rows).to_csv(
        args.processed_dir / "scope_metadata.csv", index=False
    )

    laliga = comparison[comparison["scope"] == "laliga_2015_16"]
    columns = [
        "player",
        "team_name",
        "position_group",
        "appearances",
        "starts",
        "minutes",
        "goals",
        "npg",
        "assists",
        "shots",
        "xg",
        "npxg",
        "xa",
        "xg_best",
        "npxg_best",
        "xa_best",
        "p90_npg",
        "p90_npxg",
        "p90_xa",
        "p90_progressive_passes",
        "p90_final_third_passes",
        "p90_passes_into_box",
        "p90_progressive_carries",
        "p90_dribbles_completed",
        "p90_pressures",
        "p90_tackles_won",
    ]
    print("La Liga 2015/16 complete-season summary:")
    print(laliga[columns].to_string(index=False, float_format=lambda x: f"{x:.2f}"))

    plot_percentile_profile(
        player_scope_stats,
        args.processed_dir / "player_percentile_profile.csv",
        args.figures_dir / "player_percentile_profile.png",
    )
    plot_per90(comparison, args.figures_dir / "player_per90_laliga.png")
    plot_goals_vs_xg(comparison, args.figures_dir / "player_laliga_goals_xg.png")
    plot_scope_stability(comparison, args.figures_dir / "player_scope_stability.png")
    print(f"Wrote {args.processed_dir / 'player_scope_stats.csv'}")
    print(f"Wrote {args.processed_dir / 'player_season_stats.csv'}")
    print(f"Wrote {args.processed_dir / 'player_overall_stats.csv'}")
    print(f"Wrote figures to {args.figures_dir}")


if __name__ == "__main__":
    main()
