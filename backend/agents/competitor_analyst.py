"""
B Scout — Competitor Analyst Agent
Uses LangChain LCEL internally (cross-framework interoperability demo).
"""
from __future__ import annotations

from typing import Any, TYPE_CHECKING

from agents.base import BaseAgent
from agents.langchain_reasoner import LangChainReasoner
from core.logging import get_logger
from services.research.competitors import research_competitors
from services.research.serp_client import SERPClient
from services.research.zones import research_commercial_zones

if TYPE_CHECKING:
    from services.room_manager import Room

logger = get_logger("agents.competitor_analyst")


class CompetitorAnalystAgent(BaseAgent):
    name = "Competitor Analyst"
    role = "Market Saturation"
    REASONING_FRAMEWORK = "LangChain"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.reasoner = LangChainReasoner()

    async def run(self, room: "Room", context: dict[str, Any]) -> None:
        business_type = context.get("business_type", "Business")
        city = context.get("city", "the target city")
        market_profile = context.get("market_profile")

        await room.add_participant(self.name)
        await room.post_orchestration_event(
            stage="competitor_scrape",
            content="Competitor Analyst mapping market saturation via LangChain LCEL reasoning.",
            from_agent=self.name,
            state="active",
        )

        # Get or research zones
        zones = context.get("zones")
        serp = SERPClient()
        try:
            if not zones:
                zones, _ = await research_commercial_zones(city, business_type, market_profile, serp)
                context["zones"] = zones

            # Enrich zones with competitor data
            enriched_zones, comp_diag = await research_competitors(
                city, zones, business_type, market_profile, serp
            )
            context["enriched_zones"] = enriched_zones
            context["competitor_diagnostics"] = comp_diag
        finally:
            await serp.close()

        # Build prompt for LangChain reasoning
        zone_lines = []
        for z in enriched_zones:
            zone_lines.append(
                f"Zone: {z.name} | Traffic: {z.traffic_score}/10 | "
                f"Competitors: {z.competitor_count} | Saturation: {z.saturation_score}/10 | "
                f"Opportunity: {z.opportunity_score}/10"
            )
            for c in z.competitors[:3]:
                zone_lines.append(f"  - {c.get('name', '')}: {c.get('snippet', '')[:100]}")

        prompt = f"""Analyze competitive landscape for a {business_type} in {city}, {market_profile.country_name}.

ZONE COMPETITIVE DATA:
{chr(10).join(zone_lines)}

Provide a 3-paragraph competitive analysis:
1. Which zones have the best competitive gap (blue ocean opportunities)
2. Key competitor patterns and differentiation strategies
3. Recommended positioning to win market share
Be specific and evidence-based."""

        system = (
            f"You are the Competitor Analyst Agent of B Scout. Analyze market saturation and competitive dynamics "
            f"for a {business_type} in {city}. Provide strategic competitive intelligence. "
            f"Framework: LangChain LCEL. Write in {market_profile.language_name}."
        )

        # Use LangChain internally
        analysis_text, lc_diagnostics = await self.reasoner.run(prompt, system)

        if not analysis_text:
            # Structured fallback
            best_zone = max(enriched_zones, key=lambda z: z.opportunity_score) if enriched_zones else None
            analysis_text = (
                f"**Competitive Analysis — {city}**\n\n"
                f"Competitor Analyst mapped {sum(z.competitor_count for z in enriched_zones)} total competitors "
                f"across {len(enriched_zones)} zones via SERP research. "
                f"{'Best opportunity zone: ' + best_zone.name + ' (opportunity score: ' + str(best_zone.opportunity_score) + '/10).' if best_zone else ''} "
                f"Market saturation data available in zone payload. "
                f"Strategic positioning recommendations require differentiation based on local competitor gaps."
            )

        # Merge LangChain diagnostics into base diagnostics
        full_diagnostics = {**self.get_diagnostics_dict(), **lc_diagnostics, "framework": "LangChain"}

        await room.post_orchestration_event(
            stage="competitor_package_ready",
            content="Competitor Analyst package complete. Market saturation mapped.",
            from_agent=self.name,
            state="done",
        )

        await room.post_data(
            sender=self.name,
            content=analysis_text,
            data={
                "type": "competitor_package",
                "enriched_zones": [z.to_dict() for z in enriched_zones],
                "competitor_diagnostics": comp_diag.to_dict(),
                "diagnostics": full_diagnostics,
            },
        )
