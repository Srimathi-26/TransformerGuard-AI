"""TransformerGuard AI — FastAPI Backend Entrypoint.

Team NEXORA | Odisha Energy Innovation Hackathon 2027
Problem 4: Predictive Maintenance of Distribution Transformers
"""
from __future__ import annotations

import json
import logging
import secrets
from collections import defaultdict
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import (
    Cookie,
    Depends,
    FastAPI,
    File,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from alert_service import alert_to_dict, generate_alerts_from_state
from auth import (
    SESSION_COOKIE_NAME,
    bearer_scheme,
    check_login_rate_limit,
    clear_login_failures,
    create_access_token,
    decode_access_token,
    extract_raw_token,
    get_current_user,
    hash_password,
    hash_reset_token,
    record_login_failure,
    send_password_reset_email,
    validate_password_strength,
    verify_password,
)
from config import (
    DEMO_DATA_DISCLAIMER,
    UPLOADS_DIR,
    classify_risk,
    configure_logging,
    get_settings,
)
from data_preprocessing import analyze_schema
from database import SessionLocal, get_db, init_db
from dataset_loader import (
    DatasetNotConfiguredError,
    RemoteDatasetError,
    dataset_manager,
    inspect_dataframe,
    preview_dataframe,
)
from maintenance_service import (
    maintenance_to_dict,
    next_maintenance_code,
    sync_transformer_on_completion,
)
from model_training import (
    evaluation_to_dict,
    load_saved_model_artifact,
    train_model_from_external_df,
    train_model_from_synthetic_demo,
)
from models import (
    Alert,
    BreakdownRecord,
    LoadingRecord,
    MaintenanceRecord,
    ModelEvaluation,
    PasswordResetToken,
    Prediction,
    RevokedToken,
    Technician,
    Transformer,
    UploadedDataset,
    User,
)
from prediction import prediction_to_dict, run_predictions
from report_service import build_csv_bytes, build_pdf_report
from schemas import (
    ChangePasswordRequest,
    DatasetConnectRequest,
    DatasetLoadRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MaintenanceCreate,
    MaintenanceUpdate,
    ModelTrainRequest,
    PredictRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TransformerCreate,
    TransformerOut,
    TransformerUpdate,
    UserOut,
)
from seed_data import seed_database

configure_logging()
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_database(db, target_transformer_count=329)
    finally:
        db.close()
    logger.info("TransformerGuard AI backend started (v%s).", settings.app_version)
    yield


app = FastAPI(
    title="TransformerGuard AI API",
    description="AI-powered predictive maintenance platform for distribution transformers — Team NEXORA.",
    version=settings.app_version,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(_request, exc: Exception):
    logger.exception("Unhandled backend error: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Check backend logs for details."},
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _get_transformer_or_404(db: Session, identifier: str) -> Transformer:
    tfr = None
    if identifier.isdigit():
        tfr = db.query(Transformer).filter(Transformer.id == int(identifier)).first()
    if tfr is None:
        tfr = db.query(Transformer).filter(Transformer.transformer_id == identifier.upper()).first()
    if tfr is None:
        raise HTTPException(status_code=404, detail=f"Transformer '{identifier}' not found.")
    return tfr


def _resolve_active_dataset_df(
    db: Session,
    partition: str = "/train/",
    dataset_id: int | None = None,
) -> tuple[pd.DataFrame, str, str]:
    """Return (df, source_label, description) from remote cache or uploaded CSV."""
    if dataset_id is not None:
        rec = db.query(UploadedDataset).filter(UploadedDataset.id == dataset_id).first()
        if not rec or not Path(rec.stored_path).exists():
            raise HTTPException(status_code=404, detail="Uploaded dataset not found.")
        return pd.read_csv(rec.stored_path), "CSV_UPLOAD", f"Uploaded CSV: {rec.filename}"

    cached = dataset_manager.get_cached(partition)
    if cached is not None:
        return cached, "REMOTE_PARQUET", f"Remote Parquet partition {partition}"

    raise HTTPException(
        status_code=400,
        detail=(
            f"Partition '{partition}' is not loaded yet. "
            "Connect to the remote manifest and load the partition first, or upload a CSV dataset."
        ),
    )


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@app.get("/api/health")
def health_check():
    settings.reload_env()
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "team": settings.team_name,
        "remote_dataset_configured": settings.is_manifest_configured,
        "smtp_configured": settings.is_smtp_configured,
    }


# ---------------------------------------------------------------------------
# Authentication & User Profile
# ---------------------------------------------------------------------------
@app.post("/api/auth/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )
    validate_password_strength(payload.password)

    normalized_email = payload.email.strip().lower()
    if db.query(User).filter(func.lower(User.email) == normalized_email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        email=normalized_email,
        full_name=payload.full_name.strip(),
        role="DISCOM Engineer",
        department=payload.department.strip() or "Distribution Operations",
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@app.post("/api/auth/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    client_ip = request.client.host if request.client else "unknown"
    rate_key = f"{client_ip}:{payload.email.lower()}"
    check_login_rate_limit(rate_key)

    user = db.query(User).filter(func.lower(User.email) == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_login_failure(rate_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User account is disabled.")

    clear_login_failures(rate_key)
    user.last_login_at = datetime.utcnow()
    db.commit()
    db.refresh(user)

    token, _jti, expires_in = create_access_token(user, remember_me=payload.remember_me)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=expires_in if payload.remember_me else None,
        httponly=True,
        samesite="lax",
        secure=False,  # Set True behind HTTPS in production
        path="/",
    )
    return LoginResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut.model_validate(user),
    )


@app.post("/api/auth/logout")
def logout(
    response: Response,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session_cookie: str | None = Cookie(default=None, alias=SESSION_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    raw_token = extract_raw_token(credentials, session_cookie)
    if raw_token:
        try:
            payload = decode_access_token(raw_token)
            jti = payload.get("jti")
            if jti and not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
                db.add(RevokedToken(jti=jti))
                db.commit()
        except HTTPException:
            pass
    response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@app.get("/api/auth/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)


@app.put("/api/auth/profile", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    current_user.full_name = payload.full_name.strip()
    current_user.department = payload.department.strip()
    current_user.role = payload.role.strip()
    db.commit()
    db.refresh(current_user)
    return UserOut.model_validate(current_user)


@app.post("/api/auth/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation password do not match.",
        )
    validate_password_strength(payload.new_password)
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "Password updated successfully."}


@app.post("/api/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    settings.reload_env()
    if not settings.is_smtp_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Email delivery is unavailable because SMTP is not configured on the server. "
                "Please configure SMTP_HOST and SMTP_FROM_EMAIL in backend/.env."
            ),
        )

    user = db.query(User).filter(func.lower(User.email) == payload.email.strip().lower()).first()
    if user and user.is_active:
        from datetime import timedelta

        raw_token = secrets.token_urlsafe(32)
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=datetime.utcnow() + timedelta(minutes=30),
            used=False,
        )
        db.add(reset_row)
        db.commit()

        reset_link = f"{settings.frontend_url}/reset-password?token={raw_token}"
        try:
            send_password_reset_email(user.email, user.full_name, reset_link)
        except RuntimeError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {
        "message": "If an account exists for that email address, a password reset link has been sent."
    }


@app.post("/api/auth/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    if payload.new_password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation password do not match.",
        )
    validate_password_strength(payload.new_password)

    tok_hash = hash_reset_token(payload.token.strip())
    reset_row = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == tok_hash)
        .first()
    )
    if not reset_row or reset_row.used or reset_row.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset link is invalid or has expired.",
        )

    user = db.query(User).filter(User.id == reset_row.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(status_code=404, detail="Associated user account not found.")

    user.password_hash = hash_password(payload.new_password)
    reset_row.used = True
    db.commit()
    return {"message": "Your password has been reset. You can now sign in with your new password."}


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.get("/api/dashboard/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    total_transformers = db.query(func.count(Transformer.id)).scalar() or 0
    high_risk = db.query(func.count(Transformer.id)).filter(Transformer.risk_category == "High").scalar() or 0
    medium_risk = db.query(func.count(Transformer.id)).filter(Transformer.risk_category == "Medium").scalar() or 0
    low_risk = db.query(func.count(Transformer.id)).filter(Transformer.risk_category == "Low").scalar() or 0
    active_alerts = (
        db.query(func.count(Alert.id)).filter(Alert.status.in_(["New", "Acknowledged"])).scalar() or 0
    )
    scheduled_maint = (
        db.query(func.count(MaintenanceRecord.id))
        .filter(MaintenanceRecord.status.in_(["Scheduled", "In Progress", "Delayed"]))
        .scalar()
        or 0
    )
    avg_risk = float(db.query(func.avg(Transformer.risk_score)).scalar() or 0.0)
    synthetic_count = (
        db.query(func.count(Transformer.id)).filter(Transformer.is_synthetic.is_(True)).scalar() or 0
    )

    latest_eval = db.query(ModelEvaluation).order_by(ModelEvaluation.trained_at.desc()).first()
    artifact_available = load_saved_model_artifact() is not None

    # Recent high-risk alerts
    alert_rows = (
        db.query(Alert, Transformer)
        .join(Transformer, Alert.transformer_pk == Transformer.id)
        .filter(Alert.status.in_(["New", "Acknowledged"]))
        .order_by(Alert.generated_at.desc())
        .limit(6)
        .all()
    )
    recent_alerts = [alert_to_dict(a, t) for a, t in alert_rows]

    # Recent maintenance
    maint_rows = (
        db.query(MaintenanceRecord, Transformer, Technician)
        .join(Transformer, MaintenanceRecord.transformer_pk == Transformer.id)
        .outerjoin(Technician, MaintenanceRecord.technician_id == Technician.id)
        .order_by(MaintenanceRecord.updated_at.desc())
        .limit(6)
        .all()
    )
    recent_maintenance = [maintenance_to_dict(m, t, tech) for m, t, tech in maint_rows]

    # Recently analysed transformers
    pred_rows = (
        db.query(Prediction, Transformer)
        .join(Transformer, Prediction.transformer_pk == Transformer.id)
        .order_by(Prediction.risk_score.desc())
        .limit(6)
        .all()
    )
    top_analysed = [prediction_to_dict(p, t) for p, t in pred_rows]

    return {
        "kpis": {
            "total_transformers": int(total_transformers),
            "high_risk_transformers": int(high_risk),
            "medium_risk_transformers": int(medium_risk),
            "low_risk_transformers": int(low_risk),
            "active_alerts": int(active_alerts),
            "scheduled_maintenance": int(scheduled_maint),
            "avg_risk_score": round(avg_risk, 1),
        },
        "data_notice": {
            "contains_synthetic": synthetic_count > 0,
            "synthetic_count": int(synthetic_count),
            "disclaimer": DEMO_DATA_DISCLAIMER if synthetic_count > 0 else "Operational dataset",
        },
        "remote_dataset_status": dataset_manager.get_status(),
        "model_summary": (
            {
                "trained": True,
                "artifact_available": artifact_available,
                "model_name": latest_eval.model_name,
                "model_source": latest_eval.model_source,
                "is_simulated": latest_eval.is_simulated,
                "roc_auc": latest_eval.roc_auc,
                "f1_score": latest_eval.f1_score,
                "trained_at": latest_eval.trained_at.isoformat(),
            }
            if latest_eval and artifact_available
            else {
                "trained": False,
                "artifact_available": artifact_available,
                "model_name": "Heuristic Demo Baseline (Not ML-Trained)",
                "model_source": "SIMULATED_DEMO",
                "is_simulated": True,
                "roc_auc": None,
                "f1_score": None,
                "trained_at": None,
            }
        ),
        "recent_alerts": recent_alerts,
        "recent_maintenance": recent_maintenance,
        "recently_analysed": top_analysed,
    }


@app.get("/api/dashboard/charts")
def dashboard_charts(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    transformers = db.query(Transformer).all()

    # 1. Risk distribution pie
    risk_counts = {"High": 0, "Medium": 0, "Low": 0}
    district_map: dict[str, dict[str, int]] = defaultdict(lambda: {"High": 0, "Medium": 0, "Low": 0})
    for t in transformers:
        risk_counts[t.risk_category] = risk_counts.get(t.risk_category, 0) + 1
        district_map[t.district][t.risk_category] = district_map[t.district].get(t.risk_category, 0) + 1

    risk_distribution = [
        {"name": "High Risk (70–100)", "category": "High", "value": risk_counts["High"], "color": "#DC2626"},
        {"name": "Medium Risk (40–69)", "category": "Medium", "value": risk_counts["Medium"], "color": "#7C3AED"},
        {"name": "Low Risk (0–39)", "category": "Low", "value": risk_counts["Low"], "color": "#16A34A"},
    ]

    # 2. Monthly breakdown history bar chart
    bdowns = db.query(BreakdownRecord).all()
    monthly_bd: dict[str, tuple[date, int]] = {}
    for b in bdowns:
        key = b.breakdown_date.strftime("%b %Y")
        sort_dt = date(b.breakdown_date.year, b.breakdown_date.month, 1)
        prev = monthly_bd.get(key)
        monthly_bd[key] = (sort_dt, (prev[1] if prev else 0) + 1)
    monthly_breakdowns = [
        {"month": k, "breakdowns": v[1]}
        for k, v in sorted(monthly_bd.items(), key=lambda kv: kv[1][0])
    ][-12:]

    # 3. Loading trend line chart (aggregated from LoadingRecord)
    load_agg = (
        db.query(
            LoadingRecord.month_label,
            func.min(LoadingRecord.record_date).label("sort_dt"),
            func.avg(LoadingRecord.peak_loading_pct).label("avg_peak"),
            func.avg(LoadingRecord.avg_loading_pct).label("mean_load"),
            func.avg(LoadingRecord.temperature_c).label("avg_temp"),
        )
        .group_by(LoadingRecord.month_label)
        .order_by(func.min(LoadingRecord.record_date).asc())
        .all()
    )
    loading_trend = [
        {
            "month": row.month_label,
            "peak_loading": round(float(row.avg_peak or 0), 1),
            "avg_loading": round(float(row.mean_load or 0), 1),
            "temperature_c": round(float(row.avg_temp or 0), 1) if row.avg_temp is not None else None,
        }
        for row in load_agg
    ]

    # 4. District-wise transformer risk chart
    district_risk = sorted(
        [
            {
                "district": dist,
                "High": counts["High"],
                "Medium": counts["Medium"],
                "Low": counts["Low"],
                "total": counts["High"] + counts["Medium"] + counts["Low"],
            }
            for dist, counts in district_map.items()
        ],
        key=lambda x: x["High"],
        reverse=True,
    )

    # 5. High-risk ranking chart (top 10)
    top_tfrs = (
        db.query(Transformer)
        .order_by(Transformer.risk_score.desc())
        .limit(10)
        .all()
    )
    high_risk_ranking = [
        {
            "transformer_id": t.transformer_id,
            "district": t.district,
            "risk_score": t.risk_score,
            "risk_category": t.risk_category,
            "peak_loading_pct": t.peak_loading_pct,
        }
        for t in top_tfrs
    ]

    # 6. Maintenance status chart
    maint_agg = (
        db.query(MaintenanceRecord.status, func.count(MaintenanceRecord.id))
        .group_by(MaintenanceRecord.status)
        .all()
    )
    status_colors = {
        "Scheduled": "#2563EB",
        "In Progress": "#7C3AED",
        "Completed": "#16A34A",
        "Delayed": "#DC2626",
    }
    maint_map = {s: int(c) for s, c in maint_agg}
    maintenance_status = [
        {"status": st, "count": maint_map.get(st, 0), "color": status_colors[st]}
        for st in ("Scheduled", "In Progress", "Completed", "Delayed")
    ]

    return {
        "risk_distribution": risk_distribution,
        "monthly_breakdowns": monthly_breakdowns,
        "loading_trend": loading_trend,
        "district_risk": district_risk,
        "high_risk_ranking": high_risk_ranking,
        "maintenance_status": maintenance_status,
    }


# ---------------------------------------------------------------------------
# Transformers CRUD
# ---------------------------------------------------------------------------
@app.get("/api/transformers")
def list_transformers(
    search: str = Query(default=""),
    district: str = Query(default=""),
    risk_category: str = Query(default=""),
    sort_by: str = Query(default="risk_score"),
    sort_dir: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=15, ge=1, le=200),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Transformer)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Transformer.transformer_id.ilike(like),
                Transformer.location.ilike(like),
                Transformer.district.ilike(like),
                Transformer.feeder_code.ilike(like),
            )
        )
    if district.strip():
        q = q.filter(Transformer.district == district.strip())
    if risk_category.strip():
        q = q.filter(Transformer.risk_category == risk_category.strip())

    total = q.count()

    sort_cols = {
        "risk_score": Transformer.risk_score,
        "transformer_id": Transformer.transformer_id,
        "peak_loading_pct": Transformer.peak_loading_pct,
        "capacity_kva": Transformer.capacity_kva,
        "historical_breakdown_count": Transformer.historical_breakdown_count,
        "last_maintenance_date": Transformer.last_maintenance_date,
    }
    order_col = sort_cols.get(sort_by, Transformer.risk_score)
    q = q.order_by(order_col.asc() if sort_dir == "asc" else order_col.desc())

    items = q.offset((page - 1) * page_size).limit(page_size).all()
    districts = [
        d[0] for d in db.query(Transformer.district).distinct().order_by(Transformer.district.asc()).all()
    ]

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": max(1, (total + page_size - 1) // page_size),
        "districts": districts,
        "items": [TransformerOut.model_validate(t).model_dump(mode="json") for t in items],
    }


@app.get("/api/transformers/{transformer_ref}")
def get_transformer_detail(
    transformer_ref: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    tfr = _get_transformer_or_404(db, transformer_ref)
    loading = (
        db.query(LoadingRecord)
        .filter(LoadingRecord.transformer_pk == tfr.id)
        .order_by(LoadingRecord.record_date.asc())
        .all()
    )
    breakdowns = (
        db.query(BreakdownRecord)
        .filter(BreakdownRecord.transformer_pk == tfr.id)
        .order_by(BreakdownRecord.breakdown_date.desc())
        .all()
    )
    maint_rows = (
        db.query(MaintenanceRecord, Technician)
        .outerjoin(Technician, MaintenanceRecord.technician_id == Technician.id)
        .filter(MaintenanceRecord.transformer_pk == tfr.id)
        .order_by(MaintenanceRecord.scheduled_date.desc())
        .all()
    )
    alerts = (
        db.query(Alert)
        .filter(Alert.transformer_pk == tfr.id)
        .order_by(Alert.generated_at.desc())
        .all()
    )
    pred = (
        db.query(Prediction)
        .filter(Prediction.transformer_pk == tfr.id)
        .order_by(Prediction.predicted_at.desc())
        .first()
    )

    return {
        "transformer": TransformerOut.model_validate(tfr).model_dump(mode="json"),
        "prediction": prediction_to_dict(pred, tfr) if pred else None,
        "loading_history": [
            {
                "id": r.id,
                "record_date": r.record_date.isoformat(),
                "month_label": r.month_label,
                "peak_loading_pct": r.peak_loading_pct,
                "avg_loading_pct": r.avg_loading_pct,
                "temperature_c": r.temperature_c,
                "is_synthetic": r.is_synthetic,
            }
            for r in loading
        ],
        "breakdown_history": [
            {
                "id": r.id,
                "breakdown_date": r.breakdown_date.isoformat(),
                "fault_type": r.fault_type,
                "severity": r.severity,
                "downtime_hours": r.downtime_hours,
                "cause_notes": r.cause_notes,
                "is_synthetic": r.is_synthetic,
            }
            for r in breakdowns
        ],
        "maintenance_history": [maintenance_to_dict(m, tfr, tech) for m, tech in maint_rows],
        "alerts": [alert_to_dict(a, tfr) for a in alerts],
    }


@app.post("/api/transformers", status_code=201)
def create_transformer(
    payload: TransformerCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    tid = payload.transformer_id.strip().upper()
    if db.query(Transformer).filter(Transformer.transformer_id == tid).first():
        raise HTTPException(status_code=409, detail=f"Transformer ID '{tid}' already exists.")

    # Compute transparent initial heuristic risk indicator until ML model predicts
    days_m = (date.today() - payload.last_maintenance_date).days if payload.last_maintenance_date else 180
    init_score = round(
        min(
            98.0,
            max(
                5.0,
                max(0.0, (payload.peak_loading_pct - 45.0) * 0.6)
                + min(28.0, payload.historical_breakdown_count * 5.5)
                + min(18.0, max(0.0, (days_m - 60) * 0.045))
                + min(12.0, payload.corrective_maintenance_count * 2.5),
            ),
        ),
        1,
    )
    tfr = Transformer(
        **{**payload.model_dump(), "transformer_id": tid},
        risk_score=init_score,
        risk_category=classify_risk(init_score),
        score_source="HEURISTIC_INITIAL",
        is_synthetic=False,
    )
    db.add(tfr)
    db.commit()
    db.refresh(tfr)
    return TransformerOut.model_validate(tfr).model_dump(mode="json")


@app.put("/api/transformers/{transformer_ref}")
def update_transformer(
    transformer_ref: str,
    payload: TransformerUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    tfr = _get_transformer_or_404(db, transformer_ref)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tfr, field, value)
    if tfr.score_source in ("HEURISTIC_INITIAL", "SIMULATED_DEMO"):
        days_m = (date.today() - tfr.last_maintenance_date).days if tfr.last_maintenance_date else 180
        new_score = round(
            min(
                98.0,
                max(
                    5.0,
                    max(0.0, (tfr.peak_loading_pct - 45.0) * 0.6)
                    + min(28.0, tfr.historical_breakdown_count * 5.5)
                    + min(18.0, max(0.0, (days_m - 60) * 0.045))
                    + min(12.0, tfr.corrective_maintenance_count * 2.5),
                ),
            ),
            1,
        )
        tfr.risk_score = new_score
        tfr.risk_category = classify_risk(new_score)
    db.commit()
    db.refresh(tfr)
    return TransformerOut.model_validate(tfr).model_dump(mode="json")


@app.delete("/api/transformers/{transformer_ref}")
def delete_transformer(
    transformer_ref: str,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    tfr = _get_transformer_or_404(db, transformer_ref)
    deleted_id = tfr.transformer_id
    db.delete(tfr)
    db.commit()
    return {"message": f"Transformer '{deleted_id}' deleted successfully.", "transformer_id": deleted_id}


# ---------------------------------------------------------------------------
# Remote Parquet Dataset & CSV Upload Management
# ---------------------------------------------------------------------------
@app.get("/api/dataset/status")
def dataset_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    uploads = db.query(UploadedDataset).order_by(UploadedDataset.uploaded_at.desc()).all()
    return {
        **dataset_manager.get_status(),
        "uploaded_datasets": [
            {
                "id": u.id,
                "filename": u.filename,
                "source_type": u.source_type,
                "partition": u.partition,
                "row_count": u.row_count,
                "column_count": u.column_count,
                "uploaded_by": u.uploaded_by,
                "uploaded_at": u.uploaded_at.isoformat(),
            }
            for u in uploads
        ],
    }


@app.post("/api/dataset/connect")
def dataset_connect(
    payload: DatasetConnectRequest | None = None,
    _user: User = Depends(get_current_user),
):
    refresh = payload.refresh if payload else False
    try:
        return dataset_manager.connect(refresh=refresh)
    except DatasetNotConfiguredError as exc:
        return JSONResponse(
            status_code=200,
            content={
                **dataset_manager.get_status(),
                "error_type": "NOT_CONFIGURED",
                "message": str(exc),
            },
        )
    except RemoteDatasetError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/dataset/load/train")
def dataset_load_train(
    payload: DatasetLoadRequest | None = None,
    _user: User = Depends(get_current_user),
):
    req = payload or DatasetLoadRequest()
    try:
        df = dataset_manager.load_partition("/train/", columns=req.columns, refresh=req.refresh)
        return {
            "status": "loaded",
            "partition": "/train/",
            "summary": inspect_dataframe(df, "/train/"),
            "schema_analysis": analyze_schema(df).to_dict(),
        }
    except DatasetNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (ValueError, RemoteDatasetError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/api/dataset/load/test")
def dataset_load_test(
    payload: DatasetLoadRequest | None = None,
    _user: User = Depends(get_current_user),
):
    req = payload or DatasetLoadRequest()
    try:
        df = dataset_manager.load_partition("/test/", columns=req.columns, refresh=req.refresh)
        return {
            "status": "loaded",
            "partition": "/test/",
            "summary": inspect_dataframe(df, "/test/"),
            "schema_analysis": analyze_schema(df).to_dict(),
        }
    except DatasetNotConfiguredError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except (ValueError, RemoteDatasetError) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.get("/api/dataset/schema")
def dataset_schema(
    partition: str = Query(default="/train/"),
    dataset_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    df, source_type, desc = _resolve_active_dataset_df(db, partition, dataset_id)
    info = inspect_dataframe(df, partition)
    return {
        "source_type": source_type,
        "description": desc,
        "columns": info["columns"],
        "schema_analysis": analyze_schema(df).to_dict(),
    }


@app.get("/api/dataset/statistics")
def dataset_statistics(
    partition: str = Query(default="/train/"),
    dataset_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    df, source_type, desc = _resolve_active_dataset_df(db, partition, dataset_id)
    return {
        "source_type": source_type,
        "description": desc,
        **inspect_dataframe(df, partition),
    }


@app.get("/api/dataset/preview")
def dataset_preview(
    partition: str = Query(default="/train/"),
    dataset_id: int | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    search: str = Query(default=""),
    columns: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    df, source_type, desc = _resolve_active_dataset_df(db, partition, dataset_id)
    selected_cols = [c.strip() for c in columns.split(",") if c.strip()] if columns else None
    return {
        "source_type": source_type,
        "description": desc,
        "partition": partition,
        **preview_dataframe(df, limit=limit, search=search, columns=selected_cols),
    }


@app.post("/api/dataset/upload", status_code=201)
async def upload_csv_dataset(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted for local upload.")

    content = await file.read()
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="CSV file exceeds maximum size limit of 25 MB.")
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    safe_stem = "".join(ch for ch in Path(file.filename).stem if ch.isalnum() or ch in ("-", "_"))[:40] or "dataset"
    stored_name = f"{safe_stem}_{secrets.token_hex(4)}.csv"
    stored_path = UPLOADS_DIR / stored_name
    stored_path.write_bytes(content)

    try:
        df = pd.read_csv(stored_path)
    except Exception as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid CSV format: {exc}") from exc

    info = inspect_dataframe(df, "upload")
    rec = UploadedDataset(
        filename=Path(file.filename).name,
        stored_path=str(stored_path),
        source_type="CSV_UPLOAD",
        partition="upload",
        row_count=info["row_count"],
        column_count=info["column_count"],
        schema_json=json.dumps(info["columns"]),
        uploaded_by=current_user.full_name,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {
        "id": rec.id,
        "filename": rec.filename,
        "row_count": rec.row_count,
        "column_count": rec.column_count,
        "schema_analysis": analyze_schema(df).to_dict(),
        "summary": info,
    }


# ---------------------------------------------------------------------------
# Machine Learning Model & Predictions
# ---------------------------------------------------------------------------
@app.get("/api/model/status")
def model_status(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    latest_eval = db.query(ModelEvaluation).order_by(ModelEvaluation.trained_at.desc()).first()
    artifact = load_saved_model_artifact()
    settings.reload_env()
    return {
        "artifact_available": artifact is not None,
        "model_trained": latest_eval is not None and artifact is not None,
        "latest_evaluation": evaluation_to_dict(latest_eval),
        "remote_train_loaded": dataset_manager.get_cached("/train/") is not None,
        "remote_manifest_configured": settings.is_manifest_configured,
    }


@app.post("/api/model/train")
def model_train(
    payload: ModelTrainRequest,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    source = payload.source
    try:
        if source == "synthetic_demo":
            ev = train_model_from_synthetic_demo(db, algorithm=payload.algorithm)
            return {
                "message": "Random Forest / ML demonstration model trained on synthetic data (clearly labelled as simulated).",
                "evaluation": evaluation_to_dict(ev),
            }

        if source == "uploaded":
            if not payload.dataset_id:
                raise HTTPException(status_code=400, detail="dataset_id is required when source='uploaded'.")
            df, _, desc = _resolve_active_dataset_df(db, dataset_id=payload.dataset_id)
            ev = train_model_from_external_df(db, df, payload.target_column, payload.algorithm, desc)
            return {"message": "Model trained on uploaded CSV dataset.", "evaluation": evaluation_to_dict(ev)}

        # 'remote' or 'auto'
        cached_train = dataset_manager.get_cached("/train/")
        if cached_train is not None:
            ev = train_model_from_external_df(
                db,
                cached_train,
                payload.target_column,
                payload.algorithm,
                "Remote Parquet /train/ partition",
            )
            return {"message": "Model trained on remote Parquet /train/ partition.", "evaluation": evaluation_to_dict(ev)}

        raise HTTPException(
            status_code=400,
            detail=(
                "Remote training dataset (/train/) is not loaded. "
                "Configure MANIFEST_URL and load /train/ to train on real data, or explicitly choose source='synthetic_demo' "
                "to train a clearly labelled demonstration model on the 329 synthetic transformers."
            ),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/model/metrics")
def model_metrics(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    evals = db.query(ModelEvaluation).order_by(ModelEvaluation.trained_at.desc()).limit(10).all()
    if not evals:
        return {
            "has_trained_model": False,
            "message": "No model has been trained yet. Train using remote labelled data or run the clearly labelled Synthetic Demo Model training.",
            "latest": None,
            "history": [],
        }
    return {
        "has_trained_model": True,
        "latest": evaluation_to_dict(evals[0]),
        "history": [evaluation_to_dict(e) for e in evals],
    }


@app.post("/api/model/predict")
def model_predict(
    payload: PredictRequest | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    req = payload or PredictRequest()
    try:
        result = run_predictions(db, transformer_ids=req.transformer_ids)
        alerts_created = 0
        if req.refresh_alerts:
            alerts_created = generate_alerts_from_state(db, source_label=result["model_source"])
        return {**result, "alerts_created": alerts_created}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/model/rankings")
def model_rankings(
    risk_category: str = Query(default=""),
    district: str = Query(default=""),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = (
        db.query(Prediction, Transformer)
        .join(Transformer, Prediction.transformer_pk == Transformer.id)
    )
    if risk_category.strip():
        q = q.filter(Prediction.risk_category == risk_category.strip())
    if district.strip():
        q = q.filter(Transformer.district == district.strip())

    rows = q.order_by(Prediction.risk_score.desc()).limit(limit).all()
    return {
        "count": len(rows),
        "rankings": [prediction_to_dict(p, t) for p, t in rows],
    }


# ---------------------------------------------------------------------------
# Alerts
# ---------------------------------------------------------------------------
@app.get("/api/alerts")
def list_alerts(
    search: str = Query(default=""),
    severity: str = Query(default=""),
    status_filter: str = Query(default="", alias="status"),
    category: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Alert, Transformer).join(Transformer, Alert.transformer_pk == Transformer.id)
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Alert.alert_code.ilike(like),
                Transformer.transformer_id.ilike(like),
                Alert.description.ilike(like),
                Transformer.location.ilike(like),
            )
        )
    if severity.strip():
        q = q.filter(Alert.severity == severity.strip())
    if status_filter.strip():
        q = q.filter(Alert.status == status_filter.strip())
    if category.strip():
        q = q.filter(Alert.category == category.strip())

    rows = q.order_by(Alert.generated_at.desc()).all()
    counts = {
        "new": db.query(func.count(Alert.id)).filter(Alert.status == "New").scalar() or 0,
        "acknowledged": db.query(func.count(Alert.id)).filter(Alert.status == "Acknowledged").scalar() or 0,
        "resolved": db.query(func.count(Alert.id)).filter(Alert.status == "Resolved").scalar() or 0,
    }
    return {
        "counts": counts,
        "items": [alert_to_dict(a, t) for a, t in rows],
    }


@app.post("/api/alerts/generate")
def trigger_alert_generation(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    created = generate_alerts_from_state(db)
    return {"alerts_created": created, "message": f"Generated {created} new alert(s) from current risk and threshold conditions."}


@app.put("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "Acknowledged"
    alert.acknowledged_at = datetime.utcnow()
    alert.acknowledged_by = current_user.full_name
    db.commit()
    tfr = db.query(Transformer).filter(Transformer.id == alert.transformer_pk).first()
    return alert_to_dict(alert, tfr)


@app.put("/api/alerts/{alert_id}/resolve")
def resolve_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found.")
    alert.status = "Resolved"
    if not alert.acknowledged_at:
        alert.acknowledged_at = datetime.utcnow()
        alert.acknowledged_by = current_user.full_name
    alert.resolved_at = datetime.utcnow()
    alert.resolved_by = current_user.full_name
    db.commit()
    tfr = db.query(Transformer).filter(Transformer.id == alert.transformer_pk).first()
    return alert_to_dict(alert, tfr)


# ---------------------------------------------------------------------------
# Preventive Maintenance & Technicians
# ---------------------------------------------------------------------------
@app.get("/api/technicians")
def list_technicians(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    techs = db.query(Technician).filter(Technician.is_active.is_(True)).order_by(Technician.name.asc()).all()
    return [
        {
            "id": t.id,
            "employee_code": t.employee_code,
            "name": t.name,
            "district": t.district,
            "specialization": t.specialization,
            "phone": t.phone,
        }
        for t in techs
    ]


@app.get("/api/maintenance")
def list_maintenance(
    status_filter: str = Query(default="", alias="status"),
    priority: str = Query(default=""),
    search: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = (
        db.query(MaintenanceRecord, Transformer, Technician)
        .join(Transformer, MaintenanceRecord.transformer_pk == Transformer.id)
        .outerjoin(Technician, MaintenanceRecord.technician_id == Technician.id)
    )
    if status_filter.strip():
        q = q.filter(MaintenanceRecord.status == status_filter.strip())
    if priority.strip():
        q = q.filter(MaintenanceRecord.priority == priority.strip())
    if search.strip():
        like = f"%{search.strip()}%"
        q = q.filter(
            or_(
                MaintenanceRecord.maintenance_code.ilike(like),
                Transformer.transformer_id.ilike(like),
                MaintenanceRecord.description.ilike(like),
                Transformer.district.ilike(like),
            )
        )
    rows = q.order_by(MaintenanceRecord.scheduled_date.desc()).all()
    today = date.today()
    counts = {
        "scheduled": db.query(func.count(MaintenanceRecord.id)).filter(MaintenanceRecord.status == "Scheduled").scalar() or 0,
        "in_progress": db.query(func.count(MaintenanceRecord.id)).filter(MaintenanceRecord.status == "In Progress").scalar() or 0,
        "completed": db.query(func.count(MaintenanceRecord.id)).filter(MaintenanceRecord.status == "Completed").scalar() or 0,
        "delayed": db.query(func.count(MaintenanceRecord.id)).filter(MaintenanceRecord.status == "Delayed").scalar() or 0,
        "overdue": db.query(func.count(MaintenanceRecord.id))
        .filter(
            MaintenanceRecord.status.in_(["Scheduled", "Delayed", "In Progress"]),
            MaintenanceRecord.scheduled_date < today,
        )
        .scalar()
        or 0,
    }
    return {
        "counts": counts,
        "items": [maintenance_to_dict(m, t, tech) for m, t, tech in rows],
    }


@app.post("/api/maintenance", status_code=201)
def create_maintenance(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    tfr = _get_transformer_or_404(db, payload.transformer_id)
    tech = None
    if payload.technician_id is not None:
        tech = db.query(Technician).filter(Technician.id == payload.technician_id).first()
        if not tech:
            raise HTTPException(status_code=404, detail="Selected technician not found.")

    rec = MaintenanceRecord(
        maintenance_code=next_maintenance_code(db),
        transformer_pk=tfr.id,
        technician_id=tech.id if tech else None,
        maintenance_type=payload.maintenance_type,
        description=payload.description,
        priority=payload.priority,
        scheduled_date=payload.scheduled_date,
        status="Scheduled",
        notes=payload.notes,
        is_synthetic=False,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return maintenance_to_dict(rec, tfr, tech)


@app.put("/api/maintenance/{maintenance_id}")
def update_maintenance(
    maintenance_id: int,
    payload: MaintenanceUpdate,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rec = db.query(MaintenanceRecord).filter(MaintenanceRecord.id == maintenance_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail="Maintenance record not found.")

    prev_status = rec.status
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rec, field, value)

    if rec.status == "Completed" and rec.completed_date is None:
        rec.completed_date = date.today()

    tfr = db.query(Transformer).filter(Transformer.id == rec.transformer_pk).first()
    if prev_status != "Completed" and rec.status == "Completed" and tfr is not None:
        sync_transformer_on_completion(tfr, rec)

    db.commit()
    db.refresh(rec)
    tech = db.query(Technician).filter(Technician.id == rec.technician_id).first() if rec.technician_id else None
    return maintenance_to_dict(rec, tfr, tech)


@app.get("/api/maintenance/calendar")
def maintenance_calendar(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2020, le=2035),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    rows = (
        db.query(MaintenanceRecord, Transformer, Technician)
        .join(Transformer, MaintenanceRecord.transformer_pk == Transformer.id)
        .outerjoin(Technician, MaintenanceRecord.technician_id == Technician.id)
        .order_by(MaintenanceRecord.scheduled_date.asc())
        .all()
    )
    events = []
    for m, t, tech in rows:
        if year and m.scheduled_date.year != year:
            continue
        if month and m.scheduled_date.month != month:
            continue
        events.append(
            {
                "id": m.id,
                "maintenance_code": m.maintenance_code,
                "transformer_id": t.transformer_id,
                "district": t.district,
                "scheduled_date": m.scheduled_date.isoformat(),
                "status": m.status,
                "priority": m.priority,
                "technician_name": tech.name if tech else "Unassigned",
                "description": m.description,
            }
        )
    return {"events": events}


# ---------------------------------------------------------------------------
# Analytics & Reports
# ---------------------------------------------------------------------------
@app.get("/api/reports/summary")
def reports_summary(
    district: str = Query(default=""),
    risk_category: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    q = db.query(Transformer)
    if district.strip():
        q = q.filter(Transformer.district == district.strip())
    if risk_category.strip():
        q = q.filter(Transformer.risk_category == risk_category.strip())

    tfrs = q.order_by(Transformer.risk_score.desc()).all()
    tfr_pks = [t.id for t in tfrs]

    high = sum(1 for t in tfrs if t.risk_category == "High")
    med = sum(1 for t in tfrs if t.risk_category == "Medium")
    low = sum(1 for t in tfrs if t.risk_category == "Low")
    avg_score = round(sum(t.risk_score for t in tfrs) / max(1, len(tfrs)), 1)
    contains_synthetic = any(t.is_synthetic for t in tfrs)

    active_alerts = (
        db.query(func.count(Alert.id))
        .filter(Alert.transformer_pk.in_(tfr_pks), Alert.status.in_(["New", "Acknowledged"]))
        .scalar()
        or 0
        if tfr_pks
        else 0
    )
    maint_total = (
        db.query(func.count(MaintenanceRecord.id))
        .filter(MaintenanceRecord.transformer_pk.in_(tfr_pks))
        .scalar()
        or 0
        if tfr_pks
        else 0
    )
    maint_completed = (
        db.query(func.count(MaintenanceRecord.id))
        .filter(MaintenanceRecord.transformer_pk.in_(tfr_pks), MaintenanceRecord.status == "Completed")
        .scalar()
        or 0
        if tfr_pks
        else 0
    )

    district_breakdown: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"district": "", "High": 0, "Medium": 0, "Low": 0, "avg_load": 0.0, "count": 0}
    )
    for t in tfrs:
        d = district_breakdown[t.district]
        d["district"] = t.district
        d[t.risk_category] += 1
        d["avg_load"] += t.peak_loading_pct
        d["count"] += 1
    district_rows = [
        {
            "district": v["district"],
            "High": v["High"],
            "Medium": v["Medium"],
            "Low": v["Low"],
            "total": v["count"],
            "avg_peak_loading": round(v["avg_load"] / max(1, v["count"]), 1),
        }
        for v in district_breakdown.values()
    ]
    district_rows.sort(key=lambda x: x["High"], reverse=True)

    return {
        "summary": {
            "total_transformers": len(tfrs),
            "high_risk": high,
            "medium_risk": med,
            "low_risk": low,
            "avg_risk_score": avg_score,
            "active_alerts": int(active_alerts),
            "scheduled_maintenance": int(maint_total - maint_completed),
            "completed_maintenance": int(maint_completed),
            "maintenance_completion_pct": round((maint_completed / max(1, maint_total)) * 100.0, 1) if maint_total else 0.0,
            "contains_synthetic": contains_synthetic,
            "disclaimer": DEMO_DATA_DISCLAIMER if contains_synthetic else "Operational dataset",
        },
        "district_breakdown": district_rows,
        "top_risk_transformers": [
            {
                "transformer_id": t.transformer_id,
                "district": t.district,
                "location": t.location,
                "capacity_kva": t.capacity_kva,
                "peak_loading_pct": t.peak_loading_pct,
                "temperature_c": t.temperature_c,
                "historical_breakdown_count": t.historical_breakdown_count,
                "last_maintenance_date": t.last_maintenance_date.isoformat() if t.last_maintenance_date else None,
                "risk_score": t.risk_score,
                "risk_category": t.risk_category,
                "score_source": t.score_source,
                "is_synthetic": t.is_synthetic,
            }
            for t in tfrs[:50]
        ],
    }


@app.get("/api/reports/export")
def export_report(
    export_format: str = Query(default="csv", alias="format", pattern="^(csv|pdf)$"),
    district: str = Query(default=""),
    risk_category: str = Query(default=""),
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    report = reports_summary(district=district, risk_category=risk_category, db=db, _user=_user)

    q = db.query(Transformer)
    if district.strip():
        q = q.filter(Transformer.district == district.strip())
    if risk_category.strip():
        q = q.filter(Transformer.risk_category == risk_category.strip())
    all_tfrs = q.order_by(Transformer.risk_score.desc()).all()

    if export_format == "csv":
        headers = [
            "Transformer ID",
            "District",
            "Location",
            "Zone",
            "Feeder",
            "Capacity (kVA)",
            "Peak Loading (%)",
            "Avg Loading (%)",
            "Temperature (C)",
            "Historical Breakdowns",
            "Preventive Maint",
            "Corrective Maint",
            "Last Maintenance Date",
            "Risk Score",
            "Risk Category",
            "Score Source",
            "Data Type",
        ]
        rows = [
            [
                t.transformer_id,
                t.district,
                t.location,
                t.zone_type,
                t.feeder_code,
                t.capacity_kva,
                t.peak_loading_pct,
                t.avg_loading_pct,
                t.temperature_c if t.temperature_c is not None else "N/A",
                t.historical_breakdown_count,
                t.preventive_maintenance_count,
                t.corrective_maintenance_count,
                t.last_maintenance_date.isoformat() if t.last_maintenance_date else "",
                t.risk_score,
                t.risk_category,
                t.score_source,
                "SIMULATED_DEMO" if t.is_synthetic else "OPERATIONAL",
            ]
            for t in all_tfrs
        ]
        data = build_csv_bytes(headers, rows)
        return Response(
            content=data,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="transformerguard_report.csv"'},
        )

    pdf_rows = [
        {
            "transformer_id": t.transformer_id,
            "district": t.district,
            "location": t.location,
            "capacity_kva": t.capacity_kva,
            "peak_loading_pct": t.peak_loading_pct,
            "temperature_c": t.temperature_c,
            "historical_breakdown_count": t.historical_breakdown_count,
            "risk_score": t.risk_score,
            "risk_category": t.risk_category,
            "score_source": t.score_source,
            "is_synthetic": t.is_synthetic,
        }
        for t in all_tfrs[:25]
    ]
    pdf_bytes = build_pdf_report(
        summary=report["summary"],
        high_risk_rows=pdf_rows,
        district_filter=district or None,
        risk_filter=risk_category or None,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="transformerguard_report.pdf"'},
    )
