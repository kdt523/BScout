"""
B Scout — Config Router
"""
from __future__ import annotations

from fastapi import APIRouter
from config import settings

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("/mapbox")
async def get_mapbox_config():
    """Return Mapbox access token for frontend."""
    return {"accessToken": settings.MAPBOX_ACCESS_TOKEN}


@router.get("/providers")
async def get_provider_config():
    """Return configured provider info (no secrets)."""
    return {
        "providers": {
            "anthropic": settings.has_anthropic,
            "gemini": settings.has_gemini,
            "openai": settings.has_openai,
            "aimlapi": settings.has_aimlapi,
            "featherless": settings.has_featherless,
            "band": settings.has_band,
        },
        "brightdata": settings.has_brightdata,
        "mapbox": bool(settings.MAPBOX_ACCESS_TOKEN),
    }
