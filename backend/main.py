"""
B Scout — FastAPI Application Entry Point
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from config import settings
from core.events import lifespan
from core.middleware import CorrelationIDMiddleware, setup_cors

# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------
app = FastAPI(
    title="B Scout API",
    description="Multi-Agent Business Expansion Intelligence Platform",
    version=settings.APP_VERSION,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------
setup_cors(app, settings.allowed_origins_list)
app.add_middleware(CorrelationIDMiddleware)
app.add_middleware(GZipMiddleware, minimum_size=1000)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------
from api.rooms import router as rooms_router
from api.reports import router as reports_router
from api.config import router as config_router
from api.health import router as health_router

app.include_router(rooms_router)
app.include_router(reports_router)
app.include_router(config_router)
app.include_router(health_router)

# ---------------------------------------------------------------------------
# Static files (PDFs)
# ---------------------------------------------------------------------------
os.makedirs(settings.STATIC_DIR, exist_ok=True)
os.makedirs(settings.REPORTS_DIR, exist_ok=True)

app.mount(
    "/static",
    StaticFiles(directory=settings.STATIC_DIR),
    name="static",
)


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------
@app.get("/")
async def root():
    return {
        "name": "B Scout API",
        "version": settings.APP_VERSION,
        "status": "operational",
        "docs": "/api/docs",
    }
