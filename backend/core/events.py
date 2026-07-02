"""
B Scout — Application Lifecycle Events
Startup and shutdown handlers for DB, Redis, and static dirs.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

import redis.asyncio as aioredis
from fastapi import FastAPI

from config import settings
from core.logging import configure_logging, get_logger

logger = get_logger("events")

# Global Redis client
redis_client: aioredis.Redis | None = None


async def get_redis() -> aioredis.Redis:
    """Return the global Redis client."""
    global redis_client
    if redis_client is None:
        redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return redis_client


@asynccontextmanager
async def lifespan(app: FastAPI):
    """FastAPI lifespan handler: setup on startup, teardown on shutdown."""
    # --- Startup ---
    configure_logging(debug=settings.DEBUG)
    logger.info("bscout_starting", version=settings.APP_VERSION, debug=settings.DEBUG)

    settings.ensure_dirs()

    # Initialize database
    try:
        from database import init_db
        await init_db()
        logger.info("database_initialized")
    except Exception as exc:
        logger.warning("database_init_failed", error=str(exc))

    # Initialize Redis
    global redis_client
    try:
        redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
        await redis_client.ping()
        logger.info("redis_connected", url=settings.REDIS_URL)
    except Exception as exc:
        logger.warning("redis_unavailable", error=str(exc))
        redis_client = None

    logger.info(
        "bscout_ready",
        providers={
            "anthropic": settings.has_anthropic,
            "gemini": settings.has_gemini,
            "openai": settings.has_openai,
            "aimlapi": settings.has_aimlapi,
            "featherless": settings.has_featherless,
            "band": settings.has_band,
        },
    )

    # Launch Band Agents
    from core.band_manager import start_band_agents, stop_band_agents
    await start_band_agents()

    yield

    # --- Shutdown ---
    logger.info("bscout_shutting_down")
    try:
        from database import close_db
        await close_db()
    except Exception:
        pass

    try:
        await stop_band_agents()
    except Exception:
        pass

    if redis_client:
        await redis_client.close()
    logger.info("bscout_stopped")
