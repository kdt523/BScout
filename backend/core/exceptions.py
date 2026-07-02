"""
B Scout — Custom Exception Hierarchy
"""
from __future__ import annotations

from fastapi import HTTPException


class BScoutError(Exception):
    """Base exception for all B Scout errors."""
    def __init__(self, message: str, code: str = "BSCOUT_ERROR"):
        self.message = message
        self.code = code
        super().__init__(message)


class AgentError(BScoutError):
    """Raised when an agent encounters a fatal error."""
    def __init__(self, agent_name: str, message: str):
        self.agent_name = agent_name
        super().__init__(f"[{agent_name}] {message}", code="AGENT_ERROR")


class ResearchError(BScoutError):
    """Raised when a research module fails."""
    def __init__(self, research_type: str, message: str):
        self.research_type = research_type
        super().__init__(f"[Research:{research_type}] {message}", code="RESEARCH_ERROR")


class LLMError(BScoutError):
    """Raised when all LLM providers fail."""
    def __init__(self, message: str = "All LLM providers failed"):
        super().__init__(message, code="LLM_ERROR")


class DatabaseError(BScoutError):
    """Raised on database operation failures."""
    def __init__(self, operation: str, message: str):
        super().__init__(f"[DB:{operation}] {message}", code="DB_ERROR")


class RoomNotFoundError(BScoutError):
    """Raised when a room does not exist."""
    def __init__(self, room_id: str):
        super().__init__(f"Room '{room_id}' not found", code="ROOM_NOT_FOUND")


class SessionNotFoundError(BScoutError):
    """Raised when a session does not exist."""
    def __init__(self, session_id: str):
        super().__init__(f"Session '{session_id}' not found", code="SESSION_NOT_FOUND")


class PDFGenerationError(BScoutError):
    """Raised when PDF generation fails."""
    def __init__(self, message: str):
        super().__init__(f"PDF generation failed: {message}", code="PDF_ERROR")


# ---------------------------------------------------------------------------
# HTTP exception helpers
# ---------------------------------------------------------------------------
def raise_404(detail: str) -> None:
    raise HTTPException(status_code=404, detail=detail)


def raise_422(detail: str) -> None:
    raise HTTPException(status_code=422, detail=detail)


def raise_500(detail: str) -> None:
    raise HTTPException(status_code=500, detail=detail)
