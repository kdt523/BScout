"""
B Scout — Business Planner Agent
Synthesizes all research into the final report and generates the PDF.
"""
from __future__ import annotations

import asyncio
import json
import os
from datetime import datetime, timezone
from typing import Any, TYPE_CHECKING

from agents.base import BaseAgent
from core.logging import get_logger
from services.market_profile import MarketProfile
from services.research.anchors import research_anchor_places
from services.research.demographics import research_demographics
from services.research.land import research_land_listings
from services.research.serp_client import SERPClient
from services.scoring.opportunity import OpportunityScorer

if TYPE_CHECKING:
    from services.room_manager import Room

logger = get_logger("agents.business_planner")


class BusinessPlannerAgent(BaseAgent):
    name = "Business Planner"
    role = "Strategy Architect"

    async def run(self, room: "Room", context: dict[str, Any]) -> None:
        business_type = context.get("business_type", "Business")
        city = context.get("city", "the target city")
        market_profile: MarketProfile = context.get("market_profile")
        session_id = context.get("session_id", "unknown")

        await room.add_participant(self.name)
        await asyncio.sleep(1.5)  # Allow parallel agents to settle

        # --- Gather all context ---
        enriched_zones = context.get("enriched_zones") or context.get("zones") or []
        demographics = context.get("demographics")
        anchors = context.get("anchors")
        events = context.get("events", [])

        serp = SERPClient()
        try:
            if not demographics:
                demographics, _ = await research_demographics(city, market_profile, serp)
                context["demographics"] = demographics
            if not anchors and enriched_zones:
                anchors, _ = await research_anchor_places(city, enriched_zones, market_profile, serp)
                context["anchors"] = anchors

            await room.post_orchestration_event(
                stage="strategy_research",
                content="Business Planner researching industry trends and best practices.",
                from_agent=self.name,
                state="active",
            )

            strategy_results = await serp.search(
                f"{business_type} business model trends best practices 2024",
                market_profile,
            )

            await room.post_orchestration_event(
                stage="registration_research",
                content="Business Planner researching business registration requirements.",
                from_agent=self.name,
                state="active",
            )

            reg_results = context.get("registration_results") or await serp.search(
                f"how to register {business_type} business in {city} {market_profile.country_name}",
                market_profile,
            )

            land_research_list, land_diag = await research_land_listings(
                city, enriched_zones, business_type, market_profile, serp
            )
            context["land_research"] = land_research_list
        finally:
            await serp.close()

        # --- Registration guide ---
        reg_evidence = " ".join(f"{r.title}: {r.snippet}" for r in reg_results[:5])
        reg_prompt = f"""Write a step-by-step business registration and compliance guide for opening a {business_type} in {city}, {market_profile.country_name}.

Evidence from research:
{reg_evidence}

Include:
1. Legal entity type (sole proprietor / corporation / LLC equivalent)
2. Required permits and licenses (list with issuing authority)
3. Tax registration steps
4. Health/safety/food permits if applicable
5. Estimated timeline and costs in {market_profile.currency_code}
Write in professional Markdown with numbered steps."""

        reg_guide = await self.call_llm(
            reg_prompt,
            f"You are a business compliance expert specializing in {market_profile.country_name}.",
            max_tokens=1200,
        )
        if not reg_guide:
            reg_guide = f"## Business Registration Guide — {city}, {market_profile.country_name}\n\n*Registration research completed. Consult a local business attorney for compliance verification.*"

        # --- Opportunity scoring ---
        scorer = OpportunityScorer()
        best_zone = enriched_zones[0] if enriched_zones else None
        opp_score_obj = None
        opportunity_score = 7.0

        if best_zone:
            best_anchor = next((a for a in (anchors or []) if a.zone_name == best_zone.name), None)
            if best_anchor:
                from services.research.base import AnchorResearch, AnchorCategory
                if not hasattr(best_anchor, "categories"):
                    best_anchor = AnchorResearch(zone_name=best_zone.name)

                opp_score_obj = scorer.calculate(
                    zone=best_zone,
                    demographics=demographics,
                    anchor_research=best_anchor,
                    events=events or [],
                )
                opportunity_score = opp_score_obj.score

        # --- Build comprehensive business plan prompt ---
        zone_data = "\n".join(
            f"  {z.name}: traffic={z.traffic_score}/10, competitors={z.competitor_count}, opportunity={z.opportunity_score}/10"
            for z in enriched_zones[:3]
        )
        pop_text = f"{demographics.population:,}" if demographics and demographics.population else "Unknown"
        land_data = "\n".join(
            f"  {l.zone_name}: {l.decision} | Rent={l.currency_symbol}{l.monthly_rent_total:,.0f}/mo | Purchase={l.currency_symbol}{l.land_purchase_total:,.0f}"
            for l in land_research_list[:3]
        )

        plan_system = (
            f"You are the Business Planner Agent of B Scout, writing an investor-grade feasibility report. "
            f"Use {market_profile.currency_code} ({market_profile.currency_symbol}) for all financial figures. "
            f"Write in {market_profile.language_name}. Be specific, evidence-based, and actionable."
        )

        plan_prompt = f"""Write a complete investor-grade business plan for a {business_type} in {city}, {market_profile.country_name}.

OPPORTUNITY SCORE: {opportunity_score:.1f}/10
RECOMMENDED ZONE: {best_zone.name if best_zone else 'To be confirmed'}
POPULATION: {pop_text}

ZONE ANALYSIS:
{zone_data}

SITE ACQUISITION:
{land_data}

EVENTS: {', '.join(e.name for e in (events or [])[:4]) or 'None identified'}

Write comprehensive sections covering:
1. FINDINGS SUMMARY — Recommended site, opportunity score assessment
2. MARKET DEMAND ANALYSIS — Population, demographics, demand drivers
3. LOCATION & TRAFFIC EVIDENCE — Zone-by-zone analysis
4. COMPETITOR SATURATION — Competition assessment, differentiation strategy
5. CUSTOMER SEGMENTS — Primary and secondary target segments
6. UNIQUE VALUE PROPOSITION — How to differentiate in this market
7. OPERATIONS PLAN — Key operational requirements, staffing, suppliers
8. MARKETING & LAUNCH STRATEGY — Pre-launch, launch, and growth tactics
9. SITE ACQUISITION STRATEGY — Lease vs buy analysis
10. RISK CONTROLS — Top 3 risks and mitigation
11. YEAR 1 FINANCIAL PROJECTIONS — Revenue, COGS, expenses, net profit (in {market_profile.currency_code})

Format as clean professional prose. Be specific to {city}."""

        plan_text = await self.call_llm(plan_prompt, plan_system, max_tokens=3000, temperature=0.7)
        if not plan_text:
            plan_text = f"# Business Plan: {business_type} — {city}\n\n*Full analysis compiled from {len(enriched_zones)} zones. Please retry for AI-generated narrative.*"

        # --- Seasonal forecast ---
        bt_lower = business_type.lower()
        if "coffee" in bt_lower or "cafe" in bt_lower:
            quarters = ["Academic Peak", "Exam Season", "Off-Peak Dry Season", "Holiday Surge"]
        elif "retail" in bt_lower or "boutique" in bt_lower:
            quarters = ["Back-to-School", "Mid-Year Sale", "Pre-Holiday Build", "Holiday + New Year"]
        elif "co-work" in bt_lower or "office" in bt_lower:
            quarters = ["New Year Launch", "Q2 Expansion", "Rainy Season Stable", "Year-End Corporate"]
        else:
            quarters = ["Q1 Launch", "Q2 Growth", "Q3 Stable", "Q4 Peak"]

        seasonal_forecast = {}
        for i, q in enumerate(quarters):
            base_demand = 0.7 + (i * 0.08)
            seasonal_forecast[q] = {
                "index": min(1.0, base_demand),
                "label": "High" if base_demand >= 0.9 else "Medium" if base_demand >= 0.75 else "Low",
                "quarter": f"Q{i + 1}",
            }

        # --- Build plan details dict ---
        plan_details = {
            "full_plan": plan_text,
            "registration_guide": reg_guide,
            "opportunity_score": round(opportunity_score, 2),
            "opportunity_explanation": scorer.explain(opp_score_obj) if opp_score_obj else "",
            "recommended_zone": best_zone.name if best_zone else "",
            "business_type": business_type,
            "city": city,
            "country": market_profile.country_name,
            "currency_code": market_profile.currency_code,
            "currency_symbol": market_profile.currency_symbol,
        }

        # --- Generate PDF ---
        pdf_path = None
        pdf_url = None
        from config import settings  # ensure available for both PDF and metadata blocks
        try:
            from services.pdf_generator import generate_business_plan_pdf
            pdf_filename = f"{session_id}_business_plan.pdf"
            pdf_file_path = os.path.join(settings.REPORTS_DIR, pdf_filename)

            generate_business_plan_pdf(
                file_path=pdf_file_path,
                session_id=session_id,
                business_type=business_type,
                city=city,
                zones=[z.to_dict() for z in enriched_zones],
                seasonal_forecast=seasonal_forecast,
                plan_details=plan_details,
                events=[e.to_dict() for e in (events or [])],
                land_research=[l.to_dict() for l in land_research_list],
                demographics=demographics.to_dict() if demographics else {},
                anchor_research=[a.to_dict() for a in (anchors or [])],
                market_profile=market_profile.to_dict(),
            )
            pdf_path = pdf_file_path
            pdf_url = f"/static/reports/{pdf_filename}"
            logger.info("pdf_generated", path=pdf_file_path)
        except Exception as exc:
            logger.error("pdf_generation_failed", error=str(exc)[:200])

        # --- Save metadata ---
        try:
            meta_path = os.path.join(settings.REPORTS_DIR, f"{session_id}_metadata.json")
            metadata = {
                "session_id": session_id,
                "business_type": business_type,
                "city": city,
                "opportunity_score": round(opportunity_score, 2),
                "recommended_zone": best_zone.name if best_zone else "",
                "pdf_url": pdf_url,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            with open(meta_path, "w") as f:
                json.dump(metadata, f, indent=2)
        except Exception as exc:
            logger.warning("metadata_save_failed", error=str(exc)[:100])

        # --- Update database ---
        try:
            from database import AsyncSessionLocal
            from models.report import ReportModel
            import uuid as _uuid
            from sqlalchemy import select

            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(ReportModel).where(ReportModel.session_id == _uuid.UUID(session_id))
                )
                report = result.scalar_one_or_none()
                if not report:
                    report = ReportModel(session_id=_uuid.UUID(session_id))
                    db.add(report)

                report.opportunity_score = round(opportunity_score, 2)
                report.recommended_zone = best_zone.name if best_zone else ""
                report.pdf_path = pdf_path
                report.pdf_generated_at = datetime.now(timezone.utc) if pdf_path else None
                report.plan_details = plan_details
                report.zones = [z.to_dict() for z in enriched_zones]
                report.seasonal_forecast = seasonal_forecast
                report.land_research = [l.to_dict() for l in land_research_list]
                report.demographics = demographics.to_dict() if demographics else {}
                report.anchor_research = [a.to_dict() for a in (anchors or [])]
                report.events = [e.to_dict() for e in (events or [])]
                report.updated_at = datetime.now(timezone.utc)
                await db.commit()

            # Update session status
            from models.session import SessionModel
            async with AsyncSessionLocal() as db:
                from sqlalchemy import update as sa_update
                await db.execute(
                    sa_update(SessionModel)
                    .where(SessionModel.id == _uuid.UUID(session_id))
                    .values(status="complete", completed_at=datetime.now(timezone.utc))
                )
                await db.commit()
        except Exception as exc:
            logger.error("db_update_failed", error=str(exc)[:200])

        # --- Finalize ---
        await room.post_orchestration_event(
            stage="planner_synthesis_ready",
            content="Business Planner synthesis complete. Full report compiled.",
            from_agent=self.name,
            state="done",
        )

        await room.post_data(
            sender=self.name,
            content=plan_text[:500] + "…" if len(plan_text) > 500 else plan_text,
            data={
                "type": "planner_package",
                "plan_details": plan_details,
                "zones": [z.to_dict() for z in enriched_zones],
                "seasonal_forecast": seasonal_forecast,
                "land_research": [l.to_dict() for l in land_research_list],
                "demographics": demographics.to_dict() if demographics else {},
                "anchor_research": [a.to_dict() for a in (anchors or [])],
                "events": [e.to_dict() for e in (events or [])],
                "market_profile": market_profile.to_dict(),
                "pdf_url": pdf_url,
                "opportunity_score": round(opportunity_score, 2),
                "recommended_zone": best_zone.name if best_zone else "",
                "diagnostics": self.get_diagnostics_dict(),
            },
        )

        await room.post_status("Analysis Complete. Your investor-grade feasibility report is ready.")
