"""
B Scout — Competitor Pydantic model (stored in JSONB, not a DB table).
"""
from __future__ import annotations
from pydantic import BaseModel


class CompetitorData(BaseModel):
    name: str
    zone: str | None = None
    snippet: str | None = None
    url: str | None = None
    source: str = "serp"
