"""
B Scout — Report SQLAlchemy Model
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID

from database import Base


class ReportModel(Base):
    __tablename__ = "reports"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    session_id = Column(UUID(as_uuid=True), nullable=False, unique=True, index=True)

    opportunity_score = Column(Numeric(4, 2), nullable=True)
    recommended_zone = Column(Text, nullable=True)

    pdf_path = Column(Text, nullable=True)
    pdf_generated_at = Column(DateTime(timezone=True), nullable=True)

    plan_details = Column(JSONB, nullable=True)
    zones = Column(JSONB, nullable=True)
    seasonal_forecast = Column(JSONB, nullable=True)
    land_research = Column(JSONB, nullable=True)
    demographics = Column(JSONB, nullable=True)
    anchor_research = Column(JSONB, nullable=True)
    events = Column(JSONB, nullable=True)
    strategy_research = Column(JSONB, nullable=True)
    diagnostics = Column(JSONB, nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self) -> str:
        return f"<Report session={self.session_id} score={self.opportunity_score}>"
