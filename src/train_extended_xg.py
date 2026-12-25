#!/usr/bin/env python3
"""Train and evaluate a cross-provider xG model on the extended shot data.

The training table combines:
* Understat top-five league shots, excluding own goals;
* StatsBomb Open Data senior men's international shots from complete editions
  only: the 2018 and 2022 World Cups, plus the complete available European,
  Copa America and African Cup of Nations tournaments. Incomplete historical
  World Cup editions in the source catalogue are excluded.

Only features that can be constructed identically for both providers are used:
distance, angle, absolute lateral position, body part and play situation.
Provider xG values are kept separately and are never mixed into the target.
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

ROOT = Path(__file__).resolve().parents[1]
RANDOM_STATE = 42
HOLDOUT_SCOPE = "world_cup_2022"
NUMERIC_FEATURES = ["distance", "angle_deg", "abs_y"]
CATEGORICAL_FEATURES = ["body_part", "play_type"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES

MODEL_ORDER = ["logistic", "rf", "hgb", "dummy"]
MODEL_LABELS = {
    "logistic": "Logistic Regression",
    "rf": "Random Forest",
    "hgb": "HistGradientBoosting",
    "dummy": "Base rate (prior)",
}
MODEL_LABEL_ZH = {
    "logistic": "逻辑回归",
    "rf": "随机森林",
    "hgb": "直方梯度提升",
    "dummy": "先验基准",
    "provider": "供应商 xG（按来源原值）",
}
FEATURE_LABEL_ZH = {
    "distance": "射门距离",
    "angle_deg": "射门角度",
    "abs_y": "横向位置绝对值",
    "body_part": "身体部位",
    "play_type": "比赛情形",
}

LEAGUE_LABEL_ZH = {
    "Premier League": "英超",
    "La Liga": "西甲",
    "Bundesliga": "德甲",
    "Serie A": "意甲",
    "Ligue 1": "法甲",
}
LEAGUE_NAME_BY_CODE = {
    "EPL": "Premier League",
    "La_Liga": "La Liga",
    "Bundesliga": "Bundesliga",
    "Serie_A": "Serie A",
    "Ligue_1": "Ligue 1",
}

plt.rcParams["font.sans-serif"] = [
    "Microsoft YaHei",
    "SimHei",
    "Noto Sans CJK SC",
    "Arial Unicode MS",
    "DejaVu Sans",
]
plt.rcParams["axes.unicode_minus"] = False


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def load_extended_frame(processed_dir: Path) -> pd.DataFrame:
    league = pd.read_csv(
        processed_dir / "league_shots.csv", low_memory=False, keep_default_na=False
    )
    international = pd.read_csv(
        processed_dir / "statsbomb_international_shots.csv",
        low_memory=False,
        keep_default_na=False,
    )
    league = league.loc[pd.to_numeric(league["is_own_goal"], errors="coerce").eq(0)].copy()
    league["provider"] = "Understat"
    league["competition"] = league["league"].map(LEAGUE_NAME_BY_CODE).fillna(league["league"])
    league["scope_key"] = league["season_key"]
    league["scope_level"] = "league"
    league["team_name"] = np.where(
        league["h_a"].astype(str).eq("h"), league["h_team"], league["a_team"]
    )
    league["player_name"] = league["player"]
    league["body_part"] = league["body_part_understat"]
    league["play_type"] = league["situation"].map(
        {
            "OpenPlay": "open_play",
            "FromCorner": "corner",
            "DirectFreekick": "free_kick",
            "SetPiece": "set_piece",
            "Penalty": "penalty",
        }
    )
    league["xg_provider"] = pd.to_numeric(league["xg"], errors="raise")
    league["match_group"] = "Understat:" + league["match_id"].astype(str)
    league["shot_uid"] = (
        "Understat:" + league["match_id"].astype(str) + ":" + league["shot_id"].astype(str)
    )
    league["season"] = league["season_label"]
    league["match_date"] = pd.to_datetime(league["match_date"]).dt.strftime("%Y-%m-%d")
    league["is_goal"] = pd.to_numeric(league["is_goal"], errors="raise").astype(int)

    international["provider"] = "StatsBomb"
    international["scope_key"] = international["season_key"]
    international["scope_level"] = international["category"]
    international["team_name"] = international["team_name"]
    international["player_name"] = international["player_name"]
    international["body_part"] = international["body_part"]
    international["play_type"] = international["play_pattern"].map(
        {
            "Regular Play": "open_play",
            "From Counter": "open_play",
            "From Corner": "corner",
            "From Free Kick": "free_kick",
            "From Throw In": "set_piece",
            "From Goal Kick": "set_piece",
            "From Keeper": "set_piece",
            "From Kick Off": "set_piece",
            "Other": "set_piece",
        }
    )
    international.loc[international["is_penalty"].eq(1), "play_type"] = "penalty"
    international["xg_provider"] = pd.to_numeric(
        international["statsbomb_xg"], errors="raise"
    )
    international["match_group"] = "StatsBomb:" + international["match_id"].astype(str)
    international["shot_uid"] = "StatsBomb:" + international["event_id"].astype(str)
    international["is_goal"] = pd.to_numeric(international["is_goal"], errors="raise").astype(int)
    international["match_date"] = pd.to_datetime(international["match_date"]).dt.strftime(
        "%Y-%m-%d"
    )

    columns = [
        "shot_uid",
        "provider",
        "match_group",
        "match_id",
        "match_date",
        "competition",
        "season",
        "season_key",
        "scope_level",
        "scope_key",
        "team_name",
        "player_name",
        "is_goal",
        "xg_provider",
        "distance",
        "angle_deg",
        "abs_y",
        "body_part",
        "play_type",
    ]
    combined = pd.concat(
        [league[columns], international[columns]], ignore_index=True, sort=False
    )
    combined["is_goal"] = combined["is_goal"].astype(int)
    for column in ["distance", "angle_deg", "abs_y", "xg_provider"]:
        combined[column] = pd.to_numeric(combined[column], errors="raise")
    for column in ["provider", "body_part", "play_type", "scope_key", "scope_level"]:
        combined[column] = combined[column].fillna("Unknown").replace({"": "Unknown"}).astype(str)
    require(not combined["shot_uid"].duplicated().any(), "shot_uid must be unique")
    require(not combined[FEATURES].isna().any().any(), "model features contain missing values")
    require(combined["is_goal"].isin([0, 1]).all(), "is_goal must be binary")
    require(combined["xg_provider"].between(0, 1).all(), "provider xG outside [0, 1]")
    return combined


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
        [
            ("num", numeric, NUMERIC_FEATURES),
            ("cat", categorical, CATEGORICAL_FEATURES),
        ]
    )


def make_model(name: str, rf_trees: int = 300):
    if name == "logistic":
        estimator = LogisticRegression(
            alpha=1.0 / 3.0, max_iter=3000, random_state=RANDOM_STATE
        )
    elif name == "rf":
        estimator = RandomForestClassifier(
            n_estimators=rf_trees,
            min_samples_leaf=50,
            max_features="sqrt",
            n_jobs=-1,
            random_state=RANDOM_STATE,
        )
    elif name == "hgb":
        estimator = HistGradientBoostingClassifier(
            max_iter=150,
            learning_rate=0.05,
            max_leaf_nodes=31,
            min_samples_leaf=50,
            l2_regularization=1.0,
            random_state=RANDOM_STATE,
        )
    elif name == "dummy":
        estimator = DummyClassifier(strategy="prior", random_state=RANDOM_STATE)
    else:
        raise ValueError(name)
    return Pipeline([("preprocess", make_preprocessor()), ("model", estimator)])


def ece(y_true, probability, n_bins: int = 10) -> float:
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    bins = np.clip(np.floor(p * n_bins).astype(int), 0, n_bins - 1)
    value = 0.0
    for bin_index in range(n_bins):
        mask = bins == bin_index
        if mask.any():
            value += mask.mean() * abs(p[mask].mean() - y[mask].mean())
    return float(value)


def scores(y_true, probability) -> dict:
    y = np.asarray(y_true, dtype=int)
    p = np.clip(np.asarray(probability, dtype=float), 1e-6, 1 - 1e-6)
    return {
        "log_loss": float(log_loss(y, p)),
        "brier": float(brier_score_loss(y, p)),
        "auc": float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan"),
        "ece": ece(y, p),
    }


def bootstrap_interval(y_true, probability, metric_fn, n_boot: int = 1000):
    y = np.asarray(y_true, dtype=int)
    p = np.asarray(probability, dtype=float)
    rng = np.random.default_rng(RANDOM_STATE)
    values = []
    for _ in range(n_boot):
        indices = rng.integers(0, len(y), len(y))
        y_sample = y[indices]
        if metric_fn is roc_auc_score and len(np.unique(y_sample)) < 2:
            continue
        values.append(metric_fn(y_sample, p[indices]))
    if not values:
        return float("nan"), float("nan")
    return float(np.percentile(values, 2.5)), float(np.percentile(values, 97.5))


def calibration_table(y_true, probability, model_name: str, n_bins: int = 8):
    y = np.asarray(y_true, dtype=float)
    p = np.asarray(probability, dtype=float)
    order = np.argsort(p)
    rows = []
    for bin_index, indices in enumerate(np.array_split(order, n_bins), start=1):
        if len(indices) == 0:
            continue
        rows.append(
            {
                "model": model_name,
                "bin": bin_index,
                "n": len(indices),
                "mean_predicted": float(p[indices].mean()),
                "observed_rate": float(y[indices].mean()),
            }
        )
    return rows


def scope_label(scope_level: str, scope_key: str, row: pd.Series) -> str:
    if scope_level == "league":
        return f"{LEAGUE_LABEL_ZH.get(row['competition'], row['competition'])} {row['season']}"
    return f"{row['competition']} {row['season']}"


def add_metric_columns(prefix: str, result: dict, row: dict):
    for metric in ["log_loss", "brier", "auc", "ece"]:
        row[f"{prefix}_{metric}"] = result[metric]


def build_scope_metrics(
    base: pd.DataFrame, y: np.ndarray, predictions: dict, provider_prediction: np.ndarray
):
    rows = []
    eval_labels = {key: ("holdout" if key == HOLDOUT_SCOPE else "cv_oof") for key in base["scope_key"].unique()}
    for (scope_level, scope_key), indices in base.groupby(["scope_level", "scope_key"], sort=False).groups.items():
        positions = np.asarray(indices)
        sample = base.loc[positions]
        first = sample.iloc[0]
        row = {
            "evaluation": eval_labels[scope_key],
            "scope_level": scope_level,
            "scope_key": scope_key,
            "scope_label": scope_label(scope_level, scope_key, first),
            "competition": first["competition"],
            "season": first["season"],
            "provider": first["provider"] if sample["provider"].nunique() == 1 else "mixed",
            "shots": int(len(sample)),
            "goals": int(y[positions].sum()),
        }
        add_metric_columns("model", scores(y[positions], predictions["best"][positions]), row)
        add_metric_columns("provider", scores(y[positions], provider_prediction[positions]), row)
        rows.append(row)
    return pd.DataFrame(rows)


def aggregate_metrics(base, y, predictions, provider_prediction):
    rows = []

    def add(scope_key, label, mask, evaluation):
        indices = np.flatnonzero(mask)
        row = {
            "evaluation": evaluation,
            "scope_key": scope_key,
            "scope_label": label,
            "shots": int(len(indices)),
            "goals": int(y[indices].sum()),
        }
        add_metric_columns("model", scores(y[indices], predictions["best"][indices]), row)
        add_metric_columns("provider", scores(y[indices], provider_prediction[indices]), row)
        rows.append(row)

    train_mask = base["scope_key"].ne(HOLDOUT_SCOPE).to_numpy()
    holdout_mask = ~train_mask
    add("overall_cv", "训练池总体（5折OOF）", train_mask, "cv_oof")
    add("league", "联赛（5联赛全部赛季）", base["scope_level"].eq("league").to_numpy() & train_mask, "cv_oof")
    for league in ["Premier League", "La Liga", "Bundesliga", "Serie A", "Ligue 1"]:
        add(league, f"{LEAGUE_LABEL_ZH[league]}", base["competition"].eq(league).to_numpy() & train_mask, "cv_oof")
    add("world_cup_cv", "世界杯（2022留出之外）", base["scope_level"].eq("world_cup").to_numpy() & train_mask, "cv_oof")
    add("national_team_other", "国家队其他赛事", base["scope_level"].eq("national_team_other").to_numpy() & train_mask, "cv_oof")
    add("overall_holdout", "2022世界杯（完全留出）", holdout_mask, "holdout")
    return pd.DataFrame(rows)


def save_figures(metrics, scope, calibration, importance, figure_dir: Path):
    figure_dir.mkdir(parents=True, exist_ok=True)
    # 1. Model comparison
    plot = metrics.reset_index(drop=True).copy()
    keys = ["logistic", "rf", "hgb", "dummy", "provider"]
    plot = plot.set_index("model_key").loc[keys].reset_index()
    x = np.arange(len(plot))
    width = 0.36
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8))
    for ax, metric, title in [
        (axes[0], "log_loss", "Log loss（越低越好）"),
        (axes[1], "brier", "Brier 分数（越低越好）"),
    ]:
        ax.bar(x - width / 2, plot[f"cv_{metric}"], width, label="5折交叉验证")
        ax.bar(x + width / 2, plot[f"holdout_{metric}"], width, label="2022世界杯留出")
        ax.set_xticks(x, [MODEL_LABEL_ZH[k] for k in keys], rotation=20, ha="right")
        ax.set_title(title)
        ax.legend(fontsize=8)
        ax.grid(axis="y", alpha=0.25)
    fig.suptitle("扩展样本 xG 模型比较", fontsize=14)
    fig.tight_layout()
    fig.savefig(figure_dir / "extended_model_comparison.png", dpi=160)
    plt.close(fig)

    # 2. Calibration on the holdout
    fig, ax = plt.subplots(figsize=(6.2, 5.2))
    ax.plot([0, 1], [0, 1], "--", color="grey", linewidth=1.2, label="理想校准")
    ax.plot(calibration["mean_predicted"], calibration["observed_rate"], "o-", label="选中模型")
    ax.set_xlabel("平均预测 xG")
    ax.set_ylabel("实际进球率")
    ax.set_title("2022世界杯留出集校准曲线")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(figure_dir / "extended_calibration.png", dpi=160)
    plt.close(fig)

    # 3. Permutation importance
    imp = importance.sort_values("importance_mean", ascending=True)
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.barh(imp["feature_label"], imp["importance_mean"], xerr=imp["importance_std"], color="#5577aa")
    ax.set_xlabel("打乱特征后的 log loss 上升量（越大越重要）")
    ax.set_title("2022世界杯留出集排列重要性")
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(figure_dir / "extended_feature_importance.png", dpi=160)
    plt.close(fig)

    # 4. Scope comparison (selected model vs provider xG)
    s = scope.copy()
    y = np.arange(len(s))
    fig, ax = plt.subplots(figsize=(12, 5.4))
    ax.barh(y - 0.2, s["model_log_loss"], height=0.4, label="扩展样本模型")
    ax.barh(y + 0.2, s["provider_log_loss"], height=0.4, label="供应商 xG")
    ax.set_yticks(y, s["scope_label"])
    ax.invert_yaxis()
    ax.set_xlabel("Log loss（越低越好）")
    ax.set_title("分赛事/范围比较：扩展样本模型 vs 供应商 xG")
    ax.legend(fontsize=8)
    ax.grid(axis="x", alpha=0.25)
    fig.tight_layout()
    fig.savefig(figure_dir / "extended_scope_comparison.png", dpi=160)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--processed-dir", type=Path, default=ROOT / "data/model/processed")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results/xg_extended")
    parser.add_argument("--figures-dir", type=Path, default=ROOT / "figures/xg_extended")
    parser.add_argument("--folds", type=int, default=5)
    parser.add_argument("--rf-trees", type=int, default=300)
    parser.add_argument("--skip-rf", action="store_true", help="Skip Random Forest for a faster run")
    parser.add_argument("--bootstrap", type=int, default=1000)
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.figures_dir.mkdir(parents=True, exist_ok=True)

    data = load_extended_frame(args.processed_dir)
    train = data.loc[data["scope_key"].ne(HOLDOUT_SCOPE)].reset_index(drop=True)
    holdout = data.loc[data["scope_key"].eq(HOLDOUT_SCOPE)].reset_index(drop=True)
    require(len(holdout) == 1453, f"world_cup_2022 holdout should have 1,453 shots, got {len(holdout)}")
    require(holdout["match_group"].nunique() == 64, "world_cup_2022 should have 64 matches")
    require(not set(train["match_group"]) & set(holdout["match_group"]), "match leakage into holdout")

    y_train = train["is_goal"].to_numpy(dtype=int)
    y_holdout = holdout["is_goal"].to_numpy(dtype=int)
    groups = train["match_group"].to_numpy()
    folds = list(GroupKFold(n_splits=args.folds).split(train, y_train, groups=groups))
    fold_assignment = np.full(len(train), -1, dtype=int)
    for fold_index, (_, validation_index) in enumerate(folds, start=1):
        fold_assignment[validation_index] = fold_index
    require((fold_assignment >= 1).all(), "every training row must belong to a CV fold")
    for fold_index in range(1, args.folds + 1):
        mask = fold_assignment == fold_index
        require(not set(groups[mask]) & set(groups[~mask]), "match group spans CV folds")

    candidate_keys = ["logistic", "hgb", "dummy"]
    if not args.skip_rf:
        candidate_keys.insert(1, "rf")

    predictions = {}
    metrics_rows = []
    holdout_final = {}
    final_models = {}
    print(f"rows={len(data):,} train={len(train):,} holdout={len(holdout):,} candidates={candidate_keys}", flush=True)
    for name in candidate_keys:
        print(f"[fit] {name}: {args.folds}-fold grouped CV", flush=True)
        oof = np.full(len(train), np.nan)
        for fold_index, (fit_index, validation_index) in enumerate(folds, start=1):
            model = make_model(name, rf_trees=args.rf_trees)
            model.fit(train.iloc[fit_index][FEATURES], y_train[fit_index])
            oof[validation_index] = model.predict_proba(
                train.iloc[validation_index][FEATURES]
            )[:, 1]
            print(f"  {name} fold {fold_index}/{args.folds} done", flush=True)
        require(np.isfinite(oof).all(), f"{name} has incomplete OOF predictions")
        predictions[name] = oof
        print(f"[fit] {name}: final model on all training rows", flush=True)
        final_model = make_model(name, rf_trees=args.rf_trees)
        final_model.fit(train[FEATURES], y_train)
        final_models[name] = final_model
        holdout_pred = final_model.predict_proba(holdout[FEATURES])[:, 1]
        holdout_final[name] = holdout_pred
        cv = scores(y_train, oof)
        test = scores(y_holdout, holdout_pred)
        row = {
            "model_key": name,
            "model": MODEL_LABELS[name],
            "model_label_zh": MODEL_LABEL_ZH[name],
        }
        for metric in ["log_loss", "brier", "auc", "ece"]:
            row[f"cv_{metric}"] = cv[metric]
            row[f"holdout_{metric}"] = test[metric]
        row["note"] = "在本项目的扩展样本上训练；CV 为按 match_id 分组的 out-of-fold 指标"
        metrics_rows.append(row)

    provider_cv = train["xg_provider"].to_numpy(dtype=float)
    provider_holdout = holdout["xg_provider"].to_numpy(dtype=float)
    provider_cv_scores = scores(y_train, provider_cv)
    provider_holdout_scores = scores(y_holdout, provider_holdout)
    provider_row = {
        "model_key": "provider",
        "model": "Provider xG (source-native)",
        "model_label_zh": MODEL_LABEL_ZH["provider"],
    }
    for metric in ["log_loss", "brier", "auc", "ece"]:
        provider_row[f"cv_{metric}"] = provider_cv_scores[metric]
        provider_row[f"holdout_{metric}"] = provider_holdout_scores[metric]
    provider_row["note"] = "外部供应商数值：联赛为 Understat，国际赛事为 StatsBomb；不是本项目训练的单一模型"
    metrics_rows.append(provider_row)
    metrics = pd.DataFrame(metrics_rows)
    metrics.to_csv(args.out_dir / "extended_model_metrics.csv", index=False, encoding="utf-8-sig")

    best_key = metrics.loc[metrics["model_key"].isin(candidate_keys), "cv_log_loss"].idxmin()
    best_key = str(metrics.loc[best_key, "model_key"])
    predictions["best"] = predictions[best_key]
    holdout_final["best"] = holdout_final[best_key]
    print(f"BEST={best_key}", flush=True)

    provider = data["xg_provider"].to_numpy(dtype=float)
    # Put OOF predictions for the training pool and holdout predictions for
    # 2022 World Cup into the full prediction vector. This is honest at row
    # level: a match's prediction never comes from a model fitted on it.
    full_predictions = {}
    holdout_mask = data["scope_key"].eq(HOLDOUT_SCOPE).to_numpy()
    train_mask = ~holdout_mask
    for name in candidate_keys + ["best"]:
        vector = np.empty(len(data), dtype=float)
        vector[train_mask] = predictions[name]
        vector[holdout_mask] = holdout_final[name]
        full_predictions[name] = vector
    require(np.isfinite(full_predictions["best"]).all(), "full prediction vector has missing values")

    predictions_out = data.copy()
    for name in candidate_keys:
        predictions_out[f"xg_{name}"] = full_predictions[name]
    predictions_out["xg_best"] = full_predictions["best"]
    predictions_out["xg_best_model"] = best_key
    predictions_out["xg_source"] = np.where(
        predictions_out["scope_key"].eq(HOLDOUT_SCOPE),
        "2022_world_cup_holdout",
        "training_pool_oof",
    )
    predictions_out["cv_fold"] = -1
    predictions_out.loc[train_mask, "cv_fold"] = fold_assignment
    predictions_out.to_csv(args.processed_dir / "extended_shots_with_xg.csv", index=False, encoding="utf-8-sig")

    # Scope-level metrics use the selected model and provider xG on the same rows.
    full_y = data["is_goal"].to_numpy(dtype=int)
    full_model = full_predictions["best"]
    full_provider = data["xg_provider"].to_numpy(dtype=float)
    edition = build_scope_metrics(data, full_y, full_predictions, full_provider)
    edition.to_csv(args.out_dir / "extended_model_metrics_by_edition.csv", index=False, encoding="utf-8-sig")
    scope = aggregate_metrics(data, full_y, full_predictions, full_provider)
    scope.to_csv(args.out_dir / "extended_model_metrics_by_scope.csv", index=False, encoding="utf-8-sig")

    # Provider-only metrics by source (same rows, no mixing).
    provider_rows = []
    for provider_name in ["Understat", "StatsBomb"]:
        mask = data["provider"].eq(provider_name).to_numpy()
        row = {"provider": provider_name, "shots": int(mask.sum()), "goals": int(full_y[mask].sum())}
        add_metric_columns("xg", scores(full_y[mask], full_provider[mask]), row)
        provider_rows.append(row)
    pd.DataFrame(provider_rows).to_csv(
        args.out_dir / "extended_provider_metrics_by_source.csv", index=False, encoding="utf-8-sig"
    )

    # Holdout predictions table.
    test_out = predictions_out.loc[predictions_out["scope_key"].eq(HOLDOUT_SCOPE)].copy()
    require(len(test_out) == len(holdout), "test_predictions row count mismatch")
    keep = [
        "shot_uid", "provider", "match_id", "match_date", "competition", "season",
        "team_name", "player_name", "is_goal", "xg_provider", "distance", "angle_deg",
        "abs_y", "body_part", "play_type", "scope_key",
    ] + [f"xg_{name}" for name in candidate_keys] + ["xg_best", "xg_best_model", "xg_source"]
    test_out[keep].to_csv(args.out_dir / "extended_test_predictions.csv", index=False, encoding="utf-8-sig")

    # Confidence intervals on the holdout.
    ci_rows = []
    for name in candidate_keys + ["best", "provider"]:
        p = holdout_final[name] if name in holdout_final else provider_holdout
        y = y_holdout
        for metric_name, metric_fn in [("log_loss", log_loss), ("brier", brier_score_loss)]:
            low, high = bootstrap_interval(y, p, metric_fn, n_boot=args.bootstrap)
            ci_rows.append(
                {
                    "model_key": name,
                    "model_label_zh": MODEL_LABEL_ZH.get(name, MODEL_LABELS.get(name, name)),
                    "metric": metric_name,
                    "value": scores(y, p)[metric_name],
                    "ci_low": low,
                    "ci_high": high,
                }
            )
    pd.DataFrame(ci_rows).to_csv(
        args.out_dir / "extended_test_metric_confidence_intervals.csv", index=False, encoding="utf-8-sig"
    )

    # Calibration and permutation importance on the holdout for the selected model.
    calibration = pd.DataFrame(
        calibration_table(y_holdout, holdout_final["best"], MODEL_LABELS[best_key])
    )
    calibration.to_csv(args.out_dir / "extended_calibration.csv", index=False, encoding="utf-8-sig")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        perm = permutation_importance(
            final_models[best_key],
            holdout[FEATURES],
            y_holdout,
            scoring="neg_log_loss",
            n_repeats=10,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        )
    importance = pd.DataFrame(
        {
            "feature": FEATURES,
            "feature_label": [FEATURE_LABEL_ZH[f] for f in FEATURES],
            "importance_mean": perm.importances_mean,
            "importance_std": perm.importances_std,
        }
    ).sort_values("importance_mean", ascending=False)
    importance.to_csv(args.out_dir / "extended_feature_importance.csv", index=False, encoding="utf-8-sig")

    dataset_summary = json.loads((args.out_dir / "extended_dataset_summary.json").read_text(encoding="utf-8"))
    selection = {
        "best_model": best_key,
        "best_model_label": MODEL_LABELS[best_key],
        "best_model_label_zh": MODEL_LABEL_ZH[best_key],
        "selection_metric": "cv_log_loss",
        "train_shots": int(len(train)),
        "holdout_shots": int(len(holdout)),
        "train_matches": int(train["match_group"].nunique()),
        "holdout_matches": int(holdout["match_group"].nunique()),
        "folds": args.folds,
        "group_key": "provider + match_id (match_group)",
        "holdout_scope": HOLDOUT_SCOPE,
        "numeric_features": NUMERIC_FEATURES,
        "categorical_features": CATEGORICAL_FEATURES,
        "features": FEATURES,
        "feature_labels_zh": FEATURE_LABEL_ZH,
        "candidate_models": candidate_keys,
        "holdout_provider_xg_source": "StatsBomb xG",
        "provider_xg_note": "Understat and StatsBomb provider xG are source-native and are not used as training targets.",
        "data": {
            "total_shots": int(len(data)),
            "league_shots": int(data["provider"].eq("Understat").sum()),
            "international_shots": int(data["provider"].eq("StatsBomb").sum()),
            "league_seasons": int(data.loc[data["scope_level"].eq("league"), "scope_key"].nunique()),
            "world_cup_editions": int(data.loc[data["scope_level"].eq("world_cup"), "scope_key"].nunique()),
            "national_other_editions": int(data.loc[data["scope_level"].eq("national_team_other"), "scope_key"].nunique()),
            "own_goals_excluded": int(dataset_summary["league_own_goals_kept_in_raw_but_excluded_from_model"]),
        },
    }
    (args.out_dir / "extended_model_selection.json").write_text(
        json.dumps(selection, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    save_figures(metrics, scope, calibration, importance, args.figures_dir)
    print(f"best={best_key} cv_log_loss={metrics.loc[metrics['model_key'].eq(best_key),'cv_log_loss'].iloc[0]:.6f}", flush=True)
    print(f"wrote {args.out_dir}", flush=True)


if __name__ == "__main__":
    main()
