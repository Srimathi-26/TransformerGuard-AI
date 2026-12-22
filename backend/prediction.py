"""Prediction & Explainable AI service for TransformerGuard AI.

- Loads the saved Joblib pipeline (`backend/models/latest_model.joblib`).
- Uses `failure_probability * 100` as the 0–100 risk score when an actual trained model exists.
- Computes honest per-prediction explanations via single-feature baseline perturbation
  (marginal change in predicted probability when each feature is replaced with cohort median/mode),
  distinct from global feature importance.
- Never pretends a heuristic score is a calibrated ML failure probability.
"""
from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from config import classify_risk
from model_training import load_saved_model_artifact
from models import Prediction, Transformer

logger = logging.getLogger(__name__)

FEATURE_LABELS: dict[str, str] = {
    "peak_loading_pct": "Peak Loading (%)",
    "avg_loading_pct": "Average Loading (%)",
    "temperature_c": "Top-Oil Temperature (°C)",
    "oil_level_pct": "Oil Level (%)",
    "historical_breakdown_count": "Historical Breakdowns",
    "preventive_maintenance_count": "Preventive Maintenance Count",
    "corrective_maintenance_count": "Corrective Maintenance Count",
    "days_since_maintenance": "Days Since Last Maintenance",
    "capacity_kva": "Capacity (kVA)",
    "age_years": "Transformer Age (Years)",
    "district": "District",
    "zone_type": "Zone Type (Urban/Rural)",
}


def _build_transformer_feature_frame(transformers: list[Transformer]) -> pd.DataFrame:
    today = datetime.now().date()
    rows = []
    for t in transformers:
        days_since = (today - t.last_maintenance_date).days if t.last_maintenance_date else 240
        age_years = max(0, today.year - t.install_year)
        rows.append(
            {
                "transformer_pk": t.id,
                "transformer_id": t.transformer_id,
                "district": t.district,
                "zone_type": t.zone_type,
                "capacity_kva": t.capacity_kva,
                "age_years": age_years,
                "peak_loading_pct": t.peak_loading_pct,
                "avg_loading_pct": t.avg_loading_pct,
                "temperature_c": t.temperature_c if t.temperature_c is not None else np.nan,
                "oil_level_pct": t.oil_level_pct if t.oil_level_pct is not None else np.nan,
                "historical_breakdown_count": t.historical_breakdown_count,
                "preventive_maintenance_count": t.preventive_maintenance_count,
                "corrective_maintenance_count": t.corrective_maintenance_count,
                "days_since_maintenance": days_since,
            }
        )
    return pd.DataFrame(rows)


def _explain_value_text(feat: str, val: Any, delta_pts: float) -> str:
    label = FEATURE_LABELS.get(feat, feat.replace("_", " ").title())
    if feat == "peak_loading_pct" and isinstance(val, (int, float)):
        return (
            f"Peak loading ({val:.1f}%) increases predicted risk by {delta_pts:.1f} pts."
            if delta_pts > 0.5
            else f"Peak loading ({val:.1f}%) helps keep risk lower ({delta_pts:+.1f} pts)."
        )
    if feat == "historical_breakdown_count" and isinstance(val, (int, float)):
        return (
            f"{int(val)} historical breakdown(s) raise predicted risk by {delta_pts:.1f} pts."
            if delta_pts > 0.5
            else f"Low breakdown history ({int(val)}) reduces predicted risk ({delta_pts:+.1f} pts)."
        )
    if feat == "days_since_maintenance" and isinstance(val, (int, float)):
        return (
            f"{int(val)} days since last maintenance raises risk by {delta_pts:.1f} pts."
            if delta_pts > 0.5
            else f"Recent maintenance ({int(val)} days ago) lowers risk ({delta_pts:+.1f} pts)."
        )
    if feat == "temperature_c":
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return "Temperature reading unavailable (median imputed by model pipeline)."
        return (
            f"Top-oil temperature ({float(val):.1f} °C) shifts risk by {delta_pts:+.1f} pts."
        )
    if delta_pts > 0.3:
        return f"{label} ({val}) raises predicted risk by {delta_pts:.1f} pts vs cohort baseline."
    if delta_pts < -0.3:
        return f"{label} ({val}) lowers predicted risk by {abs(delta_pts):.1f} pts vs cohort baseline."
    return f"{label} ({val}) has minimal impact vs cohort baseline."


