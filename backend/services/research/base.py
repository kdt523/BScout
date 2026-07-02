"""
B Scout — Research Base Types
Shared dataclasses used across all research modules.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


@dataclass
class SearchResult:
    title: str = ""
    snippet: str = ""
    url: str = ""
    search_query: str = ""
    source: Literal["brightdata", "duckduckgo_direct", "none"] = "none"

    def combined_text(self) -> str:
        return f"{self.title} {self.snippet}"


@dataclass
class ResearchDiagnostics:
    research_type: str
    provider: str = "serp"
    status: str = "ok"
    evidence_count: int = 0
    latency_ms: int = 0
    raw: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "research_type": self.research_type,
            "provider": self.provider,
            "status": self.status,
            "evidence_count": self.evidence_count,
            "latency_ms": self.latency_ms,
        }


@dataclass
class Zone:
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
    evidence: list[dict[str, Any]] = field(default_factory=list)
    competitors: list[dict[str, Any]] = field(default_factory=list)
    rank: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "lat": self.lat,
            "lng": self.lng,
            "traffic_score": round(self.traffic_score, 2),
            "saturation_score": round(self.saturation_score, 2),
            "opportunity_score": round(self.opportunity_score, 2),
            "competitor_count": self.competitor_count,
            "traffic_source": self.traffic_source,
            "traffic_confidence": self.traffic_confidence,
            "competitor_source": self.competitor_source,
            "competitor_confidence": self.competitor_confidence,
            "description": self.description,
            "evidence": self.evidence,
            "competitors": self.competitors,
            "rank": self.rank,
        }


@dataclass
class Demographics:
    city: str
    population: int | None = None
    population_confidence: str = "unverified"
    student_population: int | None = None
    evidence_count: int = 0
    evidence: list[dict[str, Any]] = field(default_factory=list)
    raw_candidates: list[float] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "city": self.city,
            "population": self.population,
            "population_confidence": self.population_confidence,
            "student_population": self.student_population,
            "evidence_count": self.evidence_count,
        }


@dataclass
class AnchorCategory:
    name: str
    weight: float
    evidence: list[str] = field(default_factory=list)

    @property
    def score_contribution(self) -> float:
        return min(len(self.evidence), 3) * self.weight


@dataclass
class AnchorResearch:
    zone_name: str
    anchor_score: float = 0.0
    confidence: str = "unverified"
    categories: dict[str, AnchorCategory] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone_name": self.zone_name,
            "anchor_score": round(self.anchor_score, 2),
            "confidence": self.confidence,
            "categories": {
                k: {"evidence": v.evidence, "score": round(v.score_contribution, 2)}
                for k, v in self.categories.items()
            },
        }


@dataclass
class LocalEvent:
    name: str
    period: str | None = None
    impact: str | None = None
    type: str = "Live Event Research"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "period": self.period,
            "impact": self.impact,
            "type": self.type,
        }


@dataclass
class LandResearch:
    zone_name: str
    lat: float
    lng: float
    lot_size_sqm: float = 120.0
    land_price_sqm: float = 0.0
    rent_sqm_month: float = 0.0
    land_purchase_total: float = 0.0
    monthly_rent_total: float = 0.0
    years_to_purchase: float = 0.0
    decision: str = "LEASE FIRST"
    currency_code: str = "USD"
    currency_symbol: str = "$"
    listing_count: int = 0
    parsed_prices: list[float] = field(default_factory=list)
    evidence: list[dict[str, Any]] = field(default_factory=list)
    opportunity_score: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "zone_name": self.zone_name,
            "lat": self.lat,
            "lng": self.lng,
            "lot_size_sqm": self.lot_size_sqm,
            "land_price_sqm": round(self.land_price_sqm, 2),
            "rent_sqm_month": round(self.rent_sqm_month, 2),
            "land_purchase_total": round(self.land_purchase_total, 2),
            "monthly_rent_total": round(self.monthly_rent_total, 2),
            "years_to_purchase": round(self.years_to_purchase, 1),
            "decision": self.decision,
            "currency_code": self.currency_code,
            "currency_symbol": self.currency_symbol,
            "listing_count": self.listing_count,
            "opportunity_score": round(self.opportunity_score, 2),
            "evidence": self.evidence[:3],
        }
