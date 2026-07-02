"""
B Scout — Zone SQLAlchemy Model
"""
from __future__ import annotations

import uuid

from sqlalchemy import Column, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID

from database import Base


class ZoneModel(Base):
    __tablename__ = "zones"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    session_id = Column(UUID(as_uuid=True), nullable=False, index=True)

    name = Column(Text, nullable=False)
    lat = Column(Numeric(10, 7), nullable=True)
    lng = Column(Numeric(10, 7), nullable=True)

    traffic_score = Column(Numeric(4, 2), nullable=True)
    saturation_score = Column(Numeric(4, 2), nullable=True)
    opportunity_score = Column(Numeric(4, 2), nullable=True)
    competitor_count = Column(Integer, nullable=True, default=0)

    traffic_source = Column(Text, nullable=True)
    traffic_confidence = Column(Text, nullable=True)
    competitor_source = Column(Text, nullable=True)
    competitor_confidence = Column(Text, nullable=True)

    description = Column(Text, nullable=True)
    evidence = Column(JSONB, nullable=True)
    competitors = Column(JSONB, nullable=True)
    rank = Column(Integer, nullable=True)

    def __repr__(self) -> str:
        return f"<Zone name={self.name!r} opp={self.opportunity_score}>"
