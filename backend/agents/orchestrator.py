"""
B Scout — Orchestrator Agent
Coordinates the full research workflow and launches parallel agents.
"""
from __future__ import annotations

import asyncio
from typing import Any, TYPE_CHECKING

from agents.base import BaseAgent
from core.logging import get_logger
from services.research.anchors import research_anchor_places
from services.research.demographics import research_demographics
from services.research.events import research_local_events
from services.research.serp_client import SERPClient
from services.research.zones import research_commercial_zones

if TYPE_CHECKING:
    from agents.competitor_analyst import CompetitorAnalystAgent
    from agents.location_scout import LocationScoutAgent
    from services.room_manager import Room

logger = get_logger("agents.orchestrator")


class OrchestratorAgent(BaseAgent):
    name = "Orchestrator"
    role = "Coordinator"

    async def run(self, room: "Room", context: dict[str, Any]) -> None:
        business_type = context.get("business_type", "Business")
        city = context.get("city", "the target city")
        market_profile = context.get("market_profile")

        await room.add_participant(self.name)
        await room.post_orchestration_event(
            stage="room_open",
            content=f"Orchestrator online. Initializing research for {business_type} in {city}.",
            from_agent=self.name,
            to_agents=["Location Scout", "Competitor Analyst", "Business Planner"],
            state="active",
        )

        # --- Phase 1: Shared parallel research ---
        serp = SERPClient()
        try:
            await room.post_status("🔍 Phase 1: Scanning local events & market data…")

            # Fire all three in parallel with individual progress updates
            async def _research_events():
                await room.post_status(f"📅 Searching local events and festivals in {city}…")
                result = await research_local_events(city, market_profile, serp)
                await room.post_status(f"✅ Events scan complete — {len(result[0])} events found.")
                return result

            async def _research_zones():
                await room.post_status(f"🏙️ Identifying high-traffic commercial zones in {city}…")
                result = await research_commercial_zones(city, business_type, market_profile, serp)
                await room.post_status(f"✅ Zone scan complete — {len(result[0])} zones identified.")
                return result

            async def _research_demographics():
                await room.post_status(f"👥 Analysing demographic profile for {city}…")
                result = await research_demographics(city, market_profile, serp)
                await room.post_status("✅ Demographics scan complete.")
                return result

            events_task = asyncio.create_task(_research_events())
            zones_task = asyncio.create_task(_research_zones())
            demographics_task = asyncio.create_task(_research_demographics())

            try:
                (events, ev_diag), (zones, zone_diag), (demographics, demo_diag) = await asyncio.wait_for(
                    asyncio.gather(events_task, zones_task, demographics_task),
                    timeout=90.0,
                )
            except asyncio.TimeoutError:
                await room.post_status("⚠️ Phase 1 research timed out — proceeding with partial data.")
                events, ev_diag = ([], None)
                zones, zone_diag = ([], None)
                demographics, demo_diag = (None, None)

            # Anchor research needs zones first
            await room.post_status(f"📍 Researching anchor businesses near {city} zones…")
            anchors, anchor_diag = await research_anchor_places(city, zones, market_profile, serp)
            await room.post_status(f"✅ Anchor scan complete — {len(anchors)} anchor places found.")

            # SERP for business registration
            await room.post_status(f"📋 Looking up {business_type} registration requirements in {city}…")
            reg_results = await serp.search(
                f"how to register {business_type} business in {city} {market_profile.country_name}",
                market_profile,
            )

            context["zones"] = zones
            context["events"] = events
            context["demographics"] = demographics
            context["anchors"] = anchors
            context["registration_results"] = reg_results
            context["zone_diagnostics"] = zone_diag
            context["demographics_diagnostics"] = demo_diag
            context["anchor_diagnostics"] = anchor_diag
            context["events_diagnostics"] = ev_diag

        finally:
            await serp.close()

        await room.post_orchestration_event(
            stage="shared_context_ready",
            content="Market intelligence compiled. Broadcasting context to specialist agents.",
            from_agent=self.name,
            to_agents=["Location Scout", "Competitor Analyst"],
            state="done",
            data={
                "zones_found": len(context.get("zones", [])),
                "events_found": len(context.get("events", [])),
                "population": context.get("demographics", {}).population if hasattr(context.get("demographics", {}), "population") else None,
            },
        )

        # --- Phase 2: Orchestrator introduction ---
        intro_prompt = f"""You are the B Scout Orchestrator Agent.
Write a 2-paragraph professional introduction explaining:
1. You have just coordinated parallel research for a {business_type} in {city}.
2. You've discovered {len(context.get('zones', []))} commercial zones, {len(context.get('events', []))} local events, and compiled demographic data.
3. The Location Scout and Competitor Analyst will now run in parallel.
4. The Business Planner will synthesize all findings into the final investor-grade report.
Keep it professional, specific to the location, and optimistic but factual."""

        system = "You are the Orchestrator of B Scout, a multi-agent AI expansion intelligence platform. Write in clear, professional English."
        intro_text = await self.call_llm(intro_prompt, system, max_tokens=400, temperature=0.6)

        if not intro_text:
            intro_text = (
                f"B Scout Orchestrator has initialized a parallel research session for **{business_type}** in **{city}**.\n\n"
                f"Phase 1 complete: {len(context.get('zones', []))} commercial zones identified, "
                f"{len(context.get('events', []))} local events found. "
                f"The Location Scout and Competitor Analyst are now running in parallel to analyze geographic opportunities "
                f"and competitive dynamics. The Business Planner will synthesize all findings into your investor-grade report."
            )

        await room.post_text(
            sender=self.name,
            role="agent",
            content=intro_text,
            data={"diagnostics": self.get_diagnostics_dict()},
        )

        # --- Phase 3: Launch parallel agents via Band ---
        from services.band_client import band_client
        from config import settings

        if settings.has_band:
            await room.post_orchestration_event(
                stage="parallel_handoff",
                content="Dispatching Location Scout and Competitor Analyst in parallel to the Band network.",
                from_agent=self.name,
                to_agents=["Location Scout", "Competitor Analyst"],
                state="active",
            )

            # Create Band Room
            band_room_id = await band_client.create_room(f"BScout: {business_type} in {city}")
            if band_room_id:
                # Store mapping so the adapter knows where to route messages
                from agents.band_adapter import BAND_ROOM_MAP
                BAND_ROOM_MAP[band_room_id] = room.room_id

                # Add sub-agents
                await band_client.add_participant(band_room_id, settings.BAND_LOCATION_SCOUT_ID)
                await band_client.add_participant(band_room_id, settings.BAND_COMPETITOR_ANALYST_ID)
                await band_client.add_participant(band_room_id, settings.BAND_BUSINESS_PLANNER_ID)

                # Dump context payload
                import json
                payload = json.dumps(context, default=str)
                message = f"Please begin analysis.\n\n---PAYLOAD---\n```json\n{payload}\n```"
                await band_client.send_message(band_room_id, message)
            else:
                await room.post_error(self.name, "Failed to create Band room. Falling back to local execution.")
                settings.BAND_ORCHESTRATOR_KEY = "" # Force local fallback
        
        if not settings.has_band:
            await room.post_orchestration_event(
                stage="parallel_handoff",
                content="Dispatching Location Scout and Competitor Analyst locally.",
                from_agent=self.name,
                to_agents=["Location Scout", "Competitor Analyst"],
                state="active",
            )

            # Import here to avoid circular imports
            from agents.location_scout import LocationScoutAgent
            from agents.competitor_analyst import CompetitorAnalystAgent

            location_agent = LocationScoutAgent()
            competitor_agent = CompetitorAnalystAgent()

            await asyncio.gather(
                location_agent.run(room, context),
                competitor_agent.run(room, context),
            )

            # --- Phase 4: Signal merge (Local only) ---
            await room.post_orchestration_event(
                stage="merge_handoff",
                content="Both packages received. Merging intelligence for Business Planner synthesis.",
                from_agent=self.name,
                to_agents=["Business Planner"],
                state="active",
            )

            # --- Phase 5: Business Planner (Local only) ---
            from agents.business_planner import BusinessPlannerAgent
            planner = BusinessPlannerAgent()
            await planner.run(room, context)

            # --- Done ---
            await room.post_orchestration_event(
                stage="consensus_closed",
                content="B Scout analysis complete. Consensus report ready.",
                from_agent=self.name,
                state="done",
            )
