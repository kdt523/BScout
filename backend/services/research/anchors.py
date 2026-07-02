"""
B Scout — Anchor Places Research
Identifies demand anchors (malls, schools, colleges, transit) per zone via parallel SERP.
"""
from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING

from core.logging import get_logger
from services.research.base import AnchorCategory, AnchorResearch, ResearchDiagnostics, Zone

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.anchors")

ANCHOR_CATEGORIES = {
    "malls": ("malls shopping centers near {zone} {city} {country}", 1.5),
    "public_markets": ("public markets grocery near {zone} {city} {country}", 1.2),
    "colleges_universities": ("colleges universities near {zone} {city} {country}", 1.35),
    "schools": ("schools near {zone} {city} {country}", 0.9),
    "transit_hubs": ("train station bus terminal transit near {zone} {city} {country}", 1.1),
}


async def _research_zone_anchors(
    zone: Zone,
    city: str,
    country: str,
    serp_client: "SERPClient",
    market_profile: "MarketProfile",
) -> AnchorResearch:
    """Research anchors for a single zone (5 parallel queries)."""
    categories: dict[str, AnchorCategory] = {}
    tasks = {}

    for cat_name, (query_tmpl, weight) in ANCHOR_CATEGORIES.items():
        query = query_tmpl.format(zone=zone.name, city=city, country=country)
        tasks[cat_name] = serp_client.search(query, market_profile)

    results = await asyncio.gather(*tasks.values(), return_exceptions=True)
    cat_names = list(tasks.keys())

    anchor_score = 0.0
    for i, cat_name in enumerate(cat_names):
        _, weight = ANCHOR_CATEGORIES[cat_name]
        res = results[i]
        evidence = []
        if not isinstance(res, Exception) and res:
            evidence = [r.title for r in res[:3] if r.title]
        cat = AnchorCategory(name=cat_name, weight=weight, evidence=evidence)
        categories[cat_name] = cat
        anchor_score += cat.score_contribution

    anchor_score = min(10.0, anchor_score)
    has_evidence = any(len(c.evidence) > 0 for c in categories.values())
    confidence = "high" if anchor_score >= 6.0 else ("medium" if anchor_score >= 3.0 else ("low" if has_evidence else "unverified"))

    return AnchorResearch(
        zone_name=zone.name,
        anchor_score=round(anchor_score, 2),
        confidence=confidence,
        categories=categories,
    )


async def research_anchor_places(
    city: str,
    zones: list[Zone],
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[list[AnchorResearch], ResearchDiagnostics]:
    """
    Research demand anchors for all zones in parallel.
    Returns list of AnchorResearch + diagnostics.
    """
    t0 = time.perf_counter()
    country = market_profile.country_name

    logger.info("anchor_research_start", city=city, zones=len(zones))

    zone_tasks = [
        _research_zone_anchors(zone, city, country, serp_client, market_profile)
        for zone in zones
    ]
    anchor_results = await asyncio.gather(*zone_tasks, return_exceptions=True)

    valid_anchors: list[AnchorResearch] = []
    for i, result in enumerate(anchor_results):
        if isinstance(result, Exception):
            logger.warning("anchor_zone_failed", zone=zones[i].name, error=str(result)[:100])
            valid_anchors.append(AnchorResearch(zone_name=zones[i].name, anchor_score=0.0, confidence="unverified"))
        else:
            valid_anchors.append(result)

    total_evidence = sum(
        sum(len(c.evidence) for c in ar.categories.values())
        for ar in valid_anchors
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)

    diagnostics = ResearchDiagnostics(
        research_type="anchors",
        provider="serp",
        status="ok",
        evidence_count=total_evidence,
        latency_ms=latency_ms,
    )

    logger.info("anchor_research_complete", zones=len(valid_anchors), evidence=total_evidence, ms=latency_ms)
    return valid_anchors, diagnostics
