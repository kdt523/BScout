"""
B Scout — Report API Schemas (Pydantic v2)
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ReportResponse(BaseModel):
    session_id: str
    business_type: str
    city: str
    opportunity_score: float | None = None
    recommended_zone: str | None = None
    pdf_url: str | None = None
    zones: list[dict[str, Any]] = []
    plan_details: dict[str, Any] = {}
    seasonal_forecast: dict[str, Any] = {}
    land_research: list[dict[str, Any]] = []
    demographics: dict[str, Any] = {}
    anchor_research: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    market_profile: dict[str, Any] = {}
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ReportListItem(BaseModel):
    session_id: str
    business_type: str
    city: str
    opportunity_score: float | None = None
    recommended_zone: str | None = None
    pdf_url: str | None = None
    created_at: str
