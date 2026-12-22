"""Comprehensive automated QA suite for TransformerGuard AI."""
from __future__ import annotations

import io
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from unittest.mock import MagicMock, patch

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="tg_pytest_"))
_TEST_DB = _TMP_ROOT / "test_transformerguard.db"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB.as_posix()}"
os.environ["MANIFEST_URL"] = ""

import config  # noqa: E402
config.get_settings.cache_clear()

import database  # noqa: E402
import dataset_loader  # noqa: E402
import main  # noqa: E402
import model_training  # noqa: E402
import prediction  # noqa: E402
from dataset_loader import RemoteDatasetError, RemoteDatasetManager, inspect_dataframe  # noqa: E402


@pytest.fixture(scope="module")
def client():
    tmp_uploads = _TMP_ROOT / "uploads"
    tmp_models = _TMP_ROOT / "models"
    tmp_uploads.mkdir(parents=True, exist_ok=True)
    tmp_models.mkdir(parents=True, exist_ok=True)

    orig_uploads = main.UPLOADS_DIR
    orig_model_file = model_training.LATEST_MODEL_FILE
    orig_meta_file = model_training.LATEST_META_FILE

    main.UPLOADS_DIR = tmp_uploads
    model_training.LATEST_MODEL_FILE = tmp_models / "latest_model.joblib"
    model_training.LATEST_META_FILE = tmp_models / "latest_model_meta.json"
    dataset_loader.dataset_manager._files = None
    dataset_loader.dataset_manager._cache.clear()
    dataset_loader.dataset_manager._last_error = None
    dataset_loader.dataset_manager._last_status = "Not Connected"

    with TestClient(main.app) as c:
        yield c

    main.UPLOADS_DIR = orig_uploads
    model_training.LATEST_MODEL_FILE = orig_model_file
    model_training.LATEST_META_FILE = orig_meta_file
    try:
        database.engine.dispose()
    except Exception:
        pass
    shutil.rmtree(_TMP_ROOT, ignore_errors=True)


