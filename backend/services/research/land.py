"""
B Scout — Land Research
Commercial land/lease pricing research with country cost index.
"""
from __future__ import annotations

import re
import time
from typing import TYPE_CHECKING

from core.logging import get_logger
from services.research.base import LandResearch, ResearchDiagnostics, Zone

if TYPE_CHECKING:
    from services.market_profile import MarketProfile
    from services.research.serp_client import SERPClient

logger = get_logger("research.land")

# Country cost index (relative to global average baseline = 1.0)
COUNTRY_COST_INDEX: dict[str, float] = {
    "US": 3.20, "GB": 2.80, "AU": 2.60, "CA": 2.40, "JP": 2.80,
    "DE": 2.20, "FR": 2.40, "SG": 3.50, "HK": 4.20, "AE": 2.90,
    "NZ": 2.30, "CH": 3.80, "SE": 2.10, "NL": 2.30, "NO": 2.50,
    "KR": 1.80, "CN": 1.60, "TW": 1.70, "TH": 0.70, "MY": 0.65,
    "ID": 0.55, "PH": 0.45, "VN": 0.40, "IN": 0.38, "PK": 0.30,
    "BD": 0.28, "NG": 0.35, "KE": 0.40, "ZA": 0.55, "BR": 0.75,
    "MX": 0.70, "AR": 0.50, "CO": 0.55, "CL": 0.80, "PE": 0.55,
    "EG": 0.30, "MA": 0.38, "GH": 0.38, "ET": 0.22, "TR": 0.55,
}

# Lot size by business type (sqm)
LOT_SIZES: dict[str, float] = {
    "co-work": 220.0, "cowork": 220.0, "office": 220.0, "coworking": 220.0,
    "restaurant": 180.0, "cafe": 160.0, "coffee": 160.0,
    "retail": 150.0, "boutique": 150.0, "shop": 150.0,
}

# Currency price regex — supports $, USD, EUR, €, GBP, £, JPY, ¥, PHP, ₱
_PRICE_RE = re.compile(
    r"(?:\$|USD|EUR|€|GBP|£|JPY|¥|PHP|₱|PHP|"
    r"AED|SGD|AUD|CAD|MXN|BRL|INR|IDR|THB|MYR|VND|KRW|CNY)\s*"
    r"([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?)\s*(million|mil|m|k|thousand)?",
    re.IGNORECASE,
)


def _get_lot_size(business_type: str) -> float:
    bt = business_type.lower()
    for key, size in LOT_SIZES.items():
        if key in bt:
            return size
    return 120.0


def _parse_prices(text: str) -> list[float]:
    """Extract price values from text."""
    prices = []
    for match in _PRICE_RE.finditer(text):
        try:
            val = float(match.group(1).replace(",", ""))
            suffix = (match.group(2) or "").lower()
            if suffix in ("million", "mil", "m"):
                val *= 1_000_000
            elif suffix in ("k", "thousand"):
                val *= 1_000
            if 1_000 <= val <= 500_000_000:
                prices.append(val)
        except (ValueError, IndexError):
            continue
    return prices


async def research_land_listings(
    city: str,
    zones: list[Zone],
    business_type: str,
    market_profile: "MarketProfile",
    serp_client: "SERPClient",
) -> tuple[list[LandResearch], ResearchDiagnostics]:
    """
    Research commercial land/lease pricing for each zone.
    Returns LandResearch list + diagnostics.
    """
    t0 = time.perf_counter()
    country_code = market_profile.country_code.upper()
    country = market_profile.country_name
    cost_idx = COUNTRY_COST_INDEX.get(country_code, 1.0)
    lot_size = _get_lot_size(business_type)
    currency_code = market_profile.currency_code
    currency_symbol = market_profile.currency_symbol
    usd_rate = market_profile.usd_to_local_rate

    land_results: list[LandResearch] = []
    total_evidence = 0

    for zone in zones:
        query = f"commercial lot for sale near {zone.name} {city} {country} price"
        results = await serp_client.search(query, market_profile)

        combined_text = " ".join(f"{r.title} {r.snippet}" for r in results)
        parsed_prices = _parse_prices(combined_text)

        # Estimated base prices (USD) → converted to local currency
        land_usd_sqm = (450 + zone.traffic_score * 180) * cost_idx
        rent_usd_sqm_month = (9 + zone.traffic_score * 2.8) * cost_idx

        # Convert to local
        land_local_sqm = land_usd_sqm * usd_rate
        rent_local_sqm = rent_usd_sqm_month * usd_rate

        land_total = land_local_sqm * lot_size
        rent_monthly = rent_local_sqm * lot_size
        rent_annual = rent_monthly * 12

        years_to_purchase = (land_total / rent_annual) if rent_annual > 0 else 99.0

        # Decision logic
        opp = zone.opportunity_score
        if years_to_purchase <= 5.5 and opp >= 7.0:
            decision = "BUY / LAND-BANK"
        elif years_to_purchase <= 8.0 and opp >= 6.5:
            decision = "LEASE WITH PURCHASE OPTION"
        else:
            decision = "LEASE FIRST"

        evidence = [
            {"title": r.title, "snippet": r.snippet[:200], "source": r.source}
            for r in results[:4]
        ]
        total_evidence += len(results)

        land_results.append(LandResearch(
            zone_name=zone.name,
            lat=zone.lat,
            lng=zone.lng,
            lot_size_sqm=lot_size,
            land_price_sqm=round(land_local_sqm, 2),
            rent_sqm_month=round(rent_local_sqm, 2),
            land_purchase_total=round(land_total, 2),
            monthly_rent_total=round(rent_monthly, 2),
            years_to_purchase=round(years_to_purchase, 1),
            decision=decision,
            currency_code=currency_code,
            currency_symbol=currency_symbol,
            listing_count=len(results),
            parsed_prices=parsed_prices[:5],
            evidence=evidence,
            opportunity_score=zone.opportunity_score,
        ))

    latency_ms = int((time.perf_counter() - t0) * 1000)
    diagnostics = ResearchDiagnostics(
        research_type="land",
        provider="serp",
        status="ok",
        evidence_count=total_evidence,
        latency_ms=latency_ms,
    )

    logger.info("land_research_complete", zones=len(land_results), evidence=total_evidence, ms=latency_ms)
    return land_results, diagnostics
