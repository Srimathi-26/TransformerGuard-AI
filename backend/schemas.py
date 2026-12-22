from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ---------- Auth ----------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)
    remember_me: bool = False


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)
    department: str = Field(default="Distribution Operations", max_length=120)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=120)
    role: str = Field(min_length=2, max_length=50)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=4, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)
    confirm_password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str
    department: str
    created_at: datetime
    last_login_at: datetime | None = None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


# ---------- Transformers ----------
class TransformerBase(BaseModel):
    transformer_id: str = Field(min_length=2, max_length=50)
    district: str = Field(min_length=2, max_length=100)
    location: str = Field(min_length=2, max_length=200)
    zone_type: str = Field(default="Urban", pattern="^(Urban|Rural|Semi-Urban)$")
    feeder_code: str = Field(default="FDR-01", max_length=50)
    capacity_kva: float = Field(gt=0, le=50000)
    install_year: int = Field(default=2016, ge=1960, le=2030)
    peak_loading_pct: float = Field(default=0.0, ge=0, le=250)
    avg_loading_pct: float = Field(default=0.0, ge=0, le=200)
    temperature_c: float | None = Field(default=None, ge=-10, le=180)
    oil_level_pct: float | None = Field(default=None, ge=0, le=100)
    historical_breakdown_count: int = Field(default=0, ge=0, le=500)
    preventive_maintenance_count: int = Field(default=0, ge=0, le=500)
    corrective_maintenance_count: int = Field(default=0, ge=0, le=500)
    last_maintenance_date: date | None = None
    last_fault_type: str | None = None
    work_notes: str | None = None


class TransformerCreate(TransformerBase):
    pass


class TransformerUpdate(BaseModel):
    district: str | None = Field(default=None, min_length=2, max_length=100)
    location: str | None = Field(default=None, min_length=2, max_length=200)
    zone_type: str | None = Field(default=None, pattern="^(Urban|Rural|Semi-Urban)$")
    feeder_code: str | None = Field(default=None, max_length=50)
    capacity_kva: float | None = Field(default=None, gt=0, le=50000)
    install_year: int | None = Field(default=None, ge=1960, le=2030)
    peak_loading_pct: float | None = Field(default=None, ge=0, le=250)
    avg_loading_pct: float | None = Field(default=None, ge=0, le=200)
    temperature_c: float | None = Field(default=None, ge=-10, le=180)
    oil_level_pct: float | None = Field(default=None, ge=0, le=100)
    historical_breakdown_count: int | None = Field(default=None, ge=0, le=500)
    preventive_maintenance_count: int | None = Field(default=None, ge=0, le=500)
    corrective_maintenance_count: int | None = Field(default=None, ge=0, le=500)
    last_maintenance_date: date | None = None
    last_fault_type: str | None = None
    work_notes: str | None = None


class TransformerOut(TransformerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    risk_score: float
    risk_category: str
    score_source: str
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class LoadingRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    record_date: date
    month_label: str
    peak_loading_pct: float
    avg_loading_pct: float
    temperature_c: float | None = None
    is_synthetic: bool


class BreakdownRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    breakdown_date: date
    fault_type: str
    severity: str
    downtime_hours: float
    cause_notes: str | None = None
    is_synthetic: bool


class TechnicianOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    name: str
    district: str
    specialization: str
    phone: str


class MaintenanceCreate(BaseModel):
    transformer_id: str
    technician_id: int | None = None
    maintenance_type: str = Field(default="Preventive", pattern="^(Preventive|Corrective|Inspection|Emergency)$")
    description: str = Field(min_length=3, max_length=1000)
    priority: str = Field(default="Medium", pattern="^(Low|Medium|High|Critical)$")
    scheduled_date: date
    notes: str | None = None


class MaintenanceUpdate(BaseModel):
    technician_id: int | None = None
    maintenance_type: str | None = Field(default=None, pattern="^(Preventive|Corrective|Inspection|Emergency)$")
    description: str | None = None
    priority: str | None = Field(default=None, pattern="^(Low|Medium|High|Critical)$")
    scheduled_date: date | None = None
    completed_date: date | None = None
    status: str | None = Field(default=None, pattern="^(Scheduled|In Progress|Completed|Delayed)$")
    inspection_results: str | None = None
    notes: str | None = None


class MaintenanceOut(BaseModel):
    id: int
    maintenance_code: str
    transformer_pk: int
    transformer_id: str
    district: str
    location: str
    technician_id: int | None = None
    technician_name: str | None = None
    maintenance_type: str
    description: str
    priority: str
    scheduled_date: date
    completed_date: date | None = None
    status: str
    inspection_results: str | None = None
    notes: str | None = None
    is_synthetic: bool
    created_at: datetime
    updated_at: datetime


class AlertOut(BaseModel):
    id: int
    alert_code: str
    transformer_pk: int
    transformer_id: str
    district: str
    location: str
    category: str
    severity: str
    description: str
    recommended_action: str
    source: str
    status: str
    generated_at: datetime
    acknowledged_at: datetime | None = None
    acknowledged_by: str | None = None
    resolved_at: datetime | None = None
    resolved_by: str | None = None
    is_synthetic: bool


class ContributingFactor(BaseModel):
    feature: str
    label: str
    value: Any
    contribution: float
    direction: str  # increases_risk / decreases_risk / neutral
    explanation: str


class PredictionOut(BaseModel):
    id: int | None = None
    transformer_pk: int
    transformer_id: str
    district: str
    location: str
    capacity_kva: float
    peak_loading_pct: float
    historical_breakdown_count: int
    last_maintenance_date: date | None = None
    model_name: str
    model_source: str
    is_simulated: bool
    failure_probability: float | None = None
    risk_score: float
    risk_category: str
    rank_position: int | None = None
    inspection_priority: str
    recommended_action: str
    contributing_factors: list[ContributingFactor] = []
    predicted_at: datetime | None = None


# ---------- Dataset ----------
class DatasetConnectRequest(BaseModel):
    refresh: bool = False


class DatasetLoadRequest(BaseModel):
    columns: list[str] | None = None
    refresh: bool = False


# ---------- Model Training ----------
class ModelTrainRequest(BaseModel):
    source: str = Field(default="auto", pattern="^(auto|remote|synthetic_demo|uploaded)$")
    target_column: str | None = None
    algorithm: str = Field(default="RandomForest", pattern="^(RandomForest|GradientBoosting)$")
    dataset_id: int | None = None


class PredictRequest(BaseModel):
    transformer_ids: list[str] | None = None
    refresh_alerts: bool = False
