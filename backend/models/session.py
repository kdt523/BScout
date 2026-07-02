"""
B Scout — Session SQLAlchemy Model
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Enum,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from database import Base


class SessionModel(Base):
    __tablename__ = "sessions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True)
    business_type = Column(Text, nullable=False)
    business_description = Column(Text, nullable=True)
    city = Column(Text, nullable=False)
    country_code = Column(String(2), nullable=True)
    status = Column(
        Enum("pending", "running", "complete", "failed", name="session_status"),
        nullable=False,
        default="pending",
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    completed_at = Column(DateTime(timezone=True), nullable=True)
    market_profile = Column(JSONB, nullable=True)

    def __repr__(self) -> str:
        return f"<Session id={self.id} business_type={self.business_type!r} city={self.city!r} status={self.status}>"