@pytest.fixture(scope="module")
def auth_headers(client):
    resp = client.post(
        "/api/auth/login",
        json={"email": "engineer@nexora.odisha.gov.in", "password": "Nexora@2027"},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health_and_unauthenticated_guard(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["remote_dataset_configured"] is False

    for path in (
        "/api/dashboard/summary",
        "/api/dashboard/charts",
        "/api/transformers",
        "/api/alerts",
        "/api/maintenance",
        "/api/dataset/status",
        "/api/model/status",
        "/api/reports/summary",
    ):
        assert client.get(path).status_code == 401, f"{path} should require auth"


def test_login_me_invalid_and_logout_revocation(client):
    bad = client.post(
        "/api/auth/login",
        json={"email": "engineer@nexora.odisha.gov.in", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    good = client.post(
        "/api/auth/login",
        json={"email": "admin@transformerguard.ai", "password": "Admin@2027"},
    )
    assert good.status_code == 200
    tok = good.json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}

    me = client.get("/api/auth/me", headers=hdr)
    assert me.status_code == 200
    assert me.json()["email"] == "admin@transformerguard.ai"

    out = client.post("/api/auth/logout", headers=hdr)
    assert out.status_code == 200

    # Revoked token must now be rejected!
    revoked = client.get("/api/auth/me", headers=hdr)
    assert revoked.status_code == 401


def test_registration_profile_change_password_and_smtp_reset(client):
    # 1. Weak password rejected
    weak = client.post(
        "/api/auth/register",
        json={
            "full_name": "Test Engineer",
            "email": "new.engineer@odisha.gov.in",
            "password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak.status_code == 422 or weak.status_code == 400

    # 2. Valid registration
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Subhashis Panda",
            "email": "subhashis@odisha.gov.in",
            "department": "Grid Analytics",
            "password": "GridUser@2027",
            "confirm_password": "GridUser@2027",
        },
    )
    assert reg.status_code == 201, reg.text
    assert reg.json()["email"] == "subhashis@odisha.gov.in"
    assert "created_at" in reg.json()

    # 3. Duplicate registration rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Subhashis Panda",
            "email": "subhashis@odisha.gov.in",
            "password": "GridUser@2027",
            "confirm_password": "GridUser@2027",
        },
    )
    assert dup.status_code == 409

    # 4. Login with newly registered account + remember_me cookie
    login_resp = client.post(
        "/api/auth/login",
        json={
            "email": "subhashis@odisha.gov.in",
            "password": "GridUser@2027",
            "remember_me": True,
        },
    )
    assert login_resp.status_code == 200, login_resp.text
    tok = login_resp.json()["access_token"]
    hdr = {"Authorization": f"Bearer {tok}"}
    assert "tg_session" in login_resp.cookies

    # 5. Update profile & change password
    prof = client.put(
        "/api/auth/profile",
        json={
            "full_name": "Subhashis Panda (Lead)",
            "department": "Asset Health",
            "role": "Senior Engineer",
        },
        headers=hdr,
    )
    assert prof.status_code == 200
    assert prof.json()["full_name"] == "Subhashis Panda (Lead)"

    chg = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "GridUser@2027",
            "new_password": "NewGridPass@2027",
            "confirm_password": "NewGridPass@2027",
        },
        headers=hdr,
    )
    assert chg.status_code == 200

    # 6. Forgot password without SMTP must honestly report 503 unavailable
    unconf = client.post(
        "/api/auth/forgot-password",
        json={"email": "subhashis@odisha.gov.in"},
    )
    assert unconf.status_code == 503
    assert "smtp" in unconf.json()["detail"].lower()

    # 7. Forgot password + Reset password with mocked SMTP server
    sent_links: list[str] = []

    def fake_send(_to: str, _name: str, link: str) -> None:
        sent_links.append(link)

    with patch.dict(
        os.environ,
        {"SMTP_HOST": "smtp.example.org", "SMTP_FROM_EMAIL": "noreply@transformerguard.ai"},
    ), patch("main.send_password_reset_email", side_effect=fake_send):
        fp = client.post(
            "/api/auth/forgot-password",
            json={"email": "subhashis@odisha.gov.in"},
        )
        assert fp.status_code == 200
        assert len(sent_links) == 1

    reset_token = sent_links[0].split("token=")[1]
    rp = client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "ResetGrid@2027",
            "confirm_password": "ResetGrid@2027",
        },
    )
    assert rp.status_code == 200

    # Reusing reset token must fail!
    rp_reuse = client.post(
        "/api/auth/reset-password",
        json={
            "token": reset_token,
            "new_password": "AnotherPass@2027",
            "confirm_password": "AnotherPass@2027",
        },
    )
    assert rp_reuse.status_code == 400

    # Login with reset password succeeds
    relogin = client.post(
        "/api/auth/login",
        json={"email": "subhashis@odisha.gov.in", "password": "ResetGrid@2027"},
    )
    assert relogin.status_code == 200


def test_dashboard_summary_and_charts_demo_mode(client, auth_headers):
    s = client.get("/api/dashboard/summary", headers=auth_headers)
    assert s.status_code == 200
    data = s.json()
    assert data["kpis"]["total_transformers"] == 329
    assert (
        data["kpis"]["high_risk_transformers"]
        + data["kpis"]["medium_risk_transformers"]
        + data["kpis"]["low_risk_transformers"]
        == 329
    )
    assert data["data_notice"]["contains_synthetic"] is True
    assert data["model_summary"]["trained"] is False  # Clean demo mode before training

    charts = client.get("/api/dashboard/charts", headers=auth_headers)
    assert charts.status_code == 200
    cd = charts.json()
    assert len(cd["risk_distribution"]) == 3
    assert len(cd["district_risk"]) >= 10
    assert len(cd["high_risk_ranking"]) == 10
    assert len(cd["loading_trend"]) >= 10
    assert len(cd["maintenance_status"]) == 4


