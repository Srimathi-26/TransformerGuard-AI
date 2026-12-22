"""Alert generation & lifecycle management service."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy.orm import Session

from models import Alert, Transformer


def _starting_alert_seq(db: Session) -> int:
    last = db.query(Alert).order_by(Alert.id.desc()).first()
    return (last.id + 1) if last else 1


def _next_unique_code(db: Session, seq: int, used: set[str]) -> tuple[str, int]:
    while True:
        code = f"ALT-{seq:04d}"
        seq += 1
        if code not in used and not db.query(Alert).filter(Alert.alert_code == code).first():
            used.add(code)
            return code, seq


def _active_alert_exists(db: Session, transformer_pk: int, category: str) -> bool:
    return (
        db.query(Alert)
        .filter(
            Alert.transformer_pk == transformer_pk,
            Alert.category == category,
            Alert.status.in_(["New", "Acknowledged"]),
        )
        .first()
        is not None
    )


def generate_alerts_from_state(db: Session, source_label: str = "MODEL_AND_RULE_ENGINE") -> int:
    """Create non-duplicate alerts for high risk, overload, temperature, breakdowns, and overdue maintenance."""
    created = 0
    seq = _starting_alert_seq(db)
    used_codes: set[str] = set()
    today = date.today()
    transformers = db.query(Transformer).all()

    for tfr in transformers:
        # 1. High Failure Risk
        if tfr.risk_score >= 70 and not _active_alert_exists(db, tfr.id, "High Failure Risk"):
            sev = "Critical" if tfr.risk_score >= 82 else "High"
            src = "MODEL_PREDICTION" if "MODEL" in tfr.score_source else source_label
            code, seq = _next_unique_code(db, seq, used_codes)
            db.add(
                Alert(
                    alert_code=code,
                    transformer_pk=tfr.id,
                    category="High Failure Risk",
                    severity=sev,
                    description=(
                        f"{tfr.transformer_id} risk score is {tfr.risk_score:.1f}/100 "
                        f"({tfr.score_source.replace('_', ' ')}). "
                        f"Peak loading: {tfr.peak_loading_pct:.1f}%, breakdowns: {tfr.historical_breakdown_count}."
                    ),
                    recommended_action="Immediate field inspection recommended; verify load and oil dielectric condition.",
                    source=src,
                    status="New",
                    generated_at=datetime.utcnow(),
                    is_synthetic=tfr.is_synthetic,
                )
            )
            created += 1

        # 2. Transformer Overloading
        if tfr.peak_loading_pct >= 100 and not _active_alert_exists(db, tfr.id, "Transformer Overloading"):
            sev = "Critical" if tfr.peak_loading_pct >= 115 else "High"
            code, seq = _next_unique_code(db, seq, used_codes)
            db.add(
                Alert(
                    alert_code=code,
                    transformer_pk=tfr.id,
                    category="Transformer Overloading",
                    severity=sev,
                    description=f"{tfr.transformer_id} peak loading reached {tfr.peak_loading_pct:.1f}% of {tfr.capacity_kva:.0f} kVA rating.",
                    recommended_action="Redistribute feeder load or upgrade transformer capacity.",
                    source="RULE_ENGINE",
                    status="New",
                    generated_at=datetime.utcnow(),
                    is_synthetic=tfr.is_synthetic,
                )
            )
            created += 1

        # 3. Abnormal Temperature
        if tfr.temperature_c is not None and tfr.temperature_c >= 90 and not _active_alert_exists(db, tfr.id, "Abnormal Temperature"):
            code, seq = _next_unique_code(db, seq, used_codes)
            db.add(
                Alert(
                    alert_code=code,
                    transformer_pk=tfr.id,
                    category="Abnormal Temperature",
                    severity="High",
                    description=f"{tfr.transformer_id} top-oil temperature recorded at {tfr.temperature_c:.1f} °C (threshold: 90 °C).",
                    recommended_action="Check radiator cooling, oil level, and ambient airflow.",
                    source="RULE_ENGINE",
                    status="New",
                    generated_at=datetime.utcnow(),
                    is_synthetic=tfr.is_synthetic,
                )
            )
            created += 1

        # 4. Repeated Breakdown
        if tfr.historical_breakdown_count >= 4 and not _active_alert_exists(db, tfr.id, "Repeated Breakdown"):
            code, seq = _next_unique_code(db, seq, used_codes)
            db.add(
                Alert(
                    alert_code=code,
                    transformer_pk=tfr.id,
                    category="Repeated Breakdown",
                    severity="High",
                    description=f"{tfr.transformer_id} has {tfr.historical_breakdown_count} recorded historical breakdowns.",
                    recommended_action="Review root-cause fault history and assess refurbishment priority.",
                    source="RULE_ENGINE",
                    status="New",
                    generated_at=datetime.utcnow(),
                    is_synthetic=tfr.is_synthetic,
                )
            )
            created += 1

        # 5. Maintenance Due
        if tfr.last_maintenance_date:
            days_overdue = (today - tfr.last_maintenance_date).days
            if days_overdue >= 365 and not _active_alert_exists(db, tfr.id, "Maintenance Due"):
                code, seq = _next_unique_code(db, seq, used_codes)
                db.add(
                    Alert(
                        alert_code=code,
                        transformer_pk=tfr.id,
                        category="Maintenance Due",
                        severity="Medium",
                        description=f"{tfr.transformer_id} has not been maintained for {days_overdue} days.",
                        recommended_action="Schedule preventive inspection and routine maintenance.",
                        source="RULE_ENGINE",
                        status="New",
                        generated_at=datetime.utcnow(),
                        is_synthetic=tfr.is_synthetic,
                    )
                )
                created += 1

    db.commit()
    return created


def alert_to_dict(alert: Alert, tfr: Transformer) -> dict:
    return {
        "id": alert.id,
        "alert_code": alert.alert_code,
        "transformer_pk": tfr.id,
        "transformer_id": tfr.transformer_id,
        "district": tfr.district,
        "location": tfr.location,
        "category": alert.category,
        "severity": alert.severity,
        "description": alert.description,
        "recommended_action": alert.recommended_action,
        "source": alert.source,
        "status": alert.status,
        "generated_at": alert.generated_at.isoformat() if alert.generated_at else None,
        "acknowledged_at": alert.acknowledged_at.isoformat() if alert.acknowledged_at else None,
        "acknowledged_by": alert.acknowledged_by,
        "resolved_at": alert.resolved_at.isoformat() if alert.resolved_at else None,
        "resolved_by": alert.resolved_by,
        "is_synthetic": alert.is_synthetic,
    }
