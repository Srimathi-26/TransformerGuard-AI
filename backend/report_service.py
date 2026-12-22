"""CSV & PDF report export utilities with CSV formula-injection protection."""
from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import DEMO_DATA_DISCLAIMER


def sanitize_csv_cell(value: Any) -> Any:
    """Neutralize spreadsheet formula injection (=, +, -, @ prefix)."""
    if isinstance(value, str) and value and value[0] in ("=", "+", "-", "@", "\t", "\r"):
        return f"'{value}"
    return value


def build_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([sanitize_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_csv_cell(v) for v in row])
    return buf.getvalue().encode("utf-8-sig")


def build_pdf_report(
    summary: dict[str, Any],
    high_risk_rows: list[dict[str, Any]],
    district_filter: str | None = None,
    risk_filter: str | None = None,
) -> bytes:
    """Generate a clean executive PDF report using ReportLab."""
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=landscape(A4),
        rightMargin=0.5 * inch,
        leftMargin=0.5 * inch,
        topMargin=0.5 * inch,
        bottomMargin=0.5 * inch,
        title="TransformerGuard AI Report",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TGTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#101B33"),
        spaceAfter=4,
    )
    subtitle_style = ParagraphStyle(
        "TGSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    warn_style = ParagraphStyle(
        "TGWarn",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#334155"),
        backColor=colors.HexColor("#F1F5F9"),
        borderPadding=6,
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "TGSec",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#101B33"),
        spaceBefore=10,
        spaceAfter=6,
    )

    story = [
        Paragraph("TransformerGuard AI — Predictive Maintenance Report", title_style),
        Paragraph(
            f"Team NEXORA | Odisha Energy Innovation Hackathon 2027 | Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} | "
            f"District Filter: {district_filter or 'All'} | Risk Filter: {risk_filter or 'All'}",
            subtitle_style,
        ),
    ]

    if summary.get("contains_synthetic"):
        story.append(Paragraph(f"NOTICE: {DEMO_DATA_DISCLAIMER}", warn_style))

    # KPI Summary Table
    story.append(Paragraph("Fleet Health Summary", section_style))
    kpi_data = [
        [
            "Total Transformers",
            "High Risk (70–100)",
            "Medium Risk (40–69)",
            "Low Risk (0–39)",
            "Active Alerts",
            "Scheduled Maintenance",
            "Avg Risk Score",
        ],
        [
            str(summary.get("total_transformers", 0)),
            str(summary.get("high_risk", 0)),
            str(summary.get("medium_risk", 0)),
            str(summary.get("low_risk", 0)),
            str(summary.get("active_alerts", 0)),
            str(summary.get("scheduled_maintenance", 0)),
            f"{summary.get('avg_risk_score', 0):.1f}",
        ],
    ]
    kpi_table = Table(kpi_data, colWidths=[1.35 * inch] * 7)
    kpi_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101B33")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#F8FAFC")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(kpi_table)
    story.append(Spacer(1, 12))

    # Priority Watchlist Table
    story.append(Paragraph("Priority Transformer Watchlist (Top 25 by Risk Score)", section_style))
    table_rows = [
        [
            "Transformer ID",
            "District",
            "Location",
            "kVA",
            "Peak Load %",
            "Temp °C",
            "Breakdowns",
            "Risk Score",
            "Category",
            "Source",
        ]
    ]
    for r in high_risk_rows[:25]:
        table_rows.append(
            [
                r["transformer_id"],
                r["district"],
                r["location"][:28],
                f"{r['capacity_kva']:.0f}",
                f"{r['peak_loading_pct']:.1f}%",
                f"{r['temperature_c']:.1f}" if r["temperature_c"] is not None else "N/A",
                str(r["historical_breakdown_count"]),
                f"{r['risk_score']:.1f}",
                r["risk_category"],
                "DEMO" if r["is_synthetic"] else r["score_source"][:12],
            ]
        )

    col_widths = [
        0.95 * inch,
        0.9 * inch,
        1.85 * inch,
        0.55 * inch,
        0.8 * inch,
        0.65 * inch,
        0.75 * inch,
        0.75 * inch,
        0.75 * inch,
        0.75 * inch,
    ]
    data_table = Table(table_rows, colWidths=col_widths, repeatRows=1)
    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2563EB")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 7.8),
        ("ALIGN", (3, 0), (-1, -1), "CENTER"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for i, r in enumerate(high_risk_rows[:25], start=1):
        if r["risk_category"] == "High":
            style_cmds.append(("TEXTCOLOR", (8, i), (8, i), colors.HexColor("#DC2626")))
        elif r["risk_category"] == "Medium":
            style_cmds.append(("TEXTCOLOR", (8, i), (8, i), colors.HexColor("#7C3AED")))
        else:
            style_cmds.append(("TEXTCOLOR", (8, i), (8, i), colors.HexColor("#16A34A")))

    data_table.setStyle(TableStyle(style_cmds))
    story.append(data_table)

    doc.build(story)
    return buf.getvalue()
