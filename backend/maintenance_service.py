"""Preventive Maintenance scheduling and tracking service."""
from __future__ import annotations

from datetime import date

from sqlalchemy.orm import Session

from models import MaintenanceRecord, Technician, Transformer


def next_maintenance_code(db: Session) -> str:
    last = db.query(MaintenanceRecord).order_by(MaintenanceRecord.id.desc()).first()
    seq = (last.id + 1) if last else 1
    while db.query(MaintenanceRecord).filter(MaintenanceRecord.maintenance_code == f"MNT-{seq:04d}").first():
        seq += 1
    return f"MNT-{seq:04d}"


def maintenance_to_dict(
    rec: MaintenanceRecord,
    tfr: Transformer,
    tech: Technician | None,
) -> dict:
    return {
        "id": rec.id,
        "maintenance_code": rec.maintenance_code,
        "transformer_pk": tfr.id,
        "transformer_id": tfr.transformer_id,
        "district": tfr.district,
        "location": tfr.location,
        "technician_id": tech.id if tech else None,
        "technician_name": tech.name if tech else None,
        "maintenance_type": rec.maintenance_type,
        "description": rec.description,
        "priority": rec.priority,
        "scheduled_date": rec.scheduled_date.isoformat() if rec.scheduled_date else None,
        "completed_date": rec.completed_date.isoformat() if rec.completed_date else None,
        "status": rec.status,
        "inspection_results": rec.inspection_results,
        "notes": rec.notes,
        "is_synthetic": rec.is_synthetic,
        "created_at": rec.created_at.isoformat() if rec.created_at else None,
        "updated_at": rec.updated_at.isoformat() if rec.updated_at else None,
    }


def sync_transformer_on_completion(
    tfr: Transformer,
    rec: MaintenanceRecord,
) -> None:
    """When a maintenance task completes, update the transformer's maintenance date and counters."""
    comp_date = rec.completed_date or date.today()
    if tfr.last_maintenance_date is None or comp_date >= tfr.last_maintenance_date:
        tfr.last_maintenance_date = comp_date
    if rec.maintenance_type == "Preventive":
        tfr.preventive_maintenance_count = (tfr.preventive_maintenance_count or 0) + 1
    elif rec.maintenance_type in ("Corrective", "Emergency"):
        tfr.corrective_maintenance_count = (tfr.corrective_maintenance_count or 0) + 1
