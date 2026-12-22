from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="DISCOM Engineer", nullable=False)
    department: Mapped[str] = mapped_column(String(120), default="Distribution Operations", nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class Technician(Base):
    __tablename__ = "technicians"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    employee_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    district: Mapped[str] = mapped_column(String(100), nullable=False)
    specialization: Mapped[str] = mapped_column(String(120), default="Distribution Transformers", nullable=False)
    phone: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    maintenance_records: Mapped[list["MaintenanceRecord"]] = relationship(
        back_populates="technician"
    )


class Transformer(Base):
    __tablename__ = "transformers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transformer_id: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    district: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    location: Mapped[str] = mapped_column(String(200), nullable=False)
    zone_type: Mapped[str] = mapped_column(String(20), default="Urban", nullable=False)  # Urban / Rural
    feeder_code: Mapped[str] = mapped_column(String(50), default="FDR-01", nullable=False)
    capacity_kva: Mapped[float] = mapped_column(Float, nullable=False)
    install_year: Mapped[int] = mapped_column(Integer, default=2016, nullable=False)
    peak_loading_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    avg_loading_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    oil_level_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    historical_breakdown_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    preventive_maintenance_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    corrective_maintenance_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_maintenance_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    last_fault_type: Mapped[str | None] = mapped_column(String(120), nullable=True)
    work_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Latest risk score metadata
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, index=True, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(20), default="Low", index=True, nullable=False)
    score_source: Mapped[str] = mapped_column(String(60), default="SIMULATED_DEMO", nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    loading_records: Mapped[list["LoadingRecord"]] = relationship(
        back_populates="transformer", cascade="all, delete-orphan"
    )
    breakdown_records: Mapped[list["BreakdownRecord"]] = relationship(
        back_populates="transformer", cascade="all, delete-orphan"
    )
    maintenance_records: Mapped[list["MaintenanceRecord"]] = relationship(
        back_populates="transformer", cascade="all, delete-orphan"
    )
    alerts: Mapped[list["Alert"]] = relationship(
        back_populates="transformer", cascade="all, delete-orphan"
    )
    predictions: Mapped[list["Prediction"]] = relationship(
        back_populates="transformer", cascade="all, delete-orphan"
    )


class LoadingRecord(Base):
    __tablename__ = "loading_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transformer_pk: Mapped[int] = mapped_column(
        ForeignKey("transformers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    record_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    month_label: Mapped[str] = mapped_column(String(20), nullable=False)
    peak_loading_pct: Mapped[float] = mapped_column(Float, nullable=False)
    avg_loading_pct: Mapped[float] = mapped_column(Float, nullable=False)
    temperature_c: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    transformer: Mapped["Transformer"] = relationship(back_populates="loading_records")


class BreakdownRecord(Base):
    __tablename__ = "breakdown_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transformer_pk: Mapped[int] = mapped_column(
        ForeignKey("transformers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    breakdown_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    fault_type: Mapped[str] = mapped_column(String(120), nullable=False)
    severity: Mapped[str] = mapped_column(String(30), default="Medium", nullable=False)
    downtime_hours: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cause_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    transformer: Mapped["Transformer"] = relationship(back_populates="breakdown_records")


class MaintenanceRecord(Base):
    __tablename__ = "maintenance_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    maintenance_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    transformer_pk: Mapped[int] = mapped_column(
        ForeignKey("transformers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    technician_id: Mapped[int | None] = mapped_column(
        ForeignKey("technicians.id", ondelete="SET NULL"), nullable=True
    )
    maintenance_type: Mapped[str] = mapped_column(String(40), default="Preventive", nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="Medium", nullable=False)  # Low/Medium/High/Critical
    scheduled_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    completed_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Scheduled", index=True, nullable=False)
    inspection_results: Mapped[str | None] = mapped_column(Text, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    transformer: Mapped["Transformer"] = relationship(back_populates="maintenance_records")
    technician: Mapped["Technician | None"] = relationship(back_populates="maintenance_records")


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    alert_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    transformer_pk: Mapped[int] = mapped_column(
        ForeignKey("transformers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(20), index=True, nullable=False)  # High/Medium/Low/Critical
    description: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(60), default="RULE_BASED_DEMO", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="New", index=True, nullable=False)  # New/Acknowledged/Resolved
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    acknowledged_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    transformer: Mapped["Transformer"] = relationship(back_populates="alerts")


class Prediction(Base):
    __tablename__ = "predictions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    transformer_pk: Mapped[int] = mapped_column(
        ForeignKey("transformers.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    model_source: Mapped[str] = mapped_column(String(60), nullable=False)  # REAL_DATASET_MODEL / SYNTHETIC_DEMO_MODEL / SIMULATED_DEMO
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    failure_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    risk_score: Mapped[float] = mapped_column(Float, index=True, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    rank_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    inspection_priority: Mapped[str] = mapped_column(String(40), nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    contributing_factors_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    transformer: Mapped["Transformer"] = relationship(back_populates="predictions")


class UploadedDataset(Base):
    __tablename__ = "uploaded_datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), default="CSV_UPLOAD", nullable=False)  # CSV_UPLOAD / REMOTE_PARQUET
    partition: Mapped[str] = mapped_column(String(40), default="upload", nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    schema_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    uploaded_by: Mapped[str | None] = mapped_column(String(150), nullable=True)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ModelEvaluation(Base):
    __tablename__ = "model_evaluations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    algorithm: Mapped[str] = mapped_column(String(100), nullable=False)
    model_source: Mapped[str] = mapped_column(String(60), nullable=False)  # REAL_DATASET_MODEL / SYNTHETIC_DEMO_MODEL
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Trained", nullable=False)
    dataset_description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    split_strategy: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    target_column: Mapped[str | None] = mapped_column(String(120), nullable=True)
    feature_columns_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    dataset_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    train_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    validation_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    training_duration_sec: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    f1_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    roc_auc: Mapped[float | None] = mapped_column(Float, nullable=True)
    confusion_matrix_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    ranking_metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    baseline_metrics_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    feature_importance_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    comparison_models_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    artifact_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
