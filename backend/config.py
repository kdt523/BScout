"""
B Scout — Application Configuration
Uses Pydantic Settings for environment-based configuration.
"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file="../.env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # =========================================================================
    # Server
    # =========================================================================
    PORT: int = 8000
    HOST: str = "0.0.0.0"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"
    APP_VERSION: str = "2.0.0"

    # =========================================================================
    # Database
    # =========================================================================
    DATABASE_URL: str = "postgresql+asyncpg://bscout:bscout@localhost:5432/bscout"

    # =========================================================================
    # Redis
    # =========================================================================
    REDIS_URL: str = "redis://localhost:6379/0"

    # =========================================================================
    # AI Providers
    # =========================================================================
    ANTHROPIC_API_KEY: str = ""
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    AIMLAPI_API_KEY: str = ""
    AIMLAPI_MODEL: str = "deepseek-v4-flash"
    AIMLAPI_BASE_URL: str = "https://api.aimlapi.com/v1"

    FEATHERLESS_API_KEY: str = ""
    FEATHERLESS_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
    FEATHERLESS_BASE_URL: str = "https://api.featherless.ai/v1"

    BAND_REST_URL: str = "https://app.band.ai"
    BAND_WS_URL: str = "wss://app.band.ai/api/v1/socket/websocket"

    BAND_ORCHESTRATOR_ID: str = ""
    BAND_ORCHESTRATOR_KEY: str = ""
    BAND_ORCHESTRATOR_HANDLE: str = "Orchestrator"

    BAND_LOCATION_SCOUT_ID: str = ""
    BAND_LOCATION_SCOUT_KEY: str = ""
    BAND_LOCATION_SCOUT_HANDLE: str = "Location Scout"

    BAND_COMPETITOR_ANALYST_ID: str = ""
    BAND_COMPETITOR_ANALYST_KEY: str = ""
    BAND_COMPETITOR_ANALYST_HANDLE: str = "Competitor Analyst"

    BAND_BUSINESS_PLANNER_ID: str = ""
    BAND_BUSINESS_PLANNER_KEY: str = ""
    BAND_BUSINESS_PLANNER_HANDLE: str = "Business Planner"
    # =========================================================================
    # Research / SERP
    # =========================================================================
    BRIGHTDATA_API_KEY: str = ""
    BRIGHTDATA_ZONE_NAME: str = ""
    BRIGHTDATA_CUSTOMER_ID: str = ""
    BRIGHTDATA_ZONE_PASSWORD: str = ""
    BRIGHTDATA_PROXY_HOST: str = "brd.superproxy.io"
    BRIGHTDATA_PROXY_PORT: str = "22225"

    # =========================================================================
    # Maps
    # =========================================================================
    MAPBOX_ACCESS_TOKEN: str = ""
    GOOGLE_MAPS_API_KEY: str = ""

    # =========================================================================
    # Storage
    # =========================================================================
    STATIC_DIR: str = "static"
    REPORTS_DIR: str = "static/reports"

    # =========================================================================
    # CORS
    # =========================================================================
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://localhost:3000,http://localhost:80"

    # =========================================================================
    # Computed helpers
    # =========================================================================
    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def has_anthropic(self) -> bool:
        return bool(self.ANTHROPIC_API_KEY)

    @property
    def has_gemini(self) -> bool:
        return bool(self.GEMINI_API_KEY)

    @property
    def has_openai(self) -> bool:
        return bool(self.OPENAI_API_KEY)

    @property
    def has_aimlapi(self) -> bool:
        return bool(self.AIMLAPI_API_KEY)

    @property
    def has_featherless(self) -> bool:
        return bool(self.FEATHERLESS_API_KEY)

    @property
    def has_band(self) -> bool:
        return bool(self.BAND_ORCHESTRATOR_KEY) and bool(self.BAND_ORCHESTRATOR_ID)

    @property
    def has_brightdata(self) -> bool:
        return bool(self.BRIGHTDATA_API_KEY)

    @property
    def has_any_llm(self) -> bool:
        return any([
            self.has_anthropic,
            self.has_gemini,
            self.has_openai,
            self.has_aimlapi,
            self.has_featherless,
            self.has_band,
        ])

    def ensure_dirs(self) -> None:
        """Create required directories if they don't exist."""
        os.makedirs(self.STATIC_DIR, exist_ok=True)
        os.makedirs(self.REPORTS_DIR, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()


settings = get_settings()
