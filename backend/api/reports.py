"""
B Scout — Reports Router
"""
from __future__ import annotations

import json
import os
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from config import settings
from core.logging import get_logger

router = APIRouter(prefix="/api/reports", tags=["reports"])
logger = get_logger("api.reports")


@router.get("")
async def list_reports():
    """List all generated reports by scanning metadata JSON files."""
    reports = []
    try:
        reports_dir = settings.REPORTS_DIR
        if not os.path.exists(reports_dir):
            return {"reports": []}

        for filename in os.listdir(reports_dir):
            if not filename.endswith("_metadata.json"):
                continue
            try:
                with open(os.path.join(reports_dir, filename)) as f:
                    meta = json.load(f)
                reports.append(meta)
            except Exception:
                pass

        reports.sort(key=lambda r: r.get("created_at", ""), reverse=True)
    except Exception as exc:
        logger.error("list_reports_failed", error=str(exc)[:100])

    return {"reports": reports}


@router.get("/{session_id}")
async def get_report(session_id: str):
    """Return report data from PostgreSQL."""
    try:
        import uuid as _uuid
        from database import AsyncSessionLocal
        from models.report import ReportModel
        from models.session import SessionModel
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ReportModel).where(ReportModel.session_id == _uuid.UUID(session_id))
            )
            report = result.scalar_one_or_none()

            if not report:
                return JSONResponse(status_code=404, content={"detail": "Report not found"})

            session_result = await db.execute(
                select(SessionModel).where(SessionModel.id == _uuid.UUID(session_id))
            )
            session = session_result.scalar_one_or_none()

        pdf_url = None
        if report.pdf_path and os.path.exists(report.pdf_path):
            pdf_url = f"/static/reports/{session_id}_business_plan.pdf"

        return {
            "session_id": session_id,
            "business_type": session.business_type if session else "",
            "city": session.city if session else "",
            "opportunity_score": float(report.opportunity_score) if report.opportunity_score else None,
            "recommended_zone": report.recommended_zone,
            "pdf_url": pdf_url,
            "zones": report.zones or [],
            "plan_details": report.plan_details or {},
            "seasonal_forecast": report.seasonal_forecast or {},
            "land_research": report.land_research or [],
            "demographics": report.demographics or {},
            "anchor_research": report.anchor_research or [],
            "events": report.events or [],
            "market_profile": session.market_profile or {} if session else {},
            "created_at": report.created_at.isoformat() if report.created_at else None,
            "updated_at": report.updated_at.isoformat() if report.updated_at else None,
        }
    except Exception as exc:
        logger.error("get_report_failed", session_id=session_id, error=str(exc)[:200])
        return JSONResponse(status_code=500, content={"detail": "Internal server error"})
