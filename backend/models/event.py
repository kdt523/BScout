"""
B Scout — Local Event Pydantic model.
"""
from __future__ import annotations
from pydantic import BaseModel


class LocalEvent(BaseModel):
    name: str
    period: str | None = None
    impact: str | None = None
    type: str = "Live Event Research"
