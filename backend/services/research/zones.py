"""
B Scout — Commercial Zone Research
Discovers high-traffic commercial zones via SERP and scores them.
"""
from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING, Any

from core.logging import get_logger
from services.research.base import ResearchDiagnostics, SearchResult, Zone

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.zones")

# Traffic keyword weights
TRAFFIC_KEYWORDS: list[tuple[str, float]] = [
    ("central business", 1.0),
    ("foot traffic", 1.2),
    ("pedestrian", 1.0),
    ("transit", 0.8),
    ("station", 0.9),
    ("mall", 0.9),
    ("shopping", 0.8),
    ("busy", 0.8),
    ("commercial", 0.8),
    ("tourist", 0.8),
    ("retail", 0.7),
    ("office", 0.7),
    ("university", 0.7),
    ("downtown", 0.7),
    ("nightlife", 0.6),
    ("restaurant", 0.5),
]

# Generic words to strip from zone names
STRIP_WORDS = re.compile(
    r"\b(best|top|guide|where to|things to do|places to visit|in|the|a|an|of|"
    r"near|around|for|with|and|or|to|from|by|at|on|is|are|was|were|be|been|"
    r"have|has|had|do|does|did|will|would|could|should|may|might|must|can|"
    r"about|which|that|this|these|those|it|its|your|you|we|us|our|they|them|their)\b",
    re.IGNORECASE,
)


def _score_traffic(text: str, evidence_count: int) -> float:
    """Calculate traffic score from keyword evidence."""
    t = text.lower()
    kw_score = sum(w for kw, w in TRAFFIC_KEYWORDS if kw in t)
    base = 4.8 + min(evidence_count, 8) * 0.28
    total = base + kw_score
    return round(max(1.0, min(9.6, total)), 2)


def _extract_zone_name(result: SearchResult, city: str) -> str:
    """Extract a clean zone name from a search result."""
    title = result.title or result.snippet
    # Remove city name
    city_parts = city.split(",")[0].strip().lower()
    cleaned = re.sub(re.escape(city_parts), "", title, flags=re.IGNORECASE)
    # Remove generic words
    cleaned = STRIP_WORDS.sub(" ", cleaned).strip()
    # Remove punctuation clusters
    cleaned = re.sub(r"[|•:–—\-]+", " ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    # Truncate to reasonable length
    parts = cleaned.split()
    return " ".join(parts[:5]).title() if parts else title[:40]


async def research_commercial_zones(
    city: str,
    business_type: str,
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[list[Zone], ResearchDiagnostics]:
    """
    Discover and score up to 3 commercial zones via SERP queries.
    Returns zones + diagnostics.
    """
    t0 = time.perf_counter()
    country = market_profile.country_name
    center_lat = market_profile.lat or 14.0
    center_lng = market_profile.lng or 121.0

    # Zone lat/lng offsets from city center
    lat_lng_offsets = [
        (center_lat + 0.0048, center_lng + 0.0048),
        (center_lat - 0.0045, center_lng - 0.0045),
        (center_lat - 0.0025, center_lng + 0.0075),
    ]

    queries = [
        f"high foot traffic commercial district {city} {country} {business_type}",
        f"best retail streets shopping district {city} {country}",
        f"busy transit university office corridor {city} {country} {business_type}",
    ]

    logger.info("zone_research_start", city=city, business_type=business_type, queries=len(queries))

    all_results: list[list[SearchResult]] = []
    for q in queries:
        res = await serp_client.search(q, market_profile)
        all_results.append(res)

    zones: list[Zone] = []
    total_evidence = 0

    for i, results in enumerate(all_results):
        lat, lng = lat_lng_offsets[i]
        query = queries[i]

        if not results:
            # Unverified fallback zone
            zones.append(Zone(
                name=f"Candidate Zone {i + 1} (Unverified)",
                lat=lat, lng=lng,
                traffic_score=0.0,
                traffic_confidence="unverified",
                description=f"No SERP evidence found for query: {query}",
            ))
            continue

        # Use first result for zone name
        primary = results[0]
        zone_name = _extract_zone_name(primary, city)
        if not zone_name or len(zone_name) < 3:
            zone_name = f"Commercial District {i + 1}"

        # Score from all results combined
        combined_text = " ".join(r.combined_text() for r in results)
        traffic_score = _score_traffic(combined_text, len(results))

        evidence = [
            {"title": r.title, "snippet": r.snippet[:200], "source": r.source}
            for r in results[:5]
        ]
        total_evidence += len(results)

        confidence = "high" if len(results) >= 4 else ("medium" if len(results) >= 2 else "low")
        zones.append(Zone(
            name=zone_name,
            lat=lat, lng=lng,
            traffic_score=traffic_score,
            traffic_confidence=confidence,
            traffic_source="SERP" + ("+BrightData" if any(r.source == "brightdata" for r in results) else "+DuckDuckGo"),
            description=primary.snippet[:300],
            evidence=evidence,
        ))

    latency_ms = int((time.perf_counter() - t0) * 1000)
    diagnostics = ResearchDiagnostics(
        research_type="traffic",
        provider="brightdata" if any(any(r.source == "brightdata" for r in res) for res in all_results if res) else "duckduckgo_direct",
        status="ok",
        evidence_count=total_evidence,
        latency_ms=latency_ms,
    )

    logger.info("zone_research_complete", zones=len(zones), evidence=total_evidence, ms=latency_ms)
    return zones, diagnostics
