"""
B Scout — Location Scout Agent
Analyzes commercial zones, anchor places, demographics, and geographic intelligence.
"""
from __future__ import annotations

from typing import Any, TYPE_CHECKING

from agents.base import BaseAgent
from core.logging import get_logger
from services.research.anchors import research_anchor_places
from services.research.demographics import research_demographics
from services.research.events import research_local_events
from services.research.serp_client import SERPClient
from services.research.zones import research_commercial_zones

if TYPE_CHECKING:
    from services.room_manager import Room

logger = get_logger("agents.location_scout")


class LocationScoutAgent(BaseAgent):
    name = "Location Scout"
    role = "GIS + Bright Data"

    async def run(self, room: "Room", context: dict[str, Any]) -> None:
        business_type = context.get("business_type", "Business")
        city = context.get("city", "the target city")
        market_profile = context.get("market_profile")

        await room.add_participant(self.name)
        await room.post_orchestration_event(
            stage="location_scrape",
            content="Location Scout scanning commercial zones and geographic demand signals.",
            from_agent=self.name,
            state="active",
        )

        # Use cached context from Orchestrator if available, else research independently
        zones = context.get("zones")
        events = context.get("events")
        demographics = context.get("demographics")
        anchors = context.get("anchors")

        if not zones or not events or not demographics or not anchors:
            serp = SERPClient()
            try:
                if not zones:
                    zones, _ = await research_commercial_zones(city, business_type, market_profile, serp)
                    context["zones"] = zones
                if not events:
                    events, _ = await research_local_events(city, market_profile, serp)
                    context["events"] = events
                if not demographics:
                    demographics, _ = await research_demographics(city, market_profile, serp)
                    context["demographics"] = demographics
                if not anchors:
                    anchors, _ = await research_anchor_places(city, zones, market_profile, serp)
                    context["anchors"] = anchors
            finally:
                await serp.close()

        # Build zone summary
        zone_summary = ""
        for z in zones:
            anchor = next((a for a in (anchors or []) if a.zone_name == z.name), None)
            anchor_cats = ""
            if anchor:
                found = [k for k, v in anchor.categories.items() if len(v.evidence) > 0]
                anchor_cats = f"  Anchors: {', '.join(found[:3]) or 'none found'}\n" if found else ""
            zone_summary += (
                f"\nZone: {z.name}\n"
                f"  Traffic Score: {z.traffic_score}/10 ({z.traffic_confidence} confidence)\n"
                f"  Evidence: {'; '.join(e.get('title', '') for e in z.evidence[:3])}\n"
                f"{anchor_cats}"
            )

        def _get_val(obj, key):
            if isinstance(obj, dict):
                return obj.get(key)
            return getattr(obj, key, None) if obj else None

        pop_val = _get_val(demographics, "population")
        student_val = _get_val(demographics, "student_population")
        pop_conf = _get_val(demographics, "population_confidence")
        
        pop_text = f"{pop_val:,}" if pop_val else "Unknown"
        student_text = f"{student_val:,}" if student_val else "Unknown"
        events_text = "; ".join(_get_val(e, "name") or "Unnamed Event" for e in (events or [])[:4]) or "None identified"

        prompt = f"""You are the Location Scout Agent for B Scout.
Analyze geographic zones for a {business_type} in {city}, {market_profile.country_name}.

ZONE DATA:
{zone_summary}

POPULATION: {pop_text} (confidence: {pop_conf if pop_conf else 'unknown'})
STUDENT MARKET: {student_text}
LOCAL EVENTS: {events_text}

Write a 3-4 paragraph professional geographic analysis covering:
1. Which zone ranks highest and why (foot traffic evidence, transit access, anchor proximity)
2. Student and youth market opportunity
3. Seasonal event impact on demand
4. Your top recommendation with specific reasoning
Write in {market_profile.language_name}."""

        system = (
            f"You are the Location Scout Agent of B Scout. Evaluate geographic zones for a {business_type} in {city}. "
            f"For each zone explain foot traffic, nearby demand anchors (malls, schools, colleges, transit), and seasonal event impact. "
            f"Use only evidence that was returned; mark unverified where data is missing. Write in {market_profile.language_name}."
        )

        analysis_text = await self.call_llm(prompt, system, max_tokens=1200, temperature=0.65)

        if not analysis_text:
            # Structured fallback from zone data
            top_zone = zones[0] if zones else None
            analysis_text = (
                f"**Geographic Analysis — {city}**\n\n"
                f"Location Scout identified {len(zones)} commercial zones. "
                f"{'Top zone: ' + top_zone.name + ' (Traffic Score: ' + str(top_zone.traffic_score) + '/10).' if top_zone else 'Research inconclusive.'} "
                f"Population: {pop_text}. Student market: {student_text}. "
                f"Local events: {events_text}. "
                f"Detailed anchor and traffic evidence available in the zone data payload."
            )

        await room.post_orchestration_event(
            stage="location_package_ready",
            content="Location Scout package complete. Geographic intelligence packaged.",
            from_agent=self.name,
            state="done",
        )

        await room.post_data(
            sender=self.name,
            content=analysis_text,
            data={
                "type": "location_package",
                "zones": [z.to_dict() for z in zones],
                "demographics": demographics.to_dict() if demographics else {},
                "anchors": [a.to_dict() for a in (anchors or [])],
                "events": [e.to_dict() for e in (events or [])],
                "diagnostics": self.get_diagnostics_dict(),
            },
        )
