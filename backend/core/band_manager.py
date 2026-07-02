"""
Band SDK Manager
Launches and manages the background Band Agents.
"""
from __future__ import annotations

import asyncio
from typing import Any

from config import settings
from core.logging import get_logger

logger = get_logger("core.band_manager")

_agent_tasks: list[asyncio.Task[Any]] = []

async def start_band_agents() -> None:
    """Launch the 4 Band Agents using the Thenvoi SDK."""
    if not settings.has_band:
        logger.info("band_agents_skipped", reason="missing_credentials")
        return

    try:
        from thenvoi import Agent
        from agents.band_adapter import BScoutThenvoiAdapter
        from agents.orchestrator import OrchestratorAgent
        from agents.location_scout import LocationScoutAgent
        from agents.competitor_analyst import CompetitorAnalystAgent
        from agents.business_planner import BusinessPlannerAgent
        
        agents_to_launch = [
            (OrchestratorAgent(), settings.BAND_ORCHESTRATOR_ID, settings.BAND_ORCHESTRATOR_KEY),
            (LocationScoutAgent(), settings.BAND_LOCATION_SCOUT_ID, settings.BAND_LOCATION_SCOUT_KEY),
            (CompetitorAnalystAgent(), settings.BAND_COMPETITOR_ANALYST_ID, settings.BAND_COMPETITOR_ANALYST_KEY),
            (BusinessPlannerAgent(), settings.BAND_BUSINESS_PLANNER_ID, settings.BAND_BUSINESS_PLANNER_KEY),
        ]

        for base_agent, agent_id, api_key in agents_to_launch:
            if not agent_id or not api_key:
                continue
                
            adapter = BScoutThenvoiAdapter(base_agent, agent_id)
            
            # Create Thenvoi Agent
            thenvoi_agent = Agent.create(
                adapter=adapter,
                agent_id=agent_id,
                api_key=api_key,
                ws_url=settings.BAND_WS_URL,
                rest_url=settings.BAND_REST_URL,
            )
            
            # Start running in background
            task = asyncio.create_task(thenvoi_agent.run())
            _agent_tasks.append(task)
            logger.info("band_agent_started", agent=base_agent.name, agent_id=agent_id)
            
    except ImportError as e:
        logger.error("band_sdk_missing", error=str(e))
    except Exception as e:
        logger.error("band_agent_launch_failed", error=str(e))


async def stop_band_agents() -> None:
    """Cancel background agent tasks."""
    for task in _agent_tasks:
        task.cancel()
    if _agent_tasks:
        await asyncio.gather(*_agent_tasks, return_exceptions=True)
        _agent_tasks.clear()
        logger.info("band_agents_stopped")
