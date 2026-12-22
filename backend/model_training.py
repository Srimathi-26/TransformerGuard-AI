"""Machine Learning Training & Evaluation Pipeline for TransformerGuard AI.

- Primary model: RandomForestClassifier
- Comparison model: GradientBoostingClassifier
- Validation strategy:
  * Prefers time-aware split: Training before April 2026, Validation April–May 2026
    whenever valid timestamps exist covering both windows.
  * Falls back transparently to chronological or stratified split when unavailable.
- Baseline comparison: Rule-based historical breakdown + loading score.
- Honest labeling:
  * Real remote/uploaded datasets -> `model_source = "REAL_DATASET_MODEL"`, `is_simulated = False`
  * Synthetic demo training -> `model_source = "SYNTHETIC_DEMO_MODEL"`, `is_simulated = True`
  * Never fabricates target labels or accuracy metrics.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import (
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sqlalchemy.orm import Session

from config import MODELS_DIR
from data_preprocessing import (
    analyze_schema,
    build_preprocessor,
    clean_dataframe_for_training,
    coerce_binary_target,
    extract_feature_names,
    select_safe_features,
)
from models import LoadingRecord, ModelEvaluation, Transformer

logger = logging.getLogger(__name__)

LATEST_MODEL_FILE = MODELS_DIR / "latest_model.joblib"
LATEST_META_FILE = MODELS_DIR / "latest_model_meta.json"


def _precision_recall_at_k(y_true: np.ndarray, y_scores: np.ndarray, k: int) -> dict[str, Any]:
    n = len(y_true)
    if n == 0:
        return {"k": k, "precision_at_k": None, "recall_at_k": None, "hits": 0}
    k_eff = min(k, n)
    order = np.argsort(-y_scores)[:k_eff]
    hits = int(y_true[order].sum())
    total_pos = int(y_true.sum())
    return {
        "k": int(k_eff),
        "hits": hits,
        "precision_at_k": round(hits / k_eff, 4),
        "recall_at_k": round(hits / total_pos, 4) if total_pos > 0 else None,
    }


def _compute_metrics(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> dict[str, Any]:
    y_pred = (y_prob >= threshold).astype(int)
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1]))
    roc = None
    if len(np.unique(y_true)) == 2:
        try:
            roc = round(float(roc_auc_score(y_true, y_prob)), 4)
        except Exception:
            roc = None

    ranking = {
        "k_10": _precision_recall_at_k(y_true, y_prob, 10),
        "k_20": _precision_recall_at_k(y_true, y_prob, 20),
        "k_50": _precision_recall_at_k(y_true, y_prob, 50),
    }

    return {
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": roc,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "ranking_metrics": ranking,
    }


def _baseline_rule_scores(df: pd.DataFrame) -> np.ndarray:
    """Simple baseline using available historical breakdown and loading columns."""
    score = np.zeros(len(df), dtype=float)
    matched = False
    for col in df.columns:
        low = str(col).lower()
        if not pd.api.types.is_numeric_dtype(df[col]):
            continue
        vals = df[col].fillna(df[col].median() if df[col].notna().any() else 0.0).to_numpy(dtype=float)
        denom = max(1e-6, vals.max() - vals.min())
        norm = (vals - vals.min()) / denom
        if "load" in low:
            score += 0.55 * norm
            matched = True
        elif "breakdown" in low or "fault" in low or "corrective" in low:
            score += 0.45 * norm
            matched = True
    if not matched:
        return np.full(len(df), 0.5)
    return np.clip(score / max(1e-6, score.max()), 0.0, 1.0)


def _split_time_aware(
    df: pd.DataFrame,
    y: np.ndarray,
    datetime_columns: list[str],
) -> tuple[np.ndarray, np.ndarray, str]:
    """Use Training < April 2026 and Validation April–May 2026 when valid timestamps exist."""
    for dcol in datetime_columns:
        ts = pd.to_datetime(df[dcol], errors="coerce")
        if ts.notna().mean() < 0.7:
            continue
        train_mask = ts < pd.Timestamp("2026-04-01")
        val_mask = (ts >= pd.Timestamp("2026-04-01")) & (ts < pd.Timestamp("2026-06-01"))
        if train_mask.sum() >= 30 and val_mask.sum() >= 15:
            y_train_u = len(np.unique(y[train_mask.to_numpy()]))
            y_val_u = len(np.unique(y[val_mask.to_numpy()]))
            if y_train_u == 2 and y_val_u == 2:
                return (
                    np.flatnonzero(train_mask.to_numpy()),
                    np.flatnonzero(val_mask.to_numpy()),
                    f"Time-aware split on '{dcol}': Training before April 2026 ({int(train_mask.sum())} rows), Validation April–May 2026 ({int(val_mask.sum())} rows)",
                )

    # Fallback: stratified random split (clearly reported)
    idx = np.arange(len(df))
    train_idx, val_idx = train_test_split(
        idx, test_size=0.25, random_state=42, stratify=y if len(np.unique(y)) == 2 else None
    )
    return (
        train_idx,
        val_idx,
        "Stratified 75/25 hold-out split (dataset did not contain April–May 2026 timestamp window with both classes)",
    )


def _build_synthetic_training_frame(db: Session) -> pd.DataFrame:
    """Build a panel training dataframe from the 329 synthetic demo transformers and monthly histories."""
    transformers = db.query(Transformer).all()
    if not transformers:
        raise ValueError("No transformers found in database to train the demonstration model.")

    today = datetime.now().date()
    rows: list[dict[str, Any]] = []
    rng = np.random.default_rng(2027)

    # Bulk-load loading history before June 2026 in one query (avoid N+1)
    all_loading = (
        db.query(LoadingRecord)
        .filter(LoadingRecord.record_date < datetime(2026, 6, 1).date())
        .order_by(LoadingRecord.transformer_pk.asc(), LoadingRecord.record_date.asc())
        .all()
    )
    loading_by_tfr: dict[int, list[LoadingRecord]] = {}
    for lr in all_loading:
        loading_by_tfr.setdefault(lr.transformer_pk, []).append(lr)

    for tfr in transformers:
        days_since_maint = (
            (today - tfr.last_maintenance_date).days
            if tfr.last_maintenance_date
            else 240
        )
        age_years = max(0, today.year - tfr.install_year)
        loading_recs = loading_by_tfr.get(tfr.id, [])
        # Use records through May 2026 so April–May 2026 forms an authentic time-aware demo validation window!
        for lr in loading_recs:
            temp_val = lr.temperature_c if lr.temperature_c is not None else (tfr.temperature_c if tfr.temperature_c is not None else np.nan)
            # Synthetic outcome label strictly for DEMO ML demonstration (clearly flagged as simulated)
            logit = (
                -5.6
                + 0.055 * (lr.peak_loading_pct - 60.0)
                + 0.58 * tfr.historical_breakdown_count
                + 0.0055 * days_since_maint
                + 0.35 * tfr.corrective_maintenance_count
                - 0.14 * tfr.preventive_maintenance_count
                + 0.045 * ((temp_val if not np.isnan(temp_val) else 65.0) - 62.0)
                + 0.07 * age_years
            )
            prob = 1.0 / (1.0 + np.exp(-logit))
            label = int(rng.random() < prob)

            rows.append(
                {
                    "transformer_id": tfr.transformer_id,
                    "record_date": lr.record_date.isoformat(),
                    "district": tfr.district,
                    "zone_type": tfr.zone_type,
                    "capacity_kva": tfr.capacity_kva,
                    "age_years": age_years,
                    "peak_loading_pct": lr.peak_loading_pct,
                    "avg_loading_pct": lr.avg_loading_pct,
                    "temperature_c": temp_val,
                    "oil_level_pct": tfr.oil_level_pct,
                    "historical_breakdown_count": tfr.historical_breakdown_count,
                    "preventive_maintenance_count": tfr.preventive_maintenance_count,
                    "corrective_maintenance_count": tfr.corrective_maintenance_count,
                    "days_since_maintenance": days_since_maint,
                    "failure_event": label,
                }
            )

    return pd.DataFrame(rows)


def _train_on_dataframe(
    db: Session,
    raw_df: pd.DataFrame,
    target_column: str,
    algorithm: str,
    model_source: str,
    is_simulated: bool,
    dataset_description: str,
) -> ModelEvaluation:
    start_ts = time.perf_counter()

    df = clean_dataframe_for_training(raw_df, target_column)
    schema = analyze_schema(df)

    # Convert target safely
    y_series = coerce_binary_target(df[target_column])
    valid_mask = y_series.notna().to_numpy()
    df = df.loc[valid_mask].reset_index(drop=True)
    y = y_series.loc[valid_mask].astype(int).to_numpy()

    if len(np.unique(y)) < 2:
        raise ValueError(
            f"Target column '{target_column}' does not have both classes after cleaning. Supervised training cannot proceed."
        )

    num_features, cat_features, dropped_cols = select_safe_features(df, target_column, schema)
    selected_features = num_features + cat_features
    if not selected_features:
        raise ValueError("No valid predictive features remain after excluding identifiers and leakage columns.")

    train_idx, val_idx, split_strategy = _split_time_aware(df, y, schema.datetime_columns)
    X_train = df.iloc[train_idx][selected_features]
    X_val = df.iloc[val_idx][selected_features]
    y_train = y[train_idx]
    y_val = y[val_idx]

    # Build primary model pipeline
    rf_clf = RandomForestClassifier(
        n_estimators=220,
        max_depth=10,
        min_samples_leaf=4,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    gb_clf = GradientBoostingClassifier(
        n_estimators=150,
        learning_rate=0.06,
        max_depth=4,
        random_state=42,
    )

    chosen_clf = rf_clf if algorithm == "RandomForest" else gb_clf
    chosen_name = "Random Forest Classifier" if algorithm == "RandomForest" else "Gradient Boosting Classifier"

    preprocessor = build_preprocessor(num_features, cat_features)
    pipeline = Pipeline(steps=[("preprocessor", preprocessor), ("model", chosen_clf)])
    pipeline.fit(X_train, y_train)
    val_probs = pipeline.predict_proba(X_val)[:, 1]
    primary_metrics = _compute_metrics(y_val, val_probs)

    # Train comparison model so engineers can compare RF vs Gradient Boosting transparently
    comparison_models = [
        {
            "model": chosen_name,
            "selected": True,
            **primary_metrics,
        }
    ]
    alt_clf = gb_clf if algorithm == "RandomForest" else rf_clf
    alt_name = "Gradient Boosting Classifier" if algorithm == "RandomForest" else "Random Forest Classifier"
    try:
        alt_pipeline = Pipeline(
            steps=[("preprocessor", build_preprocessor(num_features, cat_features)), ("model", alt_clf)]
        )
        alt_pipeline.fit(X_train, y_train)
        alt_probs = alt_pipeline.predict_proba(X_val)[:, 1]
        comparison_models.append(
            {
                "model": alt_name,
                "selected": False,
                **_compute_metrics(y_val, alt_probs),
            }
        )
    except Exception as exc:
        logger.warning("Comparison model (%s) skipped: %s", alt_name, exc)

    # Baseline comparison (historical breakdown + loading)
    baseline_scores = _baseline_rule_scores(X_val)
    baseline_metrics = _compute_metrics(y_val, baseline_scores, threshold=0.55)
    baseline_metrics["name"] = "Rule Baseline (Breakdowns + Loading)"

    # Global feature importance (aggregated back to base column names)
    raw_feat_names = extract_feature_names(pipeline.named_steps["preprocessor"])
    raw_importances = getattr(pipeline.named_steps["model"], "feature_importances_", None)
    grouped_imp: dict[str, float] = {}
    if raw_importances is not None and len(raw_importances) == len(raw_feat_names):
        for fname, imp in zip(raw_feat_names, raw_importances):
            base = fname
            for orig in selected_features:
                if fname == orig or fname.startswith(f"{orig}_"):
                    base = orig
                    break
            grouped_imp[base] = grouped_imp.get(base, 0.0) + float(imp)
    total_imp = sum(grouped_imp.values()) or 1.0
    feature_importance = sorted(
        [
            {"feature": k, "importance": round(v / total_imp, 4)}
            for k, v in grouped_imp.items()
        ],
        key=lambda x: x["importance"],
        reverse=True,
    )

    duration_sec = round(time.perf_counter() - start_ts, 3)

    # Save artifact via joblib
    artifact_payload = {
        "pipeline": pipeline,
        "model_name": chosen_name,
        "algorithm": algorithm,
        "model_source": model_source,
        "is_simulated": is_simulated,
        "target_column": target_column,
        "numeric_features": num_features,
        "categorical_features": cat_features,
        "selected_features": selected_features,
        "dropped_columns": dropped_cols,
        "global_feature_importance": feature_importance,
        "trained_at": datetime.utcnow().isoformat(),
    }
    joblib.dump(artifact_payload, LATEST_MODEL_FILE)
    LATEST_META_FILE.write_text(
        json.dumps(
            {
                "model_name": chosen_name,
                "algorithm": algorithm,
                "model_source": model_source,
                "is_simulated": is_simulated,
                "target_column": target_column,
                "selected_features": selected_features,
                "trained_at": artifact_payload["trained_at"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    eval_row = ModelEvaluation(
        model_name=chosen_name,
        algorithm=algorithm,
        model_source=model_source,
        is_simulated=is_simulated,
        status="Trained",
        dataset_description=dataset_description,
        split_strategy=split_strategy,
        target_column=target_column,
        feature_columns_json=json.dumps(selected_features),
        dataset_size=int(len(df)),
        train_size=int(len(train_idx)),
        validation_size=int(len(val_idx)),
        training_duration_sec=duration_sec,
        precision=primary_metrics["precision"],
        recall=primary_metrics["recall"],
        f1_score=primary_metrics["f1_score"],
        roc_auc=primary_metrics["roc_auc"],
        confusion_matrix_json=json.dumps(primary_metrics["confusion_matrix"]),
        ranking_metrics_json=json.dumps(primary_metrics["ranking_metrics"]),
        baseline_metrics_json=json.dumps(baseline_metrics),
        feature_importance_json=json.dumps(feature_importance[:15]),
        comparison_models_json=json.dumps(comparison_models),
        artifact_path=str(LATEST_MODEL_FILE.name),
        notes=(
            "SIMULATED DEMONSTRATION MODEL: trained on synthetic Odisha DISCOM demo data with simulated failure labels. Do NOT treat metrics as real utility performance."
            if is_simulated
            else "Trained on user-supplied/remote dataset. Verify label definitions and domain validity before operational use."
        ),
    )
    db.add(eval_row)
    db.commit()
    db.refresh(eval_row)
    return eval_row


def train_model_from_synthetic_demo(
    db: Session,
    algorithm: str = "RandomForest",
) -> ModelEvaluation:
    """Train a genuine sklearn RandomForest/GB model on the synthetic demo panel (clearly labeled)."""
    df = _build_synthetic_training_frame(db)
    return _train_on_dataframe(
        db=db,
        raw_df=df,
        target_column="failure_event",
        algorithm=algorithm,
        model_source="SYNTHETIC_DEMO_MODEL",
        is_simulated=True,
        dataset_description="329 synthetic Odisha DISCOM demonstration transformers (Jan–May 2026 monthly records, simulated binary failure labels).",
    )


def train_model_from_external_df(
    db: Session,
    df: pd.DataFrame,
    target_column: str | None,
    algorithm: str,
    description: str,
) -> ModelEvaluation:
    """Train on a real remote Parquet or uploaded CSV dataframe ONLY if a valid target exists."""
    schema = analyze_schema(df)
    chosen_target = target_column

    if not chosen_target:
        high_conf = [c for c in schema.candidate_targets if c.get("confidence") == "high"]
        if high_conf:
            chosen_target = high_conf[0]["column"]
        else:
            raise ValueError(
                "Supervised failure prediction cannot be trained directly from this dataset because no valid binary failure target column was detected. "
                "Please specify a target column manually or provide labelled failure records. No failure labels were fabricated."
            )

    if chosen_target not in df.columns:
        raise ValueError(f"Selected target column '{chosen_target}' does not exist in dataset.")

    return _train_on_dataframe(
        db=db,
        raw_df=df,
        target_column=chosen_target,
        algorithm=algorithm,
        model_source="REAL_DATASET_MODEL",
        is_simulated=False,
        dataset_description=description,
    )


def load_saved_model_artifact() -> dict[str, Any] | None:
    if not LATEST_MODEL_FILE.exists():
        return None
    try:
        return joblib.load(LATEST_MODEL_FILE)
    except Exception as exc:
        logger.error("Failed loading saved model artifact: %s", exc)
        return None


def evaluation_to_dict(ev: ModelEvaluation | None) -> dict[str, Any] | None:
    if ev is None:
        return None
    return {
        "id": ev.id,
        "model_name": ev.model_name,
        "algorithm": ev.algorithm,
        "model_source": ev.model_source,
        "is_simulated": ev.is_simulated,
        "status": ev.status,
        "dataset_description": ev.dataset_description,
        "split_strategy": ev.split_strategy,
        "target_column": ev.target_column,
        "feature_columns": json.loads(ev.feature_columns_json or "[]"),
        "dataset_size": ev.dataset_size,
        "train_size": ev.train_size,
        "validation_size": ev.validation_size,
        "training_duration_sec": ev.training_duration_sec,
        "precision": ev.precision,
        "recall": ev.recall,
        "f1_score": ev.f1_score,
        "roc_auc": ev.roc_auc,
        "confusion_matrix": json.loads(ev.confusion_matrix_json or "{}"),
        "ranking_metrics": json.loads(ev.ranking_metrics_json or "{}"),
        "baseline_metrics": json.loads(ev.baseline_metrics_json or "{}"),
        "feature_importance": json.loads(ev.feature_importance_json or "[]"),
        "comparison_models": json.loads(ev.comparison_models_json or "[]"),
        "notes": ev.notes,
        "trained_at": ev.trained_at.isoformat() if ev.trained_at else None,
    }
