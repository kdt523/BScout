"""
B Scout — Competitor Research
Per-zone competitor analysis, saturation scoring, opportunity scoring.
"""
from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from core.logging import get_logger
from services.research.base import ResearchDiagnostics, Zone

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.competitors")


def _normalize_name(name: str) -> str:
    """Normalize a competitor name for deduplication."""
    return re.sub(r"\W+", "", name).lower()[:30]


async def research_competitors(
    city: str,
    zones: list[Zone],
    business_type: str,
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[list[Zone], ResearchDiagnostics]:
    """
    For each zone, search for competitors and enrich with saturation/opportunity scores.
    Sorts zones by opportunity_score descending.
    """
    t0 = time.perf_counter()
    total_evidence = 0

    for zone in zones:
        query = f"{business_type} competitors near {zone.name} {city}"
        results = await serp_client.search(query, market_profile)

        # Deduplicate by normalized title
        seen: set[str] = set()
        unique_competitors = []
        for r in results:
            key = _normalize_name(r.title)
            if key and key not in seen:
                seen.add(key)
                unique_competitors.append({
                    "name": r.title[:80],
                    "snippet": r.snippet[:200],
                    "url": r.url,
                    "source": r.source,
                })

        count = len(unique_competitors)
        saturation = round(min(9.5, 1.8 + count * 0.65), 2) if count > 0 else 0.0
        opportunity = round((zone.traffic_score * 0.62) + ((10.0 - saturation) * 0.38), 2)
        opportunity = max(0.0, min(10.0, opportunity))

        zone.competitor_count = count
        zone.saturation_score = saturation
        zone.opportunity_score = opportunity
        zone.competitors = unique_competitors[:8]
        zone.competitor_source = "SERP"
        zone.competitor_confidence = "high" if count >= 4 else ("medium" if count >= 2 else "low")
        total_evidence += count

    # Sort by opportunity score descending, assign rank
    zones.sort(key=lambda z: z.opportunity_score, reverse=True)
    for i, z in enumerate(zones):
        z.rank = i + 1

    latency_ms = int((time.perf_counter() - t0) * 1000)
    diagnostics = ResearchDiagnostics(
        research_type="competitor",
        provider="serp",
        status="ok",
        evidence_count=total_evidence,
        latency_ms=latency_ms,
    )

    logger.info("competitor_research_complete", zones=len(zones), total_competitors=total_evidence, ms=latency_ms)
    return zones, diagnostics
