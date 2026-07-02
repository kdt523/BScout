"""
B Scout — Demographics Research
Population and student market extraction via SERP + regex parsing.
"""
from __future__ import annotations

import re
import statistics
import time
from typing import TYPE_CHECKING

from core.logging import get_logger
from services.research.base import Demographics, ResearchDiagnostics

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.demographics")

# Population regex
_POP_RE = re.compile(
    r"\b([0-9]{1,3}(?:,[0-9]{3})*|[0-9]+(?:\.[0-9]+)?)\s*(billion|bn|million|m|thousand|k)?\b",
    re.IGNORECASE,
)

# Student population regex
_STUDENT_RE = re.compile(
    r"\b([0-9]{1,3}(?:,[0-9]{3})+|[0-9]+\s*(?:k|thousand)?)\s*"
    r"(?:students|enrolled|enrollment|youth)\b",
    re.IGNORECASE,
)


def _parse_number(value: str, suffix: str | None) -> float:
    """Parse a number string with optional suffix multiplier."""
    try:
        num = float(value.replace(",", ""))
    except ValueError:
        return 0.0

    s = (suffix or "").lower()
    if s in ("billion", "bn"):
        num *= 1_000_000_000
    elif s in ("million", "m"):
        num *= 1_000_000
    elif s in ("thousand", "k"):
        num *= 1_000
    return num


def _extract_populations(text: str) -> list[float]:
    """Extract plausible population figures from text."""
    candidates = []
    for match in _POP_RE.finditer(text):
        val = _parse_number(match.group(1), match.group(2))
        if 5_000 <= val <= 1_000_000_000:
            candidates.append(val)
    return candidates


def _extract_student_pop(text: str) -> int | None:
    """Extract student population from text."""
    for match in _STUDENT_RE.finditer(text):
        raw = match.group(1).replace(",", "").replace("k", "").replace("thousand", "").strip()
        try:
            val = float(raw)
            if raw.endswith("k") or "thousand" in match.group(1).lower():
                val *= 1000
            if 1_000 <= val <= 5_000_000:
                return int(val)
        except ValueError:
            continue
    return None


async def research_demographics(
    city: str,
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[Demographics, ResearchDiagnostics]:
    """
    Research city population and student market via 6 SERP queries.
    Returns Demographics + diagnostics.
    """
    t0 = time.perf_counter()
    country = market_profile.country_name

    queries = [
        f"{city} {country} population 2024",
        f"{city} city population census data",
        f"how many people live in {city} {country}",
        f"{city} metropolitan area population statistics",
        f"{city} {country} youth student population",
        f"university students enrolled {city} {country}",
    ]

    logger.info("demographics_research_start", city=city, queries=len(queries))

    all_candidates: list[float] = []
    all_student: list[int] = []
    evidence: list[dict] = []
    evidence_count = 0

    for query in queries:
        results = await serp_client.search(query, market_profile)
        for r in results:
            combined = f"{r.title} {r.snippet}"
            pops = _extract_populations(combined)
            if pops:
                all_candidates.extend(pops)
                evidence.append({"query": query, "title": r.title, "snippet": r.snippet[:200]})
                evidence_count += 1
            sp = _extract_student_pop(combined)
            if sp:
                all_student.append(sp)

    # Take median of filtered candidates
    population: int | None = None
    if all_candidates:
        try:
            population = int(statistics.median(all_candidates))
        except Exception:
            population = int(all_candidates[0])

    student_pop: int | None = max(all_student) if all_student else None

    # Confidence
    if population and evidence_count >= 4:
        confidence = "high"
    elif population and evidence_count >= 2:
        confidence = "medium"
    elif population:
        confidence = "low"
    else:
        confidence = "unverified"

    latency_ms = int((time.perf_counter() - t0) * 1000)
    demographics = Demographics(
        city=city,
        population=population,
        population_confidence=confidence,
        student_population=student_pop,
        evidence_count=evidence_count,
        evidence=evidence[:6],
        raw_candidates=all_candidates[:10],
    )

    diagnostics = ResearchDiagnostics(
        research_type="demographics",
        provider="serp",
        status="ok" if population else "unverified",
        evidence_count=evidence_count,
        latency_ms=latency_ms,
    )

    logger.info(
        "demographics_research_complete",
        city=city,
        population=population,
        confidence=confidence,
        evidence=evidence_count,
        ms=latency_ms,
    )
    return demographics, diagnostics
