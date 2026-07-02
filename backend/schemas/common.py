"""
B Scout — Common Shared Schemas (Pydantic v2)
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------
class LLMDiagnostics(BaseModel):
    provider: str
    model_name: str
    model_code: str
    latency_sec: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    status: str = "ok"
    framework: str = "native"  # "LangChain" for Competitor Analyst


class LLMResult(BaseModel):
    text: str
    diagnostics: LLMDiagnostics


# ---------------------------------------------------------------------------
# Search
# ---------------------------------------------------------------------------
class SearchResult(BaseModel):
    title: str = ""
    snippet: str = ""
    url: str = ""
    search_query: str = ""
    source: Literal["brightdata", "duckduckgo_direct", "none"] = "none"


# ---------------------------------------------------------------------------
# Market Profile
# ---------------------------------------------------------------------------
class MarketProfileSchema(BaseModel):
    input_location: str
    city_label: str
    country_code: str
    country_name: str
    locale_code: str
    language_code: str
    language_name: str
    currency_code: str
    currency_symbol: str
    usd_to_local_rate: float
    lat: float | None = None
    lng: float | None = None
    source: str = "lookup"


# ---------------------------------------------------------------------------
# Zone
# ---------------------------------------------------------------------------
class ZoneSchema(BaseModel):
    id: str = ""
    name: str
    lat: float
    lng: float
    traffic_score: float = 0.0
    saturation_score: float = 0.0
    opportunity_score: float = 0.0
    competitor_count: int = 0
    traffic_source: str = "SERP"
    traffic_confidence: str = "low"
    competitor_source: str = "SERP"
    competitor_confidence: str = "low"
    description: str = ""
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    competitors: list[dict[str, Any]] = Field(default_factory=list)
    rank: int = 0


# ---------------------------------------------------------------------------
# Research Diagnostics
# ---------------------------------------------------------------------------
class ResearchDiagnosticsSchema(BaseModel):
    research_type: str
    provider: str = "serp"
    status: str = "ok"
    evidence_count: int = 0
    latency_ms: int = 0
    raw: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Room Message
# ---------------------------------------------------------------------------
class RoomMessageSchema(BaseModel):
    id: str
    sender: str
    role: Literal["agent", "user", "system"]
    content: str
    timestamp: str
    type: Literal["text", "status", "data", "orchestration", "error"]
    data: dict[str, Any] = Field(default_factory=dict)
