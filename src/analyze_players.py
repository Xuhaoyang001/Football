#!/usr/bin/env python3
"""Build Messi / Ronaldo comparison tables and figures.

Player xG/xA from our model use match-grouped out-of-fold predictions from
train_xg.py. StatsBomb xG is kept as the provider benchmark. All per-90 values
use the actual on-pitch minutes reconstructed from the lineup intervals.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TARGET_PLAYERS = {
    5503: "Lionel Messi",
    5207: "Cristiano Ronaldo",
}
PLAYER_COLORS = {
    "Lionel Messi": "#4C78A8",
    "Cristiano Ronaldo": "#E45756",
}

# scope key, label, player-row filter column (or custom callable below)
SCOPES = [
    ("laliga_2015_16", "La Liga 2015/16", "scope_laliga_2015_16"),
    ("clasico", "El Clasico 2009/10-2017/18", "scope_clasico"),
    ("world_cup", "World Cup 2018 + 2022", "scope_world_cup"),
    ("world_cup_2018", "World Cup 2018", None),
    ("world_cup_2022", "World Cup 2022", None),
    ("all_selected", "All selected matches", None),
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
    "xa",
    "xg_best",
    "npxg_best",
    "xa_best",
    "key_passes",
    "passes",
    "passes_completed",
    "progressive_passes",
    "final_third_passes",
    "passes_into_box",
    "carries",
    "progressive_carries",
    "carries_into_box",
    "dribbles_attempted",
    "dribbles_completed",
    "box_actions",
    "turnovers",
    "pressures",
    "ball_recoveries",
    "fouls_won",
    "fouls_committed",
]


def scope_mask(frame, scope, flag_column=None):
    if scope == "laliga_2015_16":
        return frame["scope_laliga_2015_16"] == 1
    if scope == "clasico":
        return frame["scope_clasico"] == 1
    if scope == "world_cup":
        return frame["scope_world_cup"] == 1
    if scope == "world_cup_2018":
        return (frame["scope_world_cup"] == 1) & (frame["season"].astype(str) == "2018")
    if scope == "world_cup_2022":
        return (frame["scope_world_cup"] == 1) & (frame["season"].astype(str) == "2022")
    if scope == "all_selected":
        return pd.Series(True, index=frame.index)
    raise ValueError(scope)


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


def aggregate_player(player_match, matches, player_id, scope, label):
    player_rows = player_match[player_match["player_id"] == player_id]
    subset = player_rows[scope_mask(player_rows, scope)].copy()
    if subset.empty:
        return None
    match_subset = matches[scope_mask(matches, scope)].copy()
    team_names = set(subset["team_name"].dropna().unique())
    team_matches = match_subset[
        match_subset["home_team"].isin(team_names)
        | match_subset["away_team"].isin(team_names)
    ]["match_id"].nunique()

    output = {
        "player": TARGET_PLAYERS[player_id],
        "player_id": player_id,
        "scope": scope,
        "scope_label": label,
        "scope_matches": int(match_subset["match_id"].nunique()),
        "team_matches": int(team_matches),
        "appearances": int(len(subset)),
        "starts": int(subset["started"].sum()),
        "minutes": float(subset["minutes"].sum()),
    }
    for metric in RAW_METRICS:
        if metric in subset.columns:
            output[metric] = float(subset[metric].sum())
        else:
            output[metric] = 0.0
    total_minutes = output["minutes"]
    for metric in RAW_METRICS:
        output[f"p90_{metric}"] = (
            90.0 * output[metric] / total_minutes if total_minutes > 0 else np.nan
        )
    output["pass_pct"] = (
        100.0 * output["passes_completed"] / output["passes"]
        if output["passes"] > 0
        else np.nan
    )
    output["dribble_pct"] = (
        100.0 * output["dribbles_completed"] / output["dribbles_attempted"]
        if output["dribbles_attempted"] > 0
        else np.nan
    )
    output["xg_per_shot"] = (
        output["xg"] / output["shots"] if output["shots"] > 0 else np.nan
    )
    non_penalty_shots = output["shots"] - output["penalties"]
    output["npxg_per_shot"] = (
        output["npxg"] / non_penalty_shots if non_penalty_shots > 0 else np.nan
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


def plot_per90(comparison, out_path):
    laliga = comparison[
        (comparison["scope"] == "laliga_2015_16")
    ]
    metrics = [
        ("p90_npg", "Non-penalty goals"),
        ("p90_npxg", "Non-penalty xG (StatsBomb)"),
        ("p90_xa", "xA (StatsBomb)"),
        ("p90_shots", "Shots"),
        ("p90_progressive_passes", "Progressive passes"),
        ("p90_progressive_carries", "Progressive carries"),
        ("p90_dribbles_completed", "Dribbles completed"),
        ("p90_box_actions", "Actions in box"),
    ]
    fig, axes = plt.subplots(2, 4, figsize=(15, 7))
    for ax, (column, title) in zip(axes.flat, metrics):
        values = []
        for player in ["Lionel Messi", "Cristiano Ronaldo"]:
            row = laliga[laliga["player"] == player]
            values.append(float(row[column].iloc[0]) if not row.empty else np.nan)
        bars = ax.bar(
            ["Messi", "Ronaldo"],
            values,
            color=[PLAYER_COLORS["Lionel Messi"], PLAYER_COLORS["Cristiano Ronaldo"]],
        )
        ax.set_title(title, fontsize=10)
        ax.set_ylabel("Per 90 minutes")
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
        ax.set_ylim(0, max([v for v in values if np.isfinite(v)] + [0.1]) * 1.22)
    fig.suptitle("Messi vs Ronaldo, La Liga 2015/16 (per 90 minutes)", fontsize=14)
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_goals_vs_xg(comparison, out_path):
    laliga = comparison[comparison["scope"] == "laliga_2015_16"]
    metrics = [
        ("goals", "Goals"),
        ("npg", "Non-penalty goals"),
        ("xg", "xG (StatsBomb)"),
        ("npxg", "Non-penalty xG"),
        ("xa", "xA (StatsBomb)"),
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
            label=player,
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
    ax.set_xticklabels([label for _, label in metrics])
    ax.set_ylabel("Total over the season")
    ax.set_title("La Liga 2015/16: output vs expected output")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def plot_scope_stability(comparison, out_path):
    scopes = [
        ("laliga_2015_16", "La Liga 15/16"),
        ("clasico", "El Clasico"),
        ("world_cup", "World Cup"),
    ]
    metrics = [
        ("p90_npg", "Non-penalty goals per 90"),
        ("p90_xa", "xA per 90"),
    ]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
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
                label=player,
                color=PLAYER_COLORS[player],
            )
        ax.set_xticks(positions)
        ax.set_xticklabels([label for _, label in scopes])
        ax.set_title(title)
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("Messi vs Ronaldo across the three selected samples (per 90)")
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    fig.savefig(out_path, dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--processed-dir", type=Path, default=Path("data/processed")
    )
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"))
    args = parser.parse_args()
    args.figures_dir.mkdir(parents=True, exist_ok=True)

    player_match = pd.read_csv(args.processed_dir / "player_match_stats.csv")
    shots = pd.read_csv(args.processed_dir / "shots_with_xg.csv")
    matches = pd.read_csv(args.processed_dir / "matches.csv")

    player_match = add_model_columns(player_match, shots)

    rows = []
    for player_id in TARGET_PLAYERS:
        for scope, label, _ in SCOPES:
            row = aggregate_player(player_match, matches, player_id, scope, label)
            if row is not None:
                rows.append(row)
    comparison = pd.DataFrame(rows)
    comparison.to_csv(args.processed_dir / "player_comparison.csv", index=False)

    # A small scope metadata file, useful for reading the tables.
    scope_rows = []
    for scope, label, _ in SCOPES:
        mask = scope_mask(matches, scope)
        subset = matches[mask]
        scope_rows.append(
            {
                "scope": scope,
                "scope_label": label,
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
        "p90_progressive_carries",
        "p90_dribbles_completed",
        "p90_box_actions",
    ]
    print("La Liga 2015/16 summary:")
    print(laliga[columns].to_string(index=False, float_format=lambda x: f"{x:.2f}"))

    plot_per90(comparison, args.figures_dir / "player_per90_laliga.png")
    plot_goals_vs_xg(comparison, args.figures_dir / "player_laliga_goals_xg.png")
    plot_scope_stability(comparison, args.figures_dir / "player_scope_stability.png")
    print(f"Wrote {args.processed_dir / 'player_comparison.csv'}")
    print(f"Wrote figures to {args.figures_dir}")


if __name__ == "__main__":
    main()
