from __future__ import annotations

import json
import logging
import random
from datetime import date, datetime, timedelta

from sqlalchemy.orm import Session

from auth import hash_password
from config import classify_risk
from models import (
    Alert,
    BreakdownRecord,
    LoadingRecord,
    MaintenanceRecord,
    Prediction,
    Technician,
    Transformer,
    User,
)

logger = logging.getLogger(__name__)

# Odisha districts with realistic urban/rural demo feeder locations (masked/synthetic)
ODISHA_LOCATIONS: dict[str, dict[str, list[str]]] = {
    "Khordha": {
        "Urban": ["Bhubaneswar Unit-4", "Saheed Nagar Zone-B", "Patia Sector-2", "Chandrasekharpur", "Old Town Grid-1"],
        "Rural": ["Jatni Outskirts", "Balianta Feeder-3", "Tangi Rural Pocket", "Balipatna Cluster"],
    },
    "Cuttack": {
        "Urban": ["Buxi Bazaar", "CDA Sector-6", "Link Road Grid", "Chaudhury Bazaar"],
        "Rural": ["Athagarh Rural", "Niali Feeder-2", "Salipur Cluster", "Tangi-Choudwar"],
    },
    "Puri": {
        "Urban": ["Grand Road North", "Penthakata Zone", "Station Road Grid"],
        "Rural": ["Pipili Block-A", "Konark Coastal Feeder", "Nimapada Rural", "Satyabadi Pocket"],
    },
    "Ganjam": {
        "Urban": ["Berhampur Town-1", "Gajapati Nagar", "Bhanjanagar Center"],
        "Rural": ["Aska Rural Feeder", "Chhatrapur Outskirts", "Hinjilicut Cluster", "Digapahandi"],
    },
    "Balasore": {
        "Urban": ["Balasore Station Grid", "Sahadevkhunta", "Remuna Town"],
        "Rural": ["Jaleswar Feeder-1", "Bhograi Rural", "Soro Cluster", "Nilgiri Foothills"],
    },
    "Sambalpur": {
        "Urban": ["Ainthapali Grid", "Dhanupali Zone", "Burla Sector-3"],
        "Rural": ["Kuchinda Rural", "Rairakhol Feeder", "Jujomura Pocket"],
    },
    "Sundargarh": {
        "Urban": ["Rourkela Civil Twp", "Panposh Grid", "Rajgangpur Town"],
        "Rural": ["Bonai Rural", "Lephripada Feeder", "Hemgir Cluster"],
    },
    "Angul": {
        "Urban": ["Angul Industrial Fringe", "Talcher Town Grid", "Nalco Nagar Fringe"],
        "Rural": ["Banarpal Rural", "Athmallik Feeder", "Pallahara Pocket"],
    },
    "Koraput": {
        "Urban": ["Jeypore Town-2", "Koraput Grid", "Sunabeda Sector"],
        "Rural": ["Semiliguda Rural", "Pottangi Feeder", "Lamtaput Pocket"],
    },
    "Mayurbhanj": {
        "Urban": ["Baripada Station Road", "Rairangpur Town"],
        "Rural": ["Udala Rural", "Karanjia Feeder", "Betnoti Cluster"],
    },
    "Jajpur": {
        "Urban": ["Jajpur Road Grid", "Byasanagar Zone"],
        "Rural": ["Dharmasala Rural", "Korei Feeder", "Bari Pocket"],
    },
    "Kendrapara": {
        "Urban": ["Kendrapara Town-1", "Pattamundai Center"],
        "Rural": ["Aul Rural Feeder", "Rajkanika Coastal", "Mahakalapada"],
    },
}

FAULT_TYPES = [
    "Winding Overheating",
    "Bushing Flashover",
    "Oil Leakage / Low Dielectric",
    "Fuse Blowout (HT Side)",
    "LT Cable Joint Failure",
    "Tap Changer Malfunction",
    "Lightning Surge Arrestor Damage",
    "Phase Unbalance Overload",
    "Neutral Conductor Open",
]

