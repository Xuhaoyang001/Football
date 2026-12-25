#!/usr/bin/env python3
"""Validate the extended shot tables and the trained cross-provider xG outputs."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def ece(y_true, probability, n_bins: int = 10):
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


def check_scores(observed, prefix, row, label, tolerance=1e-8):
    for metric in ["log_loss", "brier", "auc", "ece"]:
        expected = float(row[f"{prefix}_{metric}"])
        require(
            abs(float(observed[metric]) - expected) <= tolerance,
            f"{label} {metric}: {observed[metric]} != {expected}",
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data/model"))
    parser.add_argument("--results-dir", type=Path, default=Path("results/xg_extended"))
    parser.add_argument("--figures-dir", type=Path, default=Path("figures/xg_extended"))
    args = parser.parse_args()
    processed = args.data_dir / "processed"

    league = pd.read_csv(processed / "league_shots.csv", low_memory=False)
    intl = pd.read_csv(processed / "statsbomb_international_shots.csv", low_memory=False)
    league_cov = pd.read_csv(args.results_dir / "extended_league_coverage.csv")
    wc_cov = pd.read_csv(args.results_dir / "extended_world_cup_coverage.csv")
    other_cov = pd.read_csv(args.results_dir / "extended_national_team_other_coverage.csv")
    summary = json.loads((args.results_dir / "extended_dataset_summary.json").read_text(encoding="utf-8"))

    # ---- Source tables ----
    require(len(league) == 421077, f"league shots {len(league)}")
    require(league["match_id"].nunique() == 16666, "league match count")
    require(league["league"].nunique() == 5, "league count")
    require(int(league["is_goal"].sum()) == 45008, "league goal count")
    require(int(league["is_own_goal"].sum()) == 1366, "league own-goal count")
    require(int(league["is_own_goal"].eq(0).sum()) == 419711, "league model-eligible shot count")
    require(not league.duplicated(["league", "match_id", "shot_id"]).any(), "duplicate Understat shot id")
    require(league["xg"].between(0, 1).all(), "Understat xG outside [0,1]")
    require(set(league["provider"].unique()) == {"Understat"}, "league provider")
    require(pd.to_numeric(league["distance"], errors="coerce").notna().all(), "league distance missing")
    # Understat x/y must use the same 120 x 80 coordinate scale as StatsBomb.
    dx = 120.0 - league["x"].astype(float) * 120.0
    dy = league["y"].astype(float) * 80.0 - 40.0
    check_dist = np.sqrt(dx**2 + dy**2)
    require(np.allclose(check_dist, league["distance"].astype(float), atol=1e-7), "Understat distance scale")
    require(len(league_cov) == 46, "league coverage rows")
    require(league_cov["complete_for_model"].eq(1).all(), "incomplete league season included")
    require(int(league_cov["matches_included"].sum()) == 16666, "league coverage matches")
    require(int(league_cov["shots"].sum()) == 421077, "league coverage shots")
    expected_seasons = {"Premier League": 10, "La Liga": 10, "Bundesliga": 10, "Serie A": 10, "Ligue 1": 6}
    require(league_cov.groupby("league").size().to_dict() == expected_seasons, "league season counts")
    require(
        not (league_cov["league"].eq("Ligue 1") & league_cov["season"].eq("2019/20")).any(),
        "curtailed Ligue 1 2019/20 season must be excluded",
    )
    require(
        not (league["league"].eq("Ligue_1") & league["season"].eq(2019)).any(),
        "curtailed Ligue 1 2019/20 shots must not be in the raw model table",
    )
    require(
        league_cov["matches_included"].eq(league_cov["matches_expected_official_played"]).all()
        and league_cov["scheduled_league_matches"].eq(league_cov["matches_expected_official_played"]).all(),
        "only fully played league seasons may be included",
    )
    l1_2023 = league_cov.loc[league_cov["league"].eq("Ligue 1") & league_cov["season"].eq("2023/24")].iloc[0]
    require(int(l1_2023["matches_included"]) == 306 and int(l1_2023["scheduled_league_matches"]) == 306, "Ligue 1 2023/24 18-team completed season")

    require(len(intl) == 7622, f"StatsBomb international shots {len(intl)}")
    require(intl["match_id"].nunique() == 314, "StatsBomb international match count")
    require(int(intl["is_goal"].sum()) == 748, "StatsBomb goal count")
    require(not intl["event_id"].duplicated().any(), "duplicate StatsBomb event id")
    require(intl["statsbomb_xg"].between(0, 1).all(), "StatsBomb xG outside [0,1]")
    require(intl["period"].le(4).all(), "shootout period unexpectedly included")
    require(set(intl["provider"].unique()) == {"StatsBomb"}, "international provider")
    require(intl["category"].value_counts().to_dict() == {"national_team_other": 4502, "world_cup": 3120}, "StatsBomb category split")
    require(intl["edition_complete"].eq(1).all(), "incomplete international edition included")

    expected_wc = {"world_cup_2018", "world_cup_2022"}
    require(len(wc_cov) == 2 and set(wc_cov["season_key"]) == expected_wc, "World Cup edition coverage")
    require(int(wc_cov["matches"].sum()) == 128 and int(wc_cov["shots"].sum()) == 3120, "World Cup coverage totals")
    require(wc_cov["edition_complete"].eq(1).all(), "World Cup coverage includes an incomplete edition")
    require(len(other_cov) == 4 and other_cov["edition_complete"].eq(1).all(), "national other tournaments coverage")
    require(int(other_cov["matches"].sum()) == 186 and int(other_cov["shots"].sum()) == 4502, "national other coverage totals")
    require(set(other_cov["season_key"]) == {"euro_2020", "afcon_2023", "euro_2024", "copa_america_2024"}, "other tournament set")
    require(summary["league_shots"] == 421077 and summary["statsbomb_international_shots"] == 7622, "dataset summary counts")
    require(summary["league_seasons"] == 46, "dataset summary season count")
    require(summary["league_own_goals_kept_in_raw_but_excluded_from_model"] == 1366, "dataset summary own goals")
    require(
        summary["excluded_incomplete_league_seasons"]
        == [
            {
                "league": "Ligue 1",
                "season": "2019/20",
                "matches_available": 279,
                "matches_required_for_complete_season": 380,
            }
        ],
        "incomplete-season exclusion audit",
    )
    require(summary["world_cup_editions"] == 2 and summary["national_other_editions"] == 4, "dataset summary edition counts")

    # ---- Model outputs ----
    pred = pd.read_csv(processed / "extended_shots_with_xg.csv", low_memory=False)
    metrics = pd.read_csv(args.results_dir / "extended_model_metrics.csv")
    selection = json.loads((args.results_dir / "extended_model_selection.json").read_text(encoding="utf-8"))
    scope = pd.read_csv(args.results_dir / "extended_model_metrics_by_scope.csv")
    edition = pd.read_csv(args.results_dir / "extended_model_metrics_by_edition.csv")
    provider_source = pd.read_csv(args.results_dir / "extended_provider_metrics_by_source.csv")
    test = pd.read_csv(args.results_dir / "extended_test_predictions.csv", low_memory=False)
    calibration = pd.read_csv(args.results_dir / "extended_calibration.csv")
    importance = pd.read_csv(args.results_dir / "extended_feature_importance.csv")
    intervals = pd.read_csv(args.results_dir / "extended_test_metric_confidence_intervals.csv")

    require(len(pred) == 427333, f"model shots {len(pred)}")
    require(pred["shot_uid"].nunique() == len(pred), "duplicate model shot_uid")
    require(int(pred["is_goal"].sum()) == 45756, "model goal count")
    require(pred["match_group"].nunique() == 16980, "model match count")
    require(pred["provider"].value_counts().to_dict() == {"Understat": 419711, "StatsBomb": 7622}, "model provider split")
    require(
        not (pred["provider"].eq("Understat") & pred["scope_key"].eq("ligue_1_2019_20")).any(),
        "curtailed Ligue 1 2019/20 shots must not be in the modeled table",
    )
    require(not pred[["distance", "angle_deg", "abs_y", "body_part", "play_type"]].isna().any().any(), "prediction features missing")
    candidates = selection["candidate_models"]
    require(set(candidates) == {"logistic", "rf", "hgb", "dummy"}, "candidate model keys")
    for name in candidates + ["best"]:
        col = f"xg_{name}"
        require(col in pred.columns, f"missing {col}")
        require(pred[col].between(0, 1).all(), f"{col} outside [0,1]")
    require(pred["xg_best_model"].eq(selection["best_model"]).all(), "xg_best_model")
    require(np.allclose(pred["xg_best"].to_numpy(), pred[f"xg_{selection['best_model']}"].to_numpy()), "xg_best mismatch")

    holdout_mask = pred["scope_key"].eq("world_cup_2022").to_numpy()
    train_mask = ~holdout_mask
    require(int(holdout_mask.sum()) == 1453, "holdout shot count")
    require(pred.loc[holdout_mask, "match_group"].nunique() == 64, "holdout match count")
    require(int(train_mask.sum()) == 425880, "training shot count")
    require(pred.loc[train_mask, "match_group"].nunique() == 16916, "training match count")
    require((pred.loc[holdout_mask, "xg_source"] == "2022_world_cup_holdout").all(), "holdout xg_source")
    require((pred.loc[train_mask, "xg_source"] == "training_pool_oof").all(), "training xg_source")
    require(set(pred.loc[train_mask, "cv_fold"].unique()) == {1, 2, 3, 4, 5}, "cv fold values")
    require(pred.loc[holdout_mask, "cv_fold"].eq(-1).all(), "holdout cv_fold")
    require((pred.loc[train_mask].groupby("match_group")["cv_fold"].nunique() == 1).all(), "match spans folds")

    require(len(metrics) == 5, "model metrics rows")
    require(set(metrics["model_key"]) == set(candidates) | {"provider"}, "metric model keys")
    trained = metrics.loc[metrics["model_key"].isin(candidates)]
    best_by_cv = trained.loc[trained["cv_log_loss"].idxmin(), "model_key"]
    require(best_by_cv == selection["best_model"], "best model is not minimum CV log loss")
    require(selection["train_shots"] == 425880 and selection["holdout_shots"] == 1453, "selection counts")
    require(selection["train_matches"] == 16916 and selection["holdout_matches"] == 64, "selection match counts")
    require(selection["data"]["league_shots"] == 419711 and selection["data"]["league_seasons"] == 46, "selection league scope")
    require(selection["data"]["own_goals_excluded"] == 1366, "selection own-goal count")
    require(selection["folds"] == 5, "selection folds")
    for name in candidates:
        row = metrics.loc[metrics["model_key"].eq(name)].iloc[0]
        check_scores(scores(pred.loc[train_mask, "is_goal"], pred.loc[train_mask, f"xg_{name}"]), "cv", row, f"{name} cv")
        check_scores(scores(pred.loc[holdout_mask, "is_goal"], pred.loc[holdout_mask, f"xg_{name}"]), "holdout", row, f"{name} holdout")
    prow = metrics.loc[metrics["model_key"].eq("provider")].iloc[0]
    check_scores(scores(pred.loc[train_mask, "is_goal"], pred.loc[train_mask, "xg_provider"]), "cv", prow, "provider cv")
    check_scores(scores(pred.loc[holdout_mask, "is_goal"], pred.loc[holdout_mask, "xg_provider"]), "holdout", prow, "provider holdout")

    require(len(test) == 1453, "test prediction row count")
    require(test["xg_source"].eq("2022_world_cup_holdout").all(), "test rows not from holdout")
    require(np.allclose(test["xg_best"].to_numpy(), pred.loc[holdout_mask, "xg_best"].to_numpy()), "test predictions differ from full table")

    require(len(edition) == 52, f"edition metrics rows {len(edition)}")
    require(int(edition["shots"].sum()) == 427333, "edition shots sum")
    require(edition["evaluation"].value_counts().to_dict() == {"cv_oof": 51, "holdout": 1}, "edition evaluation split")
    holdout_edition = edition.loc[edition["evaluation"].eq("holdout")].iloc[0]
    require(holdout_edition["scope_key"] == "world_cup_2022" and int(holdout_edition["shots"]) == 1453, "holdout edition row")
    require(len(scope) == 10, f"scope rows {len(scope)}")
    require(int(scope.loc[scope["scope_key"].eq("overall_cv"), "shots"].iloc[0]) == 425880, "scope overall_cv shots")
    require(int(scope.loc[scope["scope_key"].eq("overall_holdout"), "shots"].iloc[0]) == 1453, "scope holdout shots")
    require(int(scope.loc[scope["scope_key"].eq("league"), "shots"].iloc[0]) == 419711, "scope league shots")
    require(int(scope.loc[scope["scope_key"].eq("world_cup_cv"), "shots"].iloc[0]) == 1667, "scope world cup train shots")
    require(int(scope.loc[scope["scope_key"].eq("national_team_other"), "shots"].iloc[0]) == 4502, "scope other shots")
    require(len(provider_source) == 2 and int(provider_source["shots"].sum()) == 427333, "provider source metrics")
    require(len(calibration) == 8 and int(calibration["n"].sum()) == 1453, "calibration bins")
    require(set(importance["feature"]) == set(selection["features"]), "importance features")
    require(len(intervals) == 12, "confidence interval rows")
    require((intervals["ci_low"] < intervals["ci_high"]).all(), "confidence interval ordering")
    require((intervals["ci_low"] <= intervals["value"]).all() and (intervals["value"] <= intervals["ci_high"]).all(), "CI contains estimate")

    for name in [
        "extended_model_metrics.csv", "extended_model_selection.json",
        "extended_model_metrics_by_scope.csv", "extended_model_metrics_by_edition.csv",
        "extended_provider_metrics_by_source.csv", "extended_test_predictions.csv",
        "extended_test_metric_confidence_intervals.csv", "extended_calibration.csv",
        "extended_feature_importance.csv",
    ]:
        require((args.results_dir / name).is_file(), f"missing result {name}")
    for name in [
        "extended_model_comparison.png", "extended_calibration.png",
        "extended_feature_importance.png", "extended_scope_comparison.png",
    ]:
        require((args.figures_dir / name).is_file() and (args.figures_dir / name).stat().st_size > 10000, f"missing figure {name}")

    print(f"year_blocks: league={len(league_cov)}; world_cup={len(wc_cov)}; national_other={len(other_cov)}")
    print(f"shots={len(pred)} goals={int(pred['is_goal'].sum())} train={int(train_mask.sum())} holdout={int(holdout_mask.sum())}")
    print(f"selected={selection['best_model']} cv_logloss={float(trained.loc[trained['model_key'].eq(selection['best_model']), 'cv_log_loss'].iloc[0]):.6f}")
    print("VALIDATION PASSED")


if __name__ == "__main__":
    main()
