"""
B Scout — Health Check Router
"""
from __future__ import annotations

from fastapi import APIRouter
from config import settings

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
async def health_check():
    """System health check: DB, Redis, providers."""
    # Check DB
    db_status = "unknown"
    try:
        from database import engine
        async with engine.connect() as conn:
            await conn.execute(__import__("sqlalchemy").text("SELECT 1"))
        db_status = "ok"
    except Exception as exc:
        db_status = f"error: {str(exc)[:50]}"

    # Check Redis
    redis_status = "unknown"
    try:
        from core.events import get_redis
        r = await get_redis()
        if r:
            await r.ping()
            redis_status = "ok"
        else:
            redis_status = "unavailable"
    except Exception as exc:
        redis_status = f"error: {str(exc)[:50]}"

    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "database": db_status,
        "redis": redis_status,
        "providers": {
            "anthropic": settings.has_anthropic,
            "gemini": settings.has_gemini,
            "openai": settings.has_openai,
            "aimlapi": settings.has_aimlapi,
            "featherless": settings.has_featherless,
            "band": settings.has_band,
        },
        "any_llm_available": settings.has_any_llm,
        "brightdata": settings.has_brightdata,
        "mapbox": bool(settings.MAPBOX_ACCESS_TOKEN),
    }
