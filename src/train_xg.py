#!/usr/bin/env python3
"""Compare xG models on the complete-season and complete-tournament dataset.

Evaluation design
-----------------
* Training pool: every complete match in the dataset except the 2022 World Cup
  (2015/16 La Liga, Premier League and Serie A; 2021/22 Indian Super League;
  2018 World Cup; Euro 2020 and 2024; Copa America 2024; AFCON 2023).
* Model selection: 5-fold GroupKFold inside the training pool, grouped by
  match_id so every shot from a match stays in one fold.
* Holdout: the complete 2022 World Cup (64 matches) is excluded from training
  and model selection.  It is a fully unseen tournament, not a random split.
* Player-level predictions use out-of-fold predictions for training-pool
  matches and holdout predictions for the 2022 World Cup. No match contributes a
  prediction from a model that saw that match during fitting.

StatsBomb's own xG is included as an external/reference baseline; it was not
trained by this script and is not a like-for-like model on our sample.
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

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False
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
HOLDOUT_SCOPE = "world_cup_2022"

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

MODEL_LABEL_ZH = {
    "Logistic Regression": "逻辑回归",
    "Random Forest": "随机森林",
    "HistGradientBoosting": "直方梯度提升",
    "Base rate (prior)": "先验基准",
    "StatsBomb xG (provider)": "StatsBomb xG（外部基线）",
}

SCOPE_LABEL_ZH = {
    "laliga_2015_16": "2015/16 西甲",
    "premier_league_2015_16": "2015/16 英超",
    "serie_a_2015_16": "2015/16 意甲",
    "indian_super_league_2021_22": "2021/22 印度超级联赛",
    "world_cup_2018": "2018 世界杯",
    "world_cup_2022": "2022 世界杯",
    "euro_2020": "2020 欧洲杯",
    "euro_2024": "2024 欧洲杯",
    "copa_america_2024": "2024 美洲杯",
    "afcon_2023": "2023 非洲杯",
    "league": "联赛（完整赛季）",
    "champions_league": "欧冠（无完整赛季）",
    "world_cup": "世界杯（完整赛事）",
    "national_team_other": "国家队其他比赛",
    "overall": "全部数据总体",
}

FEATURE_LABEL_ZH = {
    "distance": "射门距离",
    "angle_deg": "射门角度",
    "abs_y": "横向位置绝对值",
    "has_freeze_frame": "有定格帧",
    "ff_opponents_in_cone": "锥形区域防守球员数",
    "ff_teammates_in_cone": "锥形区域队友数",
    "ff_opponents_close": "近距离防守球员数",
    "ff_nearest_opponent": "最近防守球员距离",
    "ff_gk_distance_to_goal": "门将距球门距离",
    "ff_gk_x": "门将横向位置",
    "under_pressure": "受压",
    "first_time": "一脚射门",
    "deflected": "折射",
    "one_on_one": "单刀",
    "aerial_won": "争顶获胜",
    "open_goal": "空门",
    "follows_dribble": "过人后射门",
    "shot_type": "射门类型",
    "body_part": "身体部位",
    "technique": "技术动作",
}

SCOPE_DEFINITIONS = [
    ("laliga_2015_16", "La Liga 2015/16 (complete)", "scope_laliga_2015_16"),
    ("premier_league_2015_16", "Premier League 2015/16 (complete)", "scope_premier_league_2015_16"),
    ("serie_a_2015_16", "Serie A 2015/16 (complete)", "scope_serie_a_2015_16"),
    ("indian_super_league_2021_22", "Indian Super League 2021/22 (complete)", "scope_indian_super_league_2021_22"),
    ("world_cup_2018", "2018 World Cup (complete)", "scope_world_cup_2018"),
    ("world_cup_2022", "2022 World Cup (complete)", "scope_world_cup_2022"),
    ("euro_2020", "UEFA Euro 2020 (complete)", "scope_euro_2020"),
    ("euro_2024", "UEFA Euro 2024 (complete)", "scope_euro_2024"),
    ("copa_america_2024", "Copa America 2024 (complete)", "scope_copa_america_2024"),
    ("afcon_2023", "AFCON 2023 (complete)", "scope_afcon_2023"),
    ("league", "All complete league seasons", "scope_league"),
    ("champions_league", "Champions League (no complete season)", "scope_champions_league"),
    ("world_cup", "World Cups 2018 + 2022", "scope_world_cup"),
    ("national_team_other", "Other national-team tournaments", "scope_national_team_other"),
    ("overall", "Overall dataset", "scope_overall"),
]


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
    return {
        "log_loss": float(log_loss(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan"),
        "ece": float(ece(y, p)),
    }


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


def prediction_source_for(mask, train_mask):
    """Describe whether scope predictions are OOF, holdout, or a mix."""
    scope_train = mask & train_mask
    scope_test = mask & ~train_mask
    if scope_train.any() and scope_test.any():
        return "mixed_train_pool_oof_and_2022_holdout"
    if scope_test.any():
        return "2022_world_cup_holdout"
    return "train_pool_oof"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shots", type=Path, default=Path("data/model/processed/shots.csv"))
    parser.add_argument("--out-dir", type=Path, default=Path("results"))
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"))
    parser.add_argument("--processed-dir", type=Path, default=Path("data/model/processed"))
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.figures_dir.mkdir(parents=True, exist_ok=True)
    args.processed_dir.mkdir(parents=True, exist_ok=True)

    warnings.filterwarnings("ignore", category=FutureWarning)
    shots = pd.read_csv(args.shots)
    shots["match_date"] = pd.to_datetime(shots["match_date"])
    X = shots[FEATURES]
    y = shots["is_goal"].astype(int).to_numpy()

    train_mask = (shots[f"scope_{HOLDOUT_SCOPE}"].fillna(0).astype(int) == 0).to_numpy()
    test_mask = ~train_mask
    print(f"shots: {len(shots)}; train: {train_mask.sum()}; test: {test_mask.sum()}")
    print(
        f"train matches: {shots.loc[train_mask, 'match_id'].nunique()}; "
        f"test matches: {shots.loc[test_mask, 'match_id'].nunique()}"
    )
    print(
        "test competitions:",
        shots.loc[test_mask, "competition"].value_counts().to_dict(),
    )

    model_names = ["logistic", "rf", "hgb", "dummy"]
    train_positions = np.flatnonzero(train_mask)
    test_positions = np.flatnonzero(test_mask)
    X_train = X.loc[train_mask].reset_index(drop=True)
    y_train = y[train_mask]
    groups_train = shots.loc[train_mask, "match_id"].to_numpy()

    oof_train = {name: np.zeros(len(X_train), dtype=float) for name in model_names}
    cv = GroupKFold(n_splits=5)
    for fold, (fit_index, val_index) in enumerate(
        cv.split(X_train, y_train, groups_train), start=1
    ):
        print(f"CV fold {fold}/5")
        for name in model_names:
            pipeline = make_model(name)
            pipeline.fit(X_train.iloc[fit_index], y_train[fit_index])
            oof_train[name][val_index] = pipeline.predict_proba(
                X_train.iloc[val_index]
            )[:, 1]

    # Holdout: fit on every non-2022-World-Cup match, test on 2022 World Cup.
    holdout_predictions = {}
    for name in model_names:
        pipeline = make_model(name)
        pipeline.fit(X_train, y_train)
        holdout_predictions[name] = pipeline.predict_proba(X.iloc[test_positions])[:, 1]

    statsbomb_test = shots.loc[test_mask, "statsbomb_xg"].to_numpy()
    holdout_predictions["statsbomb"] = statsbomb_test

    # Full-length prediction vectors used by player and scope analyses:
    # OOF for the training pool, holdout for the 2022 World Cup.
    all_predictions = {name: np.zeros(len(shots), dtype=float) for name in model_names}
    for name in model_names:
        all_predictions[name][train_positions] = oof_train[name]
        all_predictions[name][test_positions] = holdout_predictions[name]

    rows = []
    for name in model_names:
        cv_scores = metrics(y_train, oof_train[name])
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

    # Choose the model used for player-level xG by CV log loss inside the
    # training pool only. The 2022 holdout is never used for model selection.
    selectable = ["logistic", "rf", "hgb"]
    best_name = min(
        selectable,
        key=lambda name: metrics(y_train, oof_train[name])["log_loss"],
    )
    best_label = MODEL_LABELS[best_name]
    selection = {
        "best_model": best_name,
        "best_model_label": best_label,
        "criterion": "lowest 5-fold match-grouped CV log loss on the training pool",
        "cv_folds": 5,
        "cv_group": "match_id",
        "holdout_scope": HOLDOUT_SCOPE,
        "holdout": "complete 2022 FIFA World Cup",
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

    # Save predictions for player-level analysis. `xg_best` is OOF for training
    # seasons and holdout for the 2022 World Cup; `xg_source` makes that explicit.
    out = shots.copy()
    out["split"] = np.where(train_mask, "train", "test")
    out["xg_source"] = np.where(train_mask, "train_pool_oof", "2022_world_cup_holdout")
    for name in model_names:
        out[f"xg_{name}"] = all_predictions[name]
    out["xg_best"] = all_predictions[best_name]
    out["xg_best_model"] = best_name
    out.to_csv(args.processed_dir / "shots_with_xg.csv", index=False)

    # Holdout prediction file for auditing the external test.
    test_frame = shots.loc[
        test_mask,
        ["match_id", "match_date", "competition", "season", "season_key", "player_name", "team_name"],
    ].copy()
    test_frame["is_goal"] = y[test_mask]
    test_frame["statsbomb_xg"] = statsbomb_test
    for name in model_names:
        test_frame[f"xg_{name}"] = holdout_predictions[name]
    test_frame.to_csv(args.out_dir / "test_predictions.csv", index=False)

    # Validation metrics by season / competition scope, explicitly showing
    # whether predictions are training-pool OOF or 2022 holdout predictions.
    scope_rows = []
    for scope_key, scope_label, scope_column in SCOPE_DEFINITIONS:
        if scope_column not in shots.columns:
            print(f"Skipping missing scope column: {scope_column}")
            continue
        mask = shots[scope_column].astype(bool).to_numpy()
        if not mask.any():
            continue
        probability = all_predictions[best_name][mask]
        source = prediction_source_for(mask, train_mask)
        model_scores = metrics(y[mask], probability)
        sb = np.asarray(shots.loc[mask, "statsbomb_xg"], dtype=float)
        valid = np.isfinite(sb)
        sb_scores = metrics(y[mask][valid], sb[valid]) if valid.any() else {
            "log_loss": np.nan,
            "brier": np.nan,
            "auc": np.nan,
            "ece": np.nan,
        }
        by_season = shots.loc[mask].groupby("season_key", dropna=False)["is_goal"].count()
        by_comp = shots.loc[mask].groupby("competition", dropna=False)["match_id"].nunique()
        scope_rows.append(
            {
                "scope_key": scope_key,
                "scope_label": scope_label,
                "scope_label_zh": SCOPE_LABEL_ZH.get(scope_key, scope_label),
                "prediction_source": source,
                "shots": int(mask.sum()),
                "matches": int(shots.loc[mask, "match_id"].nunique()),
                "goals": int(y[mask].sum()),
                "best_model": best_name,
                "model_log_loss": model_scores["log_loss"],
                "model_brier": model_scores["brier"],
                "model_auc": model_scores["auc"],
                "model_ece": model_scores["ece"],
                "statsbomb_log_loss": sb_scores["log_loss"],
                "statsbomb_brier": sb_scores["brier"],
                "statsbomb_auc": sb_scores["auc"],
                "statsbomb_ece": sb_scores["ece"],
                "season_counts": ";".join(f"{k}={v}" for k, v in by_season.items()),
                "competition_counts": ";".join(f"{k}={v}" for k, v in by_comp.items()),
            }
        )
    scope_df = pd.DataFrame(scope_rows)
    scope_df.to_csv(args.out_dir / "model_metrics_by_scope.csv", index=False)
    print("\nModel metrics by season/scope:")
    print(scope_df.to_string(index=False, float_format=lambda x: f"{x:.4f}"))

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
            label=MODEL_LABEL_ZH.get(label, label),
        )
    ax.plot([0, 1], [0, 1], linestyle="--", color="grey", linewidth=1, label="完美校准")
    ax.set_xlabel("平均预测概率")
    ax.set_ylabel("实际进球率")
    ax.set_title("2022 世界杯完整测试集校准曲线")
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
    labels = [MODEL_LABEL_ZH.get(label, label) for label in plot_df["model"]] + [
        "StatsBomb xG（外部基线）"
    ]
    log_losses = list(plot_df["test_log_loss"]) + [statsbomb_row["test_log_loss"]]
    briers = list(plot_df["test_brier"]) + [statsbomb_row["test_brier"]]
    positions = np.arange(len(labels))
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, values, title, ylabel in [
        (axes[0], log_losses, "测试集 log loss（越低越好）", "对数损失（log loss）"),
        (axes[1], briers, "测试集 Brier 分数（越低越好）", "Brier 分数"),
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
    fig.suptitle("2022 世界杯测试集 xG 模型对比")
    fig.tight_layout()
    fig.savefig(args.figures_dir / "model_comparison.png", dpi=160)
    plt.close(fig)

    # Seasonal/category log-loss comparison: selected model vs provider xG.
    # Include every complete season and every category, but not the deduplicated
    # overall scope (which would double-count the other bars).
    season_df = scope_df[scope_df["scope_key"] != "overall"].copy()
    if not season_df.empty:
        x_positions = np.arange(len(season_df))
        width = 0.36
        fig, ax = plt.subplots(figsize=(13, 5.2))
        ax.bar(
            x_positions - width / 2,
            season_df["model_log_loss"],
            width,
            label=f"{MODEL_LABEL_ZH.get(best_label, best_label)}（OOF/测试集）",
            color="#4477AA",
        )
        ax.bar(
            x_positions + width / 2,
            season_df["statsbomb_log_loss"],
            width,
            label="StatsBomb xG（外部基线）",
            color="#AA3377",
        )
        ax.set_xticks(x_positions)
        ax.set_xticklabels(
            [SCOPE_LABEL_ZH.get(key, label) for key, label in zip(
                season_df["scope_key"], season_df["scope_label"]
            )],
            rotation=25,
            ha="right",
            fontsize=8,
        )
        ax.set_ylabel("对数损失（log loss，越低越好）")
        ax.set_title("各完整赛季 / 赛事与类别 xG 对数损失")
        ax.grid(axis="y", alpha=0.25)
        ax.legend(fontsize=8)
        fig.tight_layout()
        fig.savefig(args.figures_dir / "season_xg_comparison.png", dpi=160)
        plt.close(fig)

    # Permutation importance of the selected model on the holdout.
    best_pipeline = make_model(best_name)
    best_pipeline.fit(X_train, y_train)
    importance = permutation_importance(
        best_pipeline,
        X.iloc[test_positions],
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
    fig, ax = plt.subplots(figsize=(7.5, 5.8))
    ax.barh(
        [FEATURE_LABEL_ZH.get(feature, feature) for feature in top["feature"]],
        top["importance_mean"],
        xerr=top["importance_std"],
        color="#AA3377",
    )
    ax.set_xlabel("排列重要性（log loss 下降量）")
    ax.set_title(
        f"排列重要性：{MODEL_LABEL_ZH.get(best_label, best_label)}（2022 世界杯测试集）"
    )
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(args.figures_dir / "feature_importance.png", dpi=160)
    plt.close(fig)

    print(f"Wrote {args.out_dir} and {args.figures_dir}")


if __name__ == "__main__":
    main()
