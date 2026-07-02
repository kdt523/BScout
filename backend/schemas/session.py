"""
B Scout — Session API Schemas (Pydantic v2)
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class SessionCreateRequest(BaseModel):
    business_type: str = Field(..., min_length=1, max_length=200)
    city: str = Field(..., min_length=1, max_length=200)
    business_description: str | None = None
    room_id: str | None = None
    user_locale: str | None = None
    user_country: str | None = None


class SessionResponse(BaseModel):
    room_id: str
    session_id: str
    status: str
    message: str
    stream_url: str


class SessionStatusResponse(BaseModel):
    session_id: str
    status: str
    business_type: str
    city: str
    created_at: datetime
    completed_at: datetime | None = None
    market_profile: dict[str, Any] | None = None