TECHNICIAN_SEED = [
    ("TECH-001", "Subhashree Nayak", "Khordha", "Transformer Diagnostics & Oil Testing", "+91-94370-11001"),
    ("TECH-002", "Debasis Mohanty", "Cuttack", "HT/LT Protection & Bushing Repair", "+91-94370-11002"),
    ("TECH-003", "Rakesh Kumar Sahoo", "Puri", "Coastal Insulation & Surge Arrestors", "+91-94370-11003"),
    ("TECH-004", "Ananya Tripathy", "Ganjam", "Load Balancing & Thermal Imaging", "+91-94370-11004"),
    ("TECH-005", "Manoj Kumar Behera", "Balasore", "Preventive Maintenance & Tap Changers", "+91-94370-11005"),
    ("TECH-006", "Prakash Chandra Dash", "Sambalpur", "Distribution Substation Overhaul", "+91-94370-11006"),
    ("TECH-007", "Smita Rani Jena", "Sundargarh", "Industrial Feeder Protection", "+91-94370-11007"),
    ("TECH-008", "Bikash Ranjan Panda", "Angul", "Heavy Load Thermal Diagnostics", "+91-94370-11008"),
]

CAPACITIES_KVA = [25, 63, 100, 100, 160, 250, 250, 315, 500, 630]


def _month_label(d: date) -> str:
    return d.strftime("%b %Y")


def _build_demo_months(reference_date: date, count: int = 12) -> list[date]:
    months = []
    year, month = reference_date.year, reference_date.month
    for offset in range(count - 1, -1, -1):
        m = month - offset
        y = year
        while m <= 0:
            m += 12
            y -= 1
        months.append(date(y, m, 15))
    return months


def _simulated_risk_score(
    peak_loading: float,
    breakdowns: int,
    days_since_maint: int,
    corrective_count: int,
    temperature_c: float | None,
    age_years: int,
    rng: random.Random,
) -> tuple[float, list[dict]]:
    """Transparent heuristic score used ONLY for initial synthetic demo display."""
    load_term = max(0.0, (peak_loading - 45.0) * 0.62)
    breakdown_term = min(28.0, breakdowns * 5.5)
    maint_term = min(18.0, max(0.0, (days_since_maint - 60) * 0.045))
    corrective_term = min(12.0, corrective_count * 2.5)
    temp_term = max(0.0, ((temperature_c or 68.0) - 62.0) * 0.45)
    age_term = max(0.0, (age_years - 5) * 0.9)
    jitter = rng.uniform(-3.0, 3.0)

    raw = load_term + breakdown_term + maint_term + corrective_term + temp_term + age_term + jitter
    score = round(min(98.5, max(5.0, raw)), 1)

    factors = [
        {
            "feature": "peak_loading_pct",
            "label": "Peak Loading (%)",
            "value": round(peak_loading, 1),
            "contribution": round(load_term, 2),
            "direction": "increases_risk" if load_term > 20 else "decreases_risk",
            "explanation": (
                f"Peak loading at {peak_loading:.1f}% is near/above safe thermal limit."
                if peak_loading >= 85
                else f"Peak loading at {peak_loading:.1f}% is within moderate/normal operating range."
            ),
        },
        {
            "feature": "historical_breakdown_count",
            "label": "Historical Breakdowns",
            "value": breakdowns,
            "contribution": round(breakdown_term, 2),
            "direction": "increases_risk" if breakdowns >= 2 else "decreases_risk",
            "explanation": (
                f"Recorded {breakdowns} historical breakdown(s) in synthetic demo log."
                if breakdowns > 0
                else "No historical breakdowns recorded in synthetic demo log."
            ),
        },
        {
            "feature": "days_since_maintenance",
            "label": "Days Since Maintenance",
            "value": days_since_maint,
            "contribution": round(maint_term, 2),
            "direction": "increases_risk" if days_since_maint > 210 else "decreases_risk",
            "explanation": (
                f"Last maintenance was {days_since_maint} days ago (overdue interval)."
                if days_since_maint > 210
                else f"Maintained {days_since_maint} days ago."
            ),
        },
        {
            "feature": "corrective_maintenance_count",
            "label": "Corrective Maintenance",
            "value": corrective_count,
            "contribution": round(corrective_term, 2),
            "direction": "increases_risk" if corrective_count >= 2 else "neutral",
            "explanation": f"{corrective_count} corrective intervention(s) recorded.",
        },
        {
            "feature": "temperature_c",
            "label": "Top-Oil Temperature (°C)",
            "value": round(temperature_c, 1) if temperature_c is not None else "N/A",
            "contribution": round(temp_term, 2),
            "direction": "increases_risk" if (temperature_c or 0) >= 82 else "neutral",
            "explanation": (
                f"Elevated top-oil temperature ({temperature_c:.1f} °C)."
                if temperature_c is not None and temperature_c >= 82
                else "Temperature reading within typical operating range."
            ),
        },
    ]
    factors.sort(key=lambda f: f["contribution"], reverse=True)
    return score, factors