def test_transformer_crud_and_dynamic_dashboard_kpis(client, auth_headers):
    before = client.get("/api/dashboard/summary", headers=auth_headers).json()["kpis"]["total_transformers"]
    assert before == 329

    new_tfr = {
        "transformer_id": "TFR-999",
        "district": "Khordha",
        "location": "=HYPERLINK(\"http://evil\") Test Zone",
        "zone_type": "Urban",
        "feeder_code": "KHO-TEST-01",
        "capacity_kva": 250,
        "install_year": 2019,
        "peak_loading_pct": 116.5,
        "avg_loading_pct": 85.2,
        "temperature_c": 94.4,
        "historical_breakdown_count": 5,
        "preventive_maintenance_count": 0,
        "corrective_maintenance_count": 3,
    }
    created = client.post("/api/transformers", json=new_tfr, headers=auth_headers)
    assert created.status_code == 201, created.text
    assert created.json()["transformer_id"] == "TFR-999"
    assert created.json()["risk_category"] == "High"

    # Dashboard KPI MUST dynamically update to 330!
    after_create = client.get("/api/dashboard/summary", headers=auth_headers).json()["kpis"]["total_transformers"]
    assert after_create == 330

    # Duplicate ID rejected with 409
    dup = client.post("/api/transformers", json=new_tfr, headers=auth_headers)
    assert dup.status_code == 409

    # CSV export must neutralize spreadsheet formula injection!
    csv_text = client.get("/api/reports/export?format=csv", headers=auth_headers).text
    assert "'=HYPERLINK" in csv_text

    # Update lowers peak load & breakdowns -> heuristic score must recalculate dynamically
    updated = client.put(
        "/api/transformers/TFR-999",
        json={"peak_loading_pct": 48.0, "historical_breakdown_count": 0, "corrective_maintenance_count": 0},
        headers=auth_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["risk_score"] < created.json()["risk_score"]

    # Detail lookup
    detail = client.get("/api/transformers/TFR-999", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["transformer"]["district"] == "Khordha"

    # Delete brings total back to 329
    deleted = client.delete("/api/transformers/TFR-999", headers=auth_headers)
    assert deleted.status_code == 200
    after_del = client.get("/api/dashboard/summary", headers=auth_headers).json()["kpis"]["total_transformers"]
    assert after_del == 329
    assert client.get("/api/transformers/TFR-999", headers=auth_headers).status_code == 404


def test_remote_dataset_unconfigured_honest_message(client, auth_headers):
    r = client.post("/api/dataset/connect", json={"refresh": False}, headers=auth_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["configured"] is False
    assert body["connected"] is False
    assert "MANIFEST_URL" in body["message"]


def test_remote_dataset_error_status_persists():
    mgr = RemoteDatasetManager()
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"wrong_key": []}
    with patch.object(mgr, "_get_manifest_url", return_value="https://example.invalid/manifest.json"), \
         patch("dataset_loader.requests.get", return_value=mock_resp):
        with pytest.raises(RemoteDatasetError, match="Invalid manifest schema"):
            mgr.connect(refresh=True)
        st = mgr.get_status()
        assert st["status"] == "Invalid Manifest"
        assert "Invalid manifest schema" in st["message"]


def test_live_manifest_parquet_end_to_end_via_api(client, auth_headers):
    """Spins up a real local HTTP manifest + multi-file Parquet server and drives the full API flow."""
    tmp_srv = _TMP_ROOT / "remote_mock"
    (tmp_srv / "train").mkdir(parents=True)
    (tmp_srv / "test").mkdir(parents=True)

    # 120 rows spanning Jan–May 2026 so April–May 2026 time-aware split fires!
    months = ["2026-01-15", "2026-02-15", "2026-03-15", "2026-04-15", "2026-05-15"]
    rows = []
    for i in range(120):
        dt = months[i % len(months)]
        load = 55.0 + (i % 70)
        bdowns = i % 6
        failed = 1 if (load > 95 or bdowns >= 4) else 0
        rows.append(
            {
                "transformer_id": f"RMT-{i:03d}",
                "record_date": dt,
                "district": "Khordha" if i % 2 == 0 else "Puri",
                "peak_loading_pct": load,
                "historical_breakdown_count": bdowns,
                "failed": failed,
            }
        )
    train_tbl = pa.Table.from_pylist(rows)
    pq.write_table(train_tbl.slice(0, 60), tmp_srv / "train" / "part-0.parquet")
    pq.write_table(train_tbl.slice(60, 60), tmp_srv / "train" / "part-1.parquet")
    pq.write_table(train_tbl.slice(90, 30), tmp_srv / "test" / "part-0.parquet")

    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()

    manifest = {
        "files": [
            {"path": "/train/part-0.parquet", "url": f"http://127.0.0.1:{port}/train/part-0.parquet"},
            {"path": "/train/part-1.parquet", "url": f"http://127.0.0.1:{port}/train/part-1.parquet"},
            {"path": "/test/part-0.parquet", "url": f"http://127.0.0.1:{port}/test/part-0.parquet"},
        ]
    }
    (tmp_srv / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    class QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(tmp_srv), **kwargs)
        def log_message(self, _fmt, *_args):
            pass

    server = HTTPServer(("127.0.0.1", port), QuietHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        with patch.object(dataset_loader.dataset_manager, "_get_manifest_url", return_value=f"http://127.0.0.1:{port}/manifest.json"):
            # Connect
            c_resp = client.post("/api/dataset/connect", json={"refresh": True}, headers=auth_headers)
            assert c_resp.status_code == 200, c_resp.text
            assert c_resp.json()["connected"] is True
            assert c_resp.json()["partitions"]["/train/"]["file_count"] == 2
            assert c_resp.json()["partitions"]["/test/"]["file_count"] == 1

            # Selective column load on /train/
            sel_df = dataset_loader.read("/train/", columns=["transformer_id", "peak_loading_pct"])
            assert sel_df.shape == (120, 2)

            # Empty partition raises ValueError
            with pytest.raises(ValueError, match="No Parquet files found"):
                dataset_loader.read("/empty/")

            # Full load via REST API
            tr = client.post("/api/dataset/load/train", json={"refresh": True}, headers=auth_headers)
            assert tr.status_code == 200, tr.text
            assert tr.json()["summary"]["row_count"] == 120

            te = client.post("/api/dataset/load/test", json={"refresh": True}, headers=auth_headers)
            assert te.status_code == 200, te.text
            assert te.json()["summary"]["row_count"] == 30

            # Schema, statistics, preview with search
            sch = client.get("/api/dataset/schema?partition=/train/", headers=auth_headers)
            assert sch.status_code == 200
            assert any(t["column"] == "failed" for t in sch.json()["schema_analysis"]["candidate_targets"])

            pv = client.get("/api/dataset/preview?partition=/train/&limit=20&search=Puri", headers=auth_headers)
            assert pv.status_code == 200
            assert pv.json()["returned_rows"] > 0
            assert all(r["district"] == "Puri" for r in pv.json()["rows"])

            # Train real model on remote Parquet /train/ partition -> April-May 2026 split!
            mt = client.post(
                "/api/model/train",
                json={"source": "remote", "algorithm": "RandomForest"},
                headers=auth_headers,
            )
            assert mt.status_code == 200, mt.text
            ev = mt.json()["evaluation"]
            assert ev["is_simulated"] is False
            assert ev["model_source"] == "REAL_DATASET_MODEL"
            assert "April–May 2026" in ev["split_strategy"]
    finally:
        server.shutdown()
        dataset_loader.dataset_manager._files = None
        dataset_loader.dataset_manager._cache.clear()
        dataset_loader.dataset_manager._last_status = "Not Connected"


def test_ml_train_predict_and_explain_synthetic_demo(client, auth_headers):
    train_resp = client.post(
        "/api/model/train",
        json={"source": "synthetic_demo", "algorithm": "RandomForest"},
        headers=auth_headers,
    )
    assert train_resp.status_code == 200, train_resp.text
    ev = train_resp.json()["evaluation"]
    assert ev["is_simulated"] is True
    assert ev["model_source"] == "SYNTHETIC_DEMO_MODEL"
    assert ev["dataset_size"] > 100
    assert "April–May 2026" in ev["split_strategy"]
    assert ev["precision"] is not None

    # Gradient Boosting comparison train
    gb_resp = client.post(
        "/api/model/train",
        json={"source": "synthetic_demo", "algorithm": "GradientBoosting"},
        headers=auth_headers,
    )
    assert gb_resp.status_code == 200, gb_resp.text

    # Re-train RF as active and predict across all 329 transformers
    client.post("/api/model/train", json={"source": "synthetic_demo", "algorithm": "RandomForest"}, headers=auth_headers)
    pred_resp = client.post("/api/model/predict", json={"refresh_alerts": True}, headers=auth_headers)
    assert pred_resp.status_code == 200, pred_resp.text
    pd_data = pred_resp.json()
    assert pd_data["predicted_count"] == 329
    assert pd_data["is_simulated"] is True

    rankings = client.get("/api/model/rankings?limit=5", headers=auth_headers)
    assert rankings.status_code == 200
    top = rankings.json()["rankings"][0]
    assert top["failure_probability"] is not None
    assert len(top["contributing_factors"]) > 0

    metrics = client.get("/api/model/metrics", headers=auth_headers)
    assert metrics.status_code == 200
    assert metrics.json()["has_trained_model"] is True
    assert len(metrics.json()["history"]) >= 2


def test_csv_upload_missing_and_valid_target(client, auth_headers):
    # 1. Missing target rejected honestly
    csv_no_target = "unit,load_kw,voltage\nA,45.2,415\nB,52.1,412\n"
    up_bad = client.post(
        "/api/dataset/upload",
        files={"file": ("no_target.csv", csv_no_target.encode("utf-8"), "text/csv")},
        headers=auth_headers,
    )
    assert up_bad.status_code == 201
    fail_train = client.post(
        "/api/model/train",
        json={"source": "uploaded", "dataset_id": up_bad.json()["id"], "algorithm": "RandomForest"},
        headers=auth_headers,
    )
    assert fail_train.status_code == 400
    assert "target" in fail_train.json()["detail"].lower()

    # 2. Valid binary target CSV succeeds
    lines = ["asset_id,peak_load,temp_c,breakdowns,failed"]
    for i in range(80):
        load = 50 + (i % 65)
        temp = 58 + (i % 45)
        bd = i % 5
        f = 1 if (load > 92 or bd >= 3) else 0
        lines.append(f"A-{i},{load},{temp},{bd},{f}")
    up_good = client.post(
        "/api/dataset/upload",
        files={"file": ("valid_train.csv", "\n".join(lines).encode("utf-8"), "text/csv")},
        headers=auth_headers,
    )
    assert up_good.status_code == 201
    ok_train = client.post(
        "/api/model/train",
        json={"source": "uploaded", "dataset_id": up_good.json()["id"], "algorithm": "RandomForest"},
        headers=auth_headers,
    )
    assert ok_train.status_code == 200, ok_train.text
    assert ok_train.json()["evaluation"]["is_simulated"] is False


def test_alert_maintenance_and_reports_workflows(client, auth_headers):
    gen = client.post("/api/alerts/generate", headers=auth_headers)
    assert gen.status_code == 200

    alerts = client.get("/api/alerts", headers=auth_headers)
    assert alerts.status_code == 200
    items = alerts.json()["items"]
    assert len(items) > 0
    first_id = items[0]["id"]

    ack = client.put(f"/api/alerts/{first_id}/acknowledge", headers=auth_headers)
    assert ack.status_code == 200
    assert ack.json()["status"] == "Acknowledged"

    res = client.put(f"/api/alerts/{first_id}/resolve", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["status"] == "Resolved"

    techs = client.get("/api/technicians", headers=auth_headers).json()
    assert len(techs) > 0
    m_create = client.post(
        "/api/maintenance",
        json={
            "transformer_id": "TFR-001",
            "technician_id": techs[0]["id"],
            "maintenance_type": "Preventive",
            "description": "Thermal camera inspection and oil BDV check.",
            "priority": "High",
            "scheduled_date": "2026-12-28",
        },
        headers=auth_headers,
    )
    assert m_create.status_code == 201, m_create.text
    m_id = m_create.json()["id"]

    m_resched = client.put(
        f"/api/maintenance/{m_id}",
        json={"scheduled_date": "2026-12-30", "status": "In Progress"},
        headers=auth_headers,
    )
    assert m_resched.status_code == 200
    assert m_resched.json()["scheduled_date"] == "2026-12-30"

    m_done = client.put(
        f"/api/maintenance/{m_id}",
        json={"status": "Completed", "inspection_results": "BDV 48 kV, OK"},
        headers=auth_headers,
    )
    assert m_done.status_code == 200
    assert m_done.json()["status"] == "Completed"

    cal = client.get("/api/maintenance/calendar", headers=auth_headers)
    assert cal.status_code == 200
    assert len(cal.json()["events"]) > 0

    s = client.get("/api/reports/summary?district=Khordha", headers=auth_headers)
    assert s.status_code == 200
    assert s.json()["summary"]["total_transformers"] > 0

    pdf_resp = client.get("/api/reports/export?format=pdf&district=Khordha", headers=auth_headers)
    assert pdf_resp.status_code == 200
    assert "application/pdf" in pdf_resp.headers["content-type"]
    assert pdf_resp.content.startswith(b"%PDF")
