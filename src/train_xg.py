#!/usr/bin/env python3
"""Compare xG models on the selected StatsBomb matches.

Evaluation design
-----------------
* 5-fold GroupKFold grouped by match_id: all shots from a match stay together.
* Temporal holdout: train on matches before 2019-01-01, test on the 2022 World Cup.
* StatsBomb's own xG is included as an external/reference baseline; it was not
  trained by this script and is not a like-for-like model on our sample.

All predictions for player analysis use match-grouped out-of-fold predictions.
"""
from __future__ import annotations

import argparse
import json
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

RANDOM_STATE = 42
TRAIN_CUTOFF = pd.Timestamp("2019-01-01")

NUMERIC_FEATURES = [
    "distance",
    "angle_deg",
    "abs_y",
    "has_freeze_frame",
    "ff_opponents_in_cone",
    "ff_teammates_in_cone",
    "ff_opponents_close",
    "ff_nearest_opponent",
    "ff_gk_distance_to_goal",
    "ff_gk_x",
    "under_pressure",
    "first_time",
    "deflected",
    "one_on_one",
    "aerial_won",
    "open_goal",
    "follows_dribble",
]
CATEGORICAL_FEATURES = ["shot_type", "body_part", "technique"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

MODEL_LABELS = {
    "logistic": "Logistic Regression",
    "rf": "Random Forest",
    "hgb": "HistGradientBoosting",
    "dummy": "Base rate (prior)",
}


def make_preprocessor():
    numeric = Pipeline(
        [
            ("impute", SimpleImputer(strategy="median", add_indicator=True)),
            ("scale", StandardScaler()),
        ]
    )
    categorical = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        [("num", numeric, NUMERIC_FEATURES), ("cat", categorical, CATEGORICAL_FEATURES)]
    )