def _recommended_action(risk_category: str, row: pd.Series) -> tuple[str, str]:
    peak = float(row.get("peak_loading_pct") or 0)
    bdowns = int(row.get("historical_breakdown_count") or 0)
    days_m = int(row.get("days_since_maintenance") or 0)

    if risk_category == "High":
        reasons = []
        if peak >= 90:
            reasons.append("check transformer loading & feeder balance")
        if bdowns >= 3:
            reasons.append("review historical fault records")
        if days_m > 200:
            reasons.append("schedule urgent preventive overhaul")
        detail = ", ".join(reasons) if reasons else "perform thermal scan & oil dielectric test"
        return (
            "Immediate (Within 48h)",
            f"Immediate inspection recommended: {detail}. Final decision requires authorized engineer approval.",
        )
    if risk_category == "Medium":
        return (
            "Priority (Within 2 Weeks)",
            "Schedule preventive maintenance, verify oil level/bushing condition, and monitor peak loading during summer hours.",
        )
    return (
        "Routine Cycle",
        "Continue regular monitoring and follow scheduled periodic inspection cycle.",
    )


def _compute_local_explanations(
    pipeline: Any,
    full_X: pd.DataFrame,
    selected_features: list[str],
    base_probs: np.ndarray,
) -> list[list[dict[str, Any]]]:
    """Perturbation-based local feature contribution (probability delta in percentage points).

    For each feature f, replaces f with the cohort median (numeric) or mode (categorical)
    and computes `delta = (P(actual) - P(baseline_f)) * 100`.
    """
    baseline_values: dict[str, Any] = {}
    for col in selected_features:
        if pd.api.types.is_numeric_dtype(full_X[col]):
            baseline_values[col] = float(full_X[col].median()) if full_X[col].notna().any() else 0.0
        else:
            mode = full_X[col].mode()
            baseline_values[col] = mode.iloc[0] if len(mode) > 0 else "Unknown"

    deltas_by_feature: dict[str, np.ndarray] = {}
    for col in selected_features:
        perturbed = full_X.copy()
        perturbed[col] = baseline_values[col]
        try:
            p_alt = pipeline.predict_proba(perturbed)[:, 1]
            deltas_by_feature[col] = (base_probs - p_alt) * 100.0
        except Exception:
            deltas_by_feature[col] = np.zeros(len(full_X))

    explanations: list[list[dict[str, Any]]] = []
    for i in range(len(full_X)):
        row_factors = []
        for col in selected_features:
            delta_pts = float(deltas_by_feature[col][i])
            raw_val = full_X.iloc[i][col]
            if isinstance(raw_val, (float, np.floating)):
                clean_val: Any = None if np.isnan(raw_val) else round(float(raw_val), 1)
            elif isinstance(raw_val, (int, np.integer)):
                clean_val = int(raw_val)
            else:
                clean_val = str(raw_val)
            row_factors.append(
                {
                    "feature": col,
                    "label": FEATURE_LABELS.get(col, col.replace("_", " ").title()),
                    "value": clean_val,
                    "contribution": round(delta_pts, 2),
                    "direction": (
                        "increases_risk"
                        if delta_pts > 0.3
                        else ("decreases_risk" if delta_pts < -0.3 else "neutral")
                    ),
                    "explanation": _explain_value_text(col, clean_val, delta_pts),
                }
            )
        row_factors.sort(key=lambda f: abs(f["contribution"]), reverse=True)
        explanations.append(row_factors[:6])
    return explanations


