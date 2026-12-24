#!/usr/bin/env python3
"""Validate the generated StatsBomb xG datasets and model outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score


EXPECTED_MATCHES = 1569
EXPECTED_SHOTS = 39783
EXPECTED_GOALS = 4042
EXPECTED_TRAIN_SHOTS = 38330
EXPECTED_TEST_SHOTS = 1453
EXPECTED_TRAIN_MATCHES = 1505
EXPECTED_TEST_MATCHES = 64

MODEL_ROWS = {
    "logistic": "Logistic Regression",
    "rf": "Random Forest",
    "hgb": "HistGradientBoosting",
    "dummy": "Base rate (prior)",
}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def ece(y_true, probability, n_bins=10):
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    bins = np.clip(np.floor(p * n_bins).astype(int), 0, n_bins - 1)
    value = 0.0
    for bin_index in range(n_bins):
        mask = bins == bin_index
        if mask.any():
            value += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    return float(value)


def scores(y_true, probability):
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(probability, dtype=float), 1e-6, 1 - 1e-6)
    return {
        "log_loss": float(log_loss(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "auc": float(roc_auc_score(y, p)),
        "ece": ece(y, p),
    }


def check_scores(observed, expected, label, tolerance=1e-8):
    for metric in ["log_loss", "brier", "auc", "ece"]:
        require(
            abs(float(observed[metric]) - float(expected[metric])) <= tolerance,
            f"{label} {metric} mismatch: {observed[metric]} != {expected[metric]}",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, default=Path("data/model/processed"))
    parser.add_argument("--results-dir", type=Path, default=Path("results"))
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"))
    parser.add_argument("--selected", type=Path, default=Path("data/model/selected_matches.json"))
    args = parser.parse_args()

    required = [
        "matches.csv",
        "shots.csv",
        "player_match_stats.csv",
        "shots_with_xg.csv",
    ]
    for name in required:
        require((args.processed_dir / name).is_file(), f"missing {args.processed_dir / name}")

    matches = pd.read_csv(args.processed_dir / "matches.csv", low_memory=False)
    shots = pd.read_csv(args.processed_dir / "shots.csv", low_memory=False)
    players = pd.read_csv(args.processed_dir / "player_match_stats.csv", low_memory=False)
    model_shots = pd.read_csv(args.processed_dir / "shots_with_xg.csv", low_memory=False)
    selected = json.loads(args.selected.read_text(encoding="utf-8"))

    require(len(matches) == EXPECTED_MATCHES, f"matches: {len(matches)}")
    require(matches["match_id"].nunique() == EXPECTED_MATCHES, "duplicate match_id")
    require(len(selected) == EXPECTED_MATCHES, "selected manifest count changed")
    require(len(shots) == EXPECTED_SHOTS, f"shots: {len(shots)}")
    require(int(shots["is_goal"].sum()) == EXPECTED_GOALS, "goal count")
    require(len(model_shots) == EXPECTED_SHOTS, "model shots row count")
    require(len(players) == 44665, f"player_match_stats rows: {len(players)}")
    require(shots["match_date"].min() >= "2014-01-01", "shot date before 2014")
    require(int(shots["scope_champions_league"].sum()) == 0, "incomplete UCL rows present")
    require(int(shots["is_goal"].isin([0, 1]).all()), "is_goal must be binary")
    require(shots["statsbomb_xg"].between(0, 1).all(), "StatsBomb xG outside [0,1]")
    require(shots["event_id"].duplicated().sum() == 0, "duplicate event_id")

    train_mask = shots["scope_world_cup_2022"].fillna(0).astype(int).to_numpy() == 0
    test_mask = ~train_mask
    require(int(train_mask.sum()) == EXPECTED_TRAIN_SHOTS, "train shots")
    require(int(test_mask.sum()) == EXPECTED_TEST_SHOTS, "test shots")
    require(int(shots.loc[train_mask, "match_id"].nunique()) == EXPECTED_TRAIN_MATCHES, "train matches")
    require(int(shots.loc[test_mask, "match_id"].nunique()) == EXPECTED_TEST_MATCHES, "test matches")
    require(
        int(shots.loc[shots["scope_world_cup_2022"].eq(1), "match_id"].nunique())
        == EXPECTED_TEST_MATCHES,
        "holdout matches",
    )
    require(model_shots["event_id"].equals(shots["event_id"]), "model shot order changed")
    require(
        (model_shots["split"].to_numpy() == np.where(train_mask, "train", "test")).all(),
        "split column",
    )
    require(
        (
            model_shots["xg_source"].to_numpy()
            == np.where(train_mask, "train_pool_oof", "2022_world_cup_holdout")
        ).all(),
        "xg_source column",
    )

    metrics = pd.read_csv(args.results_dir / "model_metrics.csv")
    selection = json.loads((args.results_dir / "model_selection.json").read_text(encoding="utf-8"))
    scope = pd.read_csv(args.results_dir / "model_metrics_by_scope.csv")
    calibration = pd.read_csv(args.results_dir / "calibration.csv")
    importance = pd.read_csv(args.results_dir / "feature_importance.csv")
    intervals = pd.read_csv(args.results_dir / "test_metric_confidence_intervals.csv")
    test_predictions = pd.read_csv(args.results_dir / "test_predictions.csv", low_memory=False)

    require(len(metrics) == 5, "model_metrics rows")
    require(len(scope) == 14, "model_metrics_by_scope rows")
    require(len(test_predictions) == EXPECTED_TEST_SHOTS, "test_predictions rows")
    require(int(scope.loc[scope["scope_key"].eq("overall"), "shots"].iloc[0]) == EXPECTED_SHOTS, "overall scope shots")
    require(selection["best_model"] == "logistic", f"unexpected selected model: {selection['best_model']}")
    require(selection["train_shots"] == EXPECTED_TRAIN_SHOTS, "selection train shots")
    require(selection["test_shots"] == EXPECTED_TEST_SHOTS, "selection test shots")
    require(set(importance["feature"]) == set(selection["features"]), "importance feature set")
    require(importance["feature"].nunique() == len(selection["features"]), "importance row count")

    # The selected model must be the one with the lowest CV log loss among the
    # three trained candidates, using only the training pool.
    trained_metrics = metrics[metrics["model"].isin(MODEL_ROWS.values())].set_index("model")
    best_cv = trained_metrics.loc[list(MODEL_ROWS.values()), "cv_log_loss"].idxmin()
    require(best_cv == selection["best_model_label"], "selection is not lowest CV log loss")
    require(len(trained_metrics) == 4, "training metric rows")

    y = shots["is_goal"].astype(int).to_numpy()
    for name, label in MODEL_ROWS.items():
        column = f"xg_{name}"
        require(column in model_shots.columns, f"missing {column}")
        predicted_train = model_shots.loc[train_mask, column].to_numpy()
        predicted_test = test_predictions[column].to_numpy()
        observed_cv = scores(y[train_mask], predicted_train)
        observed_test = scores(y[test_mask], predicted_test)
        row = metrics.loc[metrics["model"].eq(label)].iloc[0]
        expected_cv = {f"{k}": row[f"cv_{k}"] for k in ["log_loss", "brier", "auc", "ece"]}
        expected_test = {f"{k}": row[f"test_{k}"] for k in ["log_loss", "brier", "auc", "ece"]}
        check_scores(observed_cv, expected_cv, f"{name} CV")
        check_scores(observed_test, expected_test, f"{name} test")

    sb_pred = test_predictions["statsbomb_xg"].to_numpy()
    sb_expected = {
        "log_loss": metrics.loc[metrics["model"].eq("StatsBomb xG (provider)"), "test_log_loss"].iloc[0],
        "brier": metrics.loc[metrics["model"].eq("StatsBomb xG (provider)"), "test_brier"].iloc[0],
        "auc": metrics.loc[metrics["model"].eq("StatsBomb xG (provider)"), "test_auc"].iloc[0],
        "ece": metrics.loc[metrics["model"].eq("StatsBomb xG (provider)"), "test_ece"].iloc[0],
    }
    check_scores(scores(y[test_mask], sb_pred), sb_expected, "StatsBomb test")

    best = selection["best_model"]
    require(model_shots["xg_best_model"].eq(best).all(), "xg_best_model")
    require(
        np.allclose(model_shots["xg_best"].to_numpy(), model_shots[f"xg_{best}"].to_numpy()),
        "xg_best != selected model prediction",
    )

    for name in [
        "model_metrics.csv",
        "model_metrics_by_scope.csv",
        "model_selection.json",
        "test_predictions.csv",
        "test_metric_confidence_intervals.csv",
        "calibration.csv",
        "feature_importance.csv",
    ]:
        require((args.results_dir / name).is_file(), f"missing result {name}")
    for name in ["model_comparison.png", "calibration.png", "feature_importance.png", "season_xg_comparison.png"]:
        require((args.figures_dir / name).is_file() and (args.figures_dir / name).stat().st_size > 10000, f"missing figure {name}")
    require(intervals["ci_low"].lt(intervals["ci_high"]).all(), "confidence interval bounds")
    require(calibration["n"].gt(0).all(), "empty calibration bin")

    print(f"matches={len(matches)} shots={len(shots)} goals={int(shots['is_goal'].sum())}")
    print(f"train_shots={EXPECTED_TRAIN_SHOTS} test_shots={EXPECTED_TEST_SHOTS} selected={best}")
    print(f"test_logloss={trained_metrics.loc[selection['best_model_label'], 'test_log_loss']:.4f}")
    print("VALIDATION PASSED")


if __name__ == "__main__":
    main()
