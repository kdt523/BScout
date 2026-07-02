"""
B Scout — Local Events Research
Identifies major local events and festivals via SERP.
"""
from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from core.logging import get_logger
from services.research.base import LocalEvent, ResearchDiagnostics

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.events")

# Month detection pattern
MONTH_RE = re.compile(
    r"\b(January|February|March|April|May|June|July|August|September|"
    r"October|November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec|"
    r"Q[1-4]|first quarter|second quarter|third quarter|fourth quarter|"
    r"summer|winter|spring|autumn|fall|holiday|christmas|new year|easter|ramadan)\b",
    re.IGNORECASE,
)

IMPACT_KEYWORDS = {
    "high": ["major", "international", "national", "grand", "festival", "parade", "thousands", "millions"],
    "medium": ["local", "annual", "community", "city", "regional", "celebration"],
    "low": ["small", "weekly", "market", "bazaar"],
}


def _detect_period(text: str) -> str | None:
    match = MONTH_RE.search(text)
    return match.group(0).title() if match else None


def _detect_impact(text: str) -> str:
    lower = text.lower()
    for level, keywords in IMPACT_KEYWORDS.items():
        if any(kw in lower for kw in keywords):
            return level
    return "medium"


async def research_local_events(
    city: str,
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[list[LocalEvent], ResearchDiagnostics]:
    """
    Research local events and festivals in the target city.
    Returns up to 6 events + diagnostics. Never fabricates.
    """
    t0 = time.perf_counter()
    country = market_profile.country_name

    queries = [
        f"major events festivals calendar in {city} {country}",
        f"annual festivals celebrations {city} {country}",
    ]

    logger.info("events_research_start", city=city)

    all_results = []
    for q in queries:
        results = await serp_client.search(q, market_profile)
        all_results.extend(results)

    # Deduplicate by normalized title
    seen: set[str] = set()
    events: list[LocalEvent] = []

    for r in all_results:
        key = re.sub(r"\W+", "", r.title).lower()[:20]
        if key in seen or not r.title:
            continue
        seen.add(key)
        combined = f"{r.title} {r.snippet}"
        events.append(LocalEvent(
            name=r.title[:100],
            period=_detect_period(combined),
            impact=_detect_impact(combined),
        ))
        if len(events) >= 6:
            break

    latency_ms = int((time.perf_counter() - t0) * 1000)
    diagnostics = ResearchDiagnostics(
        research_type="events",
        provider="serp",
        status="ok" if events else "no_data",
        evidence_count=len(events),
        latency_ms=latency_ms,
    )

    logger.info("events_research_complete", city=city, events=len(events), ms=latency_ms)
    return events, diagnostics