def run_predictions(
    db: Session,
    transformer_ids: list[str] | None = None,
) -> dict[str, Any]:
    """Run predictions using the saved trained Joblib model and persist results in SQLite."""
    artifact = load_saved_model_artifact()
    if artifact is None:
        raise ValueError(
            "No trained ML model artifact found. Please train a model first in Model Performance or via POST /api/model/train."
        )

    pipeline = artifact["pipeline"]
    selected_features: list[str] = artifact["selected_features"]
    model_name: str = artifact["model_name"]
    model_source: str = artifact["model_source"]
    is_simulated: bool = bool(artifact["is_simulated"])

    query = db.query(Transformer)
    if transformer_ids:
        query = query.filter(Transformer.transformer_id.in_(transformer_ids))
    transformers = query.order_by(Transformer.transformer_id.asc()).all()
    if not transformers:
        raise ValueError("No matching transformers found for prediction.")

    feat_df = _build_transformer_feature_frame(transformers)

    missing_feats = [f for f in selected_features if f not in feat_df.columns]
    if missing_feats:
        raise ValueError(
            f"The active model requires feature column(s) {missing_feats} that are not present in the transformer registry. "
            "If this model was trained on an external dataset with a different schema, retrain on a matching feature schema to score registry transformers."
        )

    X = feat_df[selected_features].copy()
    probs = pipeline.predict_proba(X)[:, 1]
    explanations = _compute_local_explanations(pipeline, X, selected_features, probs)

    now = datetime.utcnow()
    new_records: list[tuple[Transformer, Prediction, float]] = []

    # Remove old predictions for these transformers if full batch run so ranking stays clean
    target_pks = [t.id for t in transformers]
    if not transformer_ids:
        db.query(Prediction).delete()
    else:
        db.query(Prediction).filter(Prediction.transformer_pk.in_(target_pks)).delete(
            synchronize_session=False
        )

    for idx, tfr in enumerate(transformers):
        prob = float(probs[idx])
        risk_score = round(min(100.0, max(0.0, prob * 100.0)), 1)
        risk_category = classify_risk(risk_score)
        priority, action = _recommended_action(risk_category, feat_df.iloc[idx])

        # Update transformer latest risk score
        tfr.risk_score = risk_score
        tfr.risk_category = risk_category
        tfr.score_source = model_source

        pred = Prediction(
            transformer_pk=tfr.id,
            model_name=model_name,
            model_source=model_source,
            is_simulated=is_simulated,
            failure_probability=round(prob, 4),
            risk_score=risk_score,
            risk_category=risk_category,
            inspection_priority=priority,
            recommended_action=action,
            contributing_factors_json=json.dumps(explanations[idx]),
            predicted_at=now,
        )
        db.add(pred)
        new_records.append((tfr, pred, risk_score))

    db.flush()

    # Recompute global rank across all predictions in DB
    all_preds = db.query(Prediction).order_by(Prediction.risk_score.desc()).all()
    for rank, pred in enumerate(all_preds, start=1):
        pred.rank_position = rank

    db.commit()

    return {
        "model_name": model_name,
        "model_source": model_source,
        "is_simulated": is_simulated,
        "predicted_count": len(transformers),
        "high_risk_count": sum(1 for _, p, _ in new_records if p.risk_category == "High"),
        "medium_risk_count": sum(1 for _, p, _ in new_records if p.risk_category == "Medium"),
        "low_risk_count": sum(1 for _, p, _ in new_records if p.risk_category == "Low"),
        "predicted_at": now.isoformat(),
    }


def prediction_to_dict(pred: Prediction, tfr: Transformer) -> dict[str, Any]:
    try:
        factors = json.loads(pred.contributing_factors_json or "[]")
    except Exception:
        factors = []
    return {
        "id": pred.id,
        "transformer_pk": tfr.id,
        "transformer_id": tfr.transformer_id,
        "district": tfr.district,
        "location": tfr.location,
        "capacity_kva": tfr.capacity_kva,
        "peak_loading_pct": tfr.peak_loading_pct,
        "historical_breakdown_count": tfr.historical_breakdown_count,
        "last_maintenance_date": tfr.last_maintenance_date.isoformat() if tfr.last_maintenance_date else None,
        "model_name": pred.model_name,
        "model_source": pred.model_source,
        "is_simulated": pred.is_simulated,
        "failure_probability": pred.failure_probability,
        "risk_score": pred.risk_score,
        "risk_category": pred.risk_category,
        "rank_position": pred.rank_position,
        "inspection_priority": pred.inspection_priority,
        "recommended_action": pred.recommended_action,
        "contributing_factors": factors,
        "predicted_at": pred.predicted_at.isoformat() if pred.predicted_at else None,
    }