def seed_database(db: Session, target_transformer_count: int = 329) -> dict:
    """Idempotent seed for demo user, technicians, and 329 synthetic Odisha DISCOM transformers."""
    summary = {"users_created": 0, "technicians_created": 0, "transformers_created": 0}

    # 1. Seed default demo accounts
    demo_users = [
        (
            "engineer@nexora.odisha.gov.in",
            "Arjun Mohanty",
            "Lead DISCOM Engineer",
            "Predictive Asset Health",
            "Nexora@2027",
        ),
        (
            "admin@transformerguard.ai",
            "Priya Patnaik",
            "Superintending Engineer",
            "Distribution Operations",
            "Admin@2027",
        ),
    ]
    for email, name, role, dept, password in demo_users:
        if not db.query(User).filter(User.email == email).first():
            db.add(
                User(
                    email=email,
                    full_name=name,
                    role=role,
                    department=dept,
                    password_hash=hash_password(password),
                )
            )
            summary["users_created"] += 1

    # 2. Seed technicians
    tech_map: dict[str, Technician] = {}
    for code, name, dist, spec, phone in TECHNICIAN_SEED:
        existing = db.query(Technician).filter(Technician.employee_code == code).first()
        if not existing:
            tech = Technician(
                employee_code=code,
                name=name,
                district=dist,
                specialization=spec,
                phone=phone,
            )
            db.add(tech)
            db.flush()
            tech_map[dist] = tech
            summary["technicians_created"] += 1
        else:
            tech_map[dist] = existing
    all_techs = list(tech_map.values())

    # 3. Check if transformers already exist
    if db.query(Transformer).count() > 0:
        db.commit()
        return summary

    rng = random.Random(202704)
    # Fixed reference date near end of May 2026? Wait, use current local date 2026-12-22
    # so recent activity, upcoming maintenance, and April–May 2026 history all align cleanly.
    today = date(2026, 12, 22)
    months = _build_demo_months(today, count=12)  # Jan 2026 .. Dec 2026 (covers before Apr & Apr-May 2026!)

    districts = list(ODISHA_LOCATIONS.keys())
    alert_seq = 1
    maint_seq = 1

    for idx in range(1, target_transformer_count + 1):
        tfr_id = f"TFR-{idx:03d}"
        district = districts[(idx - 1) % len(districts)]
        zone_type = "Urban" if rng.random() < 0.48 else "Rural"
        loc_list = ODISHA_LOCATIONS[district][zone_type]
        location = f"{rng.choice(loc_list)} — Sub-{rng.randint(1, 9)}"
        feeder_code = f"{district[:3].upper()}-FDR-{rng.randint(1, 12):02d}"
        capacity = rng.choice(CAPACITIES_KVA)

        # Create realistic distribution: ~15% high risk, ~30% medium risk, ~55% low risk
        profile_roll = rng.random()
        if profile_roll < 0.16:
            profile = "high"
        elif profile_roll < 0.46:
            profile = "medium"
        else:
            profile = "low"

        if profile == "high":
            install_year = rng.randint(2007, 2016)
            peak_loading = round(rng.uniform(91.0, 126.0), 1)
            avg_loading = round(peak_loading * rng.uniform(0.70, 0.84), 1)
            temperature_c = round(rng.uniform(82.0, 104.0), 1)
            oil_level = round(rng.uniform(62.0, 81.0), 1)
            breakdowns = rng.randint(3, 7)
            prev_maint = rng.randint(0, 2)
            corr_maint = rng.randint(2, 5)
            days_since_maint = rng.randint(240, 560)
        elif profile == "medium":
            install_year = rng.randint(2013, 2020)
            peak_loading = round(rng.uniform(70.0, 94.0), 1)
            avg_loading = round(peak_loading * rng.uniform(0.62, 0.78), 1)
            temperature_c = round(rng.uniform(67.0, 84.0), 1)
            oil_level = round(rng.uniform(76.0, 91.0), 1)
            breakdowns = rng.randint(1, 3)
            prev_maint = rng.randint(1, 4)
            corr_maint = rng.randint(1, 2)
            days_since_maint = rng.randint(110, 290)
        else:
            install_year = rng.randint(2017, 2025)
            peak_loading = round(rng.uniform(32.0, 71.0), 1)
            avg_loading = round(peak_loading * rng.uniform(0.55, 0.74), 1)
            temperature_c = round(rng.uniform(46.0, 68.0), 1)
            oil_level = round(rng.uniform(86.0, 99.0), 1)
            breakdowns = 0 if rng.random() < 0.72 else 1
            prev_maint = rng.randint(2, 6)
            corr_maint = 0 if rng.random() < 0.8 else 1
            days_since_maint = rng.randint(15, 145)

        last_maint_date = today - timedelta(days=days_since_maint)
        last_fault = rng.choice(FAULT_TYPES) if breakdowns > 0 else None
        age_years = today.year - install_year

        score, factors = _simulated_risk_score(
            peak_loading=peak_loading,
            breakdowns=breakdowns,
            days_since_maint=days_since_maint,
            corrective_count=corr_maint,
            temperature_c=temperature_c,
            age_years=age_years,
            rng=rng,
        )
        risk_category = classify_risk(score)

        # Occasional missing temperature for realistic UI handling
        temp_stored = None if rng.random() < 0.04 else temperature_c

        notes = (
            f"[DEMO] {zone_type} feeder serving ~{int(capacity * rng.uniform(0.9, 1.8))} consumers. "
            + (
                f"Recurring {last_fault.lower()} flagged in routine patrol notes."
                if risk_category == "High" and last_fault
                else "Operating within expected baseline per synthetic inspection log."
            )
        )

        tfr = Transformer(
            transformer_id=tfr_id,
            district=district,
            location=location,
            zone_type=zone_type,
            feeder_code=feeder_code,
            capacity_kva=float(capacity),
            install_year=install_year,
            peak_loading_pct=peak_loading,
            avg_loading_pct=avg_loading,
            temperature_c=temp_stored,
            oil_level_pct=oil_level,
            historical_breakdown_count=breakdowns,
            preventive_maintenance_count=prev_maint,
            corrective_maintenance_count=corr_maint,
            last_maintenance_date=last_maint_date,
            last_fault_type=last_fault,
            work_notes=notes,
            risk_score=score,
            risk_category=risk_category,
            score_source="SIMULATED_DEMO",
            is_synthetic=True,
        )
        db.add(tfr)
        db.flush()

        # 12 monthly loading records (covers summer Odisha peak in Apr-Jun!)
        for m_date in months:
            seasonal = 1.0
            if m_date.month in (4, 5, 6):
                seasonal = 1.10  # Peak Odisha summer cooling demand
            elif m_date.month in (11, 12, 1):
                seasonal = 0.88
            m_peak = round(min(138.0, max(20.0, peak_loading * seasonal * rng.uniform(0.86, 1.03))), 1)
            m_avg = round(m_peak * rng.uniform(0.60, 0.78), 1)
            m_temp = (
                round(min(112.0, max(38.0, (temperature_c - 4) + (seasonal - 1) * 45 + rng.uniform(-3, 4))), 1)
                if temp_stored is not None
                else None
            )
            db.add(
                LoadingRecord(
                    transformer_pk=tfr.id,
                    record_date=m_date,
                    month_label=_month_label(m_date),
                    peak_loading_pct=m_peak,
                    avg_loading_pct=m_avg,
                    temperature_c=m_temp,
                    is_synthetic=True,
                )
            )

        # Breakdown records
        for _ in range(breakdowns):
            days_ago = rng.randint(5, 360)
            b_date = today - timedelta(days=days_ago)
            fault = rng.choice(FAULT_TYPES)
            sev = "Critical" if risk_category == "High" and rng.random() < 0.4 else ("High" if rng.random() < 0.45 else "Medium")
            db.add(
                BreakdownRecord(
                    transformer_pk=tfr.id,
                    breakdown_date=b_date,
                    fault_type=fault,
                    severity=sev,
                    downtime_hours=round(rng.uniform(1.5, 18.0), 1),
                    cause_notes=f"[DEMO] {fault} observed during synthetic outage event.",
                    is_synthetic=True,
                )
            )

        # Initial simulated prediction record
        priority = (
            "Immediate (Within 48h)"
            if risk_category == "High"
            else ("Priority (Within 2 Weeks)" if risk_category == "Medium" else "Routine Cycle")
        )
        action = (
            "Immediate field inspection recommended: verify load distribution, oil dielectric strength, and bushing integrity."
            if risk_category == "High"
            else (
                "Schedule preventive maintenance and review historical fault logs before next peak-load period."
                if risk_category == "Medium"
                else "Continue regular periodic monitoring."
            )
        )
        db.add(
            Prediction(
                transformer_pk=tfr.id,
                model_name="Heuristic Demo Baseline (Not ML-Trained)",
                model_source="SIMULATED_DEMO",
                is_simulated=True,
                failure_probability=None,  # Honest: never call heuristic score a probability!
                risk_score=score,
                risk_category=risk_category,
                inspection_priority=priority,
                recommended_action=action,
                contributing_factors_json=json.dumps(factors),
                predicted_at=datetime.utcnow() - timedelta(hours=rng.randint(1, 36)),
            )
        )

        # Generate initial alerts for high-risk / overloaded / overdue transformers
        if risk_category == "High":
            alert_cat = "High Failure Risk"
            alert_sev = "Critical" if score >= 82 else "High"
            alert_status = rng.choices(["New", "Acknowledged", "Resolved"], weights=[0.6, 0.25, 0.15])[0]
            gen_dt = datetime.utcnow() - timedelta(hours=rng.randint(2, 160))
            db.add(
                Alert(
                    alert_code=f"ALT-{alert_seq:04d}",
                    transformer_pk=tfr.id,
                    category=alert_cat,
                    severity=alert_sev,
                    description=(
                        f"[DEMO] Simulated risk score reached {score:.1f}/100 "
                        f"(peak loading {peak_loading:.1f}%, {breakdowns} breakdowns)."
                    ),
                    recommended_action="Dispatch field team for thermal scan, oil test, and load check.",
                    source="RULE_BASED_DEMO",
                    status=alert_status,
                    generated_at=gen_dt,
                    acknowledged_at=gen_dt + timedelta(hours=2) if alert_status in ("Acknowledged", "Resolved") else None,
                    acknowledged_by="Arjun Mohanty" if alert_status in ("Acknowledged", "Resolved") else None,
                    resolved_at=gen_dt + timedelta(hours=18) if alert_status == "Resolved" else None,
                    resolved_by="Arjun Mohanty" if alert_status == "Resolved" else None,
                    is_synthetic=True,
                )
            )
            alert_seq += 1

        if peak_loading >= 102.0 and rng.random() < 0.7:
            db.add(
                Alert(
                    alert_code=f"ALT-{alert_seq:04d}",
                    transformer_pk=tfr.id,
                    category="Transformer Overloading",
                    severity="High" if peak_loading >= 110 else "Medium",
                    description=f"[DEMO] Peak loading recorded at {peak_loading:.1f}% of {capacity} kVA rating.",
                    recommended_action="Check feeder load balance and consider temporary load shifting.",
                    source="RULE_BASED_DEMO",
                    status=rng.choices(["New", "Acknowledged"], weights=[0.7, 0.3])[0],
                    generated_at=datetime.utcnow() - timedelta(hours=rng.randint(4, 96)),
                    is_synthetic=True,
                )
            )
            alert_seq += 1

        if temp_stored is not None and temp_stored >= 90.0 and rng.random() < 0.65:
            db.add(
                Alert(
                    alert_code=f"ALT-{alert_seq:04d}",
                    transformer_pk=tfr.id,
                    category="Abnormal Temperature",
                    severity="High",
                    description=f"[DEMO] Top-oil temperature reached {temp_stored:.1f} °C (threshold: 85 °C).",
                    recommended_action="Inspect cooling fins, oil level, and ambient ventilation.",
                    source="RULE_BASED_DEMO",
                    status="New",
                    generated_at=datetime.utcnow() - timedelta(hours=rng.randint(1, 72)),
                    is_synthetic=True,
                )
            )
            alert_seq += 1

        if breakdowns >= 4 and rng.random() < 0.55:
            db.add(
                Alert(
                    alert_code=f"ALT-{alert_seq:04d}",
                    transformer_pk=tfr.id,
                    category="Repeated Breakdown",
                    severity="High",
                    description=f"[DEMO] {breakdowns} historical breakdown events recorded in log.",
                    recommended_action="Review root-cause fault records and evaluate refurbishment/replacement.",
                    source="RULE_BASED_DEMO",
                    status=rng.choices(["New", "Acknowledged"], weights=[0.65, 0.35])[0],
                    generated_at=datetime.utcnow() - timedelta(hours=rng.randint(12, 240)),
                    is_synthetic=True,
                )
            )
            alert_seq += 1

        # Seed maintenance records for a realistic subset (~72 tasks)
        if idx <= 72 or (risk_category == "High" and rng.random() < 0.55):
            tech = tech_map.get(district) or rng.choice(all_techs)
            m_status = rng.choices(
                ["Scheduled", "In Progress", "Completed", "Delayed"],
                weights=[0.35, 0.15, 0.36, 0.14],
            )[0]
            if m_status == "Completed":
                sched = today - timedelta(days=rng.randint(5, 85))
                comp = sched + timedelta(days=rng.randint(0, 3))
                res_note = "[DEMO] Oil BDV tested OK; bushings cleaned; connectors tightened."
            elif m_status == "Delayed":
                sched = today - timedelta(days=rng.randint(3, 25))
                comp = None
                res_note = None
            elif m_status == "In Progress":
                sched = today - timedelta(days=rng.randint(0, 2))
                comp = None
                res_note = None
            else:
                sched = today + timedelta(days=rng.randint(1, 35))
                comp = None
                res_note = None

            m_priority = "Critical" if score >= 82 else ("High" if risk_category == "High" else ("Medium" if risk_category == "Medium" else "Low"))
            db.add(
                MaintenanceRecord(
                    maintenance_code=f"MNT-{maint_seq:04d}",
                    transformer_pk=tfr.id,
                    technician_id=tech.id,
                    maintenance_type="Preventive" if risk_category != "High" or rng.random() < 0.65 else "Inspection",
                    description=f"[DEMO] {m_priority}-priority thermal inspection, oil sampling & load verification for {tfr_id}.",
                    priority=m_priority,
                    scheduled_date=sched,
                    completed_date=comp,
                    status=m_status,
                    inspection_results=res_note,
                    notes="[DEMO] Auto-seeded demonstration maintenance schedule.",
                    is_synthetic=True,
                )
            )
            maint_seq += 1

        summary["transformers_created"] += 1

    # Assign initial ranking positions
    preds = db.query(Prediction).order_by(Prediction.risk_score.desc()).all()
    for rank, pred in enumerate(preds, start=1):
        pred.rank_position = rank

    db.commit()
    logger.info("Seeded TransformerGuard AI database: %s", summary)
    return summary