def make_model(name: str):
    if name == "logistic":
        # C=3.0 was the best logistic setting in a small match-grouped CV grid.
        estimator = LogisticRegression(C=3.0, max_iter=3000, random_state=RANDOM_STATE)
    elif name == "rf":
        estimator = RandomForestClassifier(
            n_estimators=500,
            min_samples_leaf=10,
            max_depth=None,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
    elif name == "hgb":
        estimator = HistGradientBoostingClassifier(
            max_iter=100,
            learning_rate=0.03,
            max_leaf_nodes=15,
            min_samples_leaf=30,
            l2_regularization=3.0,
            random_state=RANDOM_STATE,
        )
    elif name == "dummy":
        estimator = DummyClassifier(strategy="prior", random_state=RANDOM_STATE)
    else:
        raise ValueError(name)
    return Pipeline([("preprocess", make_preprocessor()), ("model", estimator)])


def metrics(y_true, probability):
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(probability, dtype=float), 1e-6, 1 - 1e-6)
    result = {
        "log_loss": float(log_loss(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan"),
        "ece": float(ece(y, p)),
    }
    return result


def ece(y_true, probability, n_bins=10):
    """Expected calibration error with equal-width probability bins."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    bins = np.clip(np.floor(p * n_bins).astype(int), 0, n_bins - 1)
    value = 0.0
    for bin_index in range(n_bins):
        mask = bins == bin_index
        if mask.any():
            value += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    return float(value)


def calibration_table(y_true, probability, model_name, n_bins=8):
    """Quantile-binned reliability table."""
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    order = np.argsort(p)
    rows = []
    for bin_index, indices in enumerate(np.array_split(order, n_bins)):
        if len(indices) == 0:
            continue
        rows.append(
            {
                "model": model_name,
                "bin": bin_index + 1,
                "n": len(indices),
                "mean_predicted": float(p[indices].mean()),
                "observed_rate": float(y[indices].mean()),
            }
        )
    return rows


def bootstrap_confidence_interval(y_true, probability, metric_fn, n_boot=2000):
    """Percentile bootstrap 95% interval for a probabilistic metric."""
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(probability, dtype=float)
    rng = np.random.default_rng(RANDOM_STATE)
    values = []
    for _ in range(n_boot):
        indices = rng.integers(0, len(y), len(y))
        y_sample = y[indices]
        if metric_fn is roc_auc_score and len(np.unique(y_sample)) < 2:
            continue
        try:
            values.append(metric_fn(y_sample, p[indices]))
        except Exception:
            continue
    if not values:
        return float("nan"), float("nan")
    return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=Path, default=Path("data/processed/shots.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"))
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.figures_dir.mkdir(parents=True, exist_ok=True)
    args.processed_dir.mkdir(parents=True, exist_ok=True)

    warnings.filterwarnings("ignore", category=FutureWarning)
    shots = pd.read_csv(args.shots)
    shots["match_date"] = pd.to_datetime(shots["match_date"])
    X = shots[FEATURES]
    y = shots["is_goal"].astype(int).to_numpy()
    groups = shots["match_id"].to_numpy()

    train_mask = (shots["match_date"] < TRAIN_CUTOFF).to_numpy()
    test_mask = ~train_mask
    print(f"shots: {len(shots)}; train: {train_mask.sum()}; test: {test_mask.sum()}")
    print(
        f"train matches: {shots.loc[train_mask, 'match_id'].nunique()}; "
        f"test matches: {shots.loc[test_mask, 'match_id'].nunique()}"
    )

    model_names = ["logistic", "rf", "hgb", "dummy"]
    oof_predictions = {name: np.zeros(len(shots), dtype=float) for name in model_names}
    cv = GroupKFold(n_splits=5)
    for fold, (train_index, test_index) in enumerate(
        cv.split(X, y, groups), start=1
    ):
        print(f"CV fold {fold}/5")
        for name in model_names:
            pipeline = make_model(name)
            pipeline.fit(X.iloc[train_index], y[train_index])
            oof_predictions[name][test_index] = pipeline.predict_proba(
                X.iloc[test_index]
            )[:, 1]

    # Temporal holdout: train on everything before 2019, test on 2022 World Cup.
    holdout_predictions = {}
    for name in model_names:
        pipeline = make_model(name)
        pipeline.fit(X.loc[train_mask], y[train_mask])
        holdout_predictions[name] = pipeline.predict_proba(X.loc[test_mask])[:, 1]

    statsbomb_test = shots.loc[test_mask, "statsbomb_xg"].to_numpy()
    holdout_predictions["statsbomb"] = statsbomb_test

    rows = []
    for name in model_names:
        cv_scores = metrics(y, oof_predictions[name])
        holdout_scores = metrics(y[test_mask], holdout_predictions[name])
        rows.append(
            {
                "model": MODEL_LABELS[name],
                "cv_log_loss": cv_scores["log_loss"],
                "cv_brier": cv_scores["brier"],
                "cv_auc": cv_scores["auc"],
                "cv_ece": cv_scores["ece"],
                "test_log_loss": holdout_scores["log_loss"],
                "test_brier": holdout_scores["brier"],
                "test_auc": holdout_scores["auc"],
                "test_ece": holdout_scores["ece"],
                "note": "Trained and cross-validated in this project",
            }
        )
    statsbomb_scores = metrics(y[test_mask], statsbomb_test)
    rows.append(
        {
            "model": "StatsBomb xG (provider)",
            "cv_log_loss": np.nan,
            "cv_brier": np.nan,
            "cv_auc": np.nan,
            "cv_ece": np.nan,
            "test_log_loss": statsbomb_scores["log_loss"],
            "test_brier": statsbomb_scores["brier"],
            "test_auc": statsbomb_scores["auc"],
            "test_ece": statsbomb_scores["ece"],
            "note": "External provider model; not trained in this project",
        }
    )
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(args.out_dir / "model_metrics.csv", index=False)
    print("\nModel comparison:")
    print(metrics_df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

    # Choose the model used for player-level xG by cross-validated log loss.
    selectable = ["logistic", "rf", "hgb"]
    best_name = min(
        selectable,
        key=lambda name: metrics(y, oof_predictions[name])["log_loss"],
    )
    best_label = MODEL_LABELS[best_name]
    selection = {
        "best_model": best_name,
        "best_model_label": best_label,
        "criterion": "lowest 5-fold match-grouped CV log loss",
        "train_cutoff": str(TRAIN_CUTOFF.date()),
        "train_shots": int(train_mask.sum()),
        "test_shots": int(test_mask.sum()),
        "train_matches": int(shots.loc[train_mask, "match_id"].nunique()),
        "test_matches": int(shots.loc[test_mask, "match_id"].nunique()),
        "features": FEATURES,
    }
    (args.out_dir / "model_selection.json").write_text(
        json.dumps(selection, indent=2), encoding="utf-8"
    )
    print(f"\nBest CV model: {best_label} ({best_name})")

    # Save all OOF predictions for player-level analysis.
    out = shots.copy()
    out["split"] = np.where(train_mask, "train", "test")
    for name in model_names:
        out[f"xg_{name}"] = oof_predictions[name]
    out["xg_best"] = oof_predictions[best_name]
    out["xg_best_model"] = best_name
    out.to_csv(args.processed_dir / "shots_with_xg.csv", index=False)

    # Holdout prediction file is useful for auditing the external test.
    test_frame = shots.loc[test_mask, ["match_id", "match_date", "player_name"]].copy()
    test_frame["is_goal"] = y[test_mask]
    test_frame["statsbomb_xg"] = statsbomb_test
    for name in model_names:
        test_frame[f"xg_{name}"] = holdout_predictions[name]
    test_frame.to_csv(args.out_dir / "test_predictions.csv", index=False)

    # Bootstrap intervals for test log loss / Brier.
    bootstrap_rows = []
    for name in model_names + ["statsbomb"]:
        probability = holdout_predictions[name]
        label = MODEL_LABELS.get(name, "StatsBomb xG (provider)")
        for metric_name, metric_fn in [("log_loss", log_loss), ("brier", brier_score_loss)]:
            low, high = bootstrap_confidence_interval(
                y[test_mask], probability, metric_fn
            )
            bootstrap_rows.append(
                {
                    "model": label,
                    "metric": metric_name,
                    "estimate": metrics(y[test_mask], probability)[metric_name],
                    "ci_low": low,
                    "ci_high": high,
                }
            )
    pd.DataFrame(bootstrap_rows).to_csv(
        args.out_dir / "test_metric_confidence_intervals.csv", index=False
    )

    # Calibration table and figure.
    calibration_rows = []
    for name in model_names + ["statsbomb"]:
        label = MODEL_LABELS.get(name, "StatsBomb xG (provider)")
        calibration_rows.extend(
            calibration_table(y[test_mask], holdout_predictions[name], label)
        )
    calibration_df = pd.DataFrame(calibration_rows)
    calibration_df.to_csv(args.out_dir / "calibration.csv", index=False)

    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    for label, group in calibration_df.groupby("model", sort=False):
        ax.plot(
            group["mean_predicted"],
            group["observed_rate"],
            marker="o",
            linewidth=1.8,
            label=label,
        )
    ax.plot([0, 1], [0, 1], linestyle="--", color="grey", linewidth=1, label="Perfect")
    ax.set_xlabel("Mean predicted probability")
    ax.set_ylabel("Observed goal rate")
    ax.set_title("Calibration on the 2022 World Cup holdout")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(args.figures_dir / "calibration.png", dpi=160)
    plt.close(fig)

    # Model comparison bar chart (test set only; CV is in the CSV).
    plot_df = metrics_df[metrics_df["model"] != "StatsBomb xG (provider)"].copy()
    statsbomb_row = metrics_df[metrics_df["model"] == "StatsBomb xG (provider)"].iloc[0]
    labels = list(plot_df["model"]) + ["StatsBomb xG (provider)"]
    log_losses = list(plot_df["test_log_loss"]) + [statsbomb_row["test_log_loss"]]
    briers = list(plot_df["test_brier"]) + [statsbomb_row["test_brier"]]
    positions = np.arange(len(labels))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, values, title, ylabel in [
        (axes[0], log_losses, "Test log loss (lower is better)", "Log loss"),
        (axes[1], briers, "Test Brier score (lower is better)", "Brier"),
    ]:
        bars = ax.bar(positions, values, color="#4477AA")
        ax.set_xticks(positions)
        ax.set_xticklabels(labels, rotation=30, ha="right", fontsize=8)
        ax.set_title(title)
        ax.set_ylabel(ylabel)
        ax.grid(axis="y", alpha=0.25)
        for bar, value in zip(bars, values):
            ax.text(
                bar.get_x() + bar.get_width() / 2,
                value,
                f"{value:.3f}",
                ha="center",
                va="bottom",
                fontsize=8,
            )
    fig.suptitle("xG model comparison on the 2022 World Cup holdout")
    fig.tight_layout()
    fig.savefig(args.figures_dir / "model_comparison.png", dpi=160)
    plt.close(fig)

    # Permutation importance of the selected model on the holdout.
    best_pipeline = make_model(best_name)
    best_pipeline.fit(X.loc[train_mask], y[train_mask])
    importance = permutation_importance(
        best_pipeline,
        X.loc[test_mask],
        y[test_mask],
        scoring="neg_log_loss",
        n_repeats=10,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )
    importance_df = pd.DataFrame(
        {
            "feature": FEATURES,
            "importance_mean": importance.importances_mean,
            "importance_std": importance.importances_std,
        }
    ).sort_values("importance_mean", ascending=False)
    importance_df.to_csv(args.out_dir / "feature_importance.csv", index=False)

    top = importance_df.head(15).iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 5.5))
    ax.barh(top["feature"], top["importance_mean"], xerr=top["importance_std"], color="#AA3377")
    ax.set_xlabel("Permutation importance (decrease in log loss)")
    ax.set_title(f"Permutation importance: {best_label} (holdout)")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(args.figures_dir / "feature_importance.png", dpi=160)
    plt.close(fig)

    print(f"Wrote {args.out_dir} and {args.figures_dir}")


if __name__ == "__main__":
    main()
