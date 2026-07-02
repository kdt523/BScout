"""
B Scout — Base Agent
Abstract base class for all agents.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, TYPE_CHECKING

from core.logging import get_logger
from schemas.common import LLMDiagnostics
from services.llm_router import LLMRouter, get_llm_router

if TYPE_CHECKING:
    from services.room_manager import Room

logger = get_logger("agents.base")


class BaseAgent(ABC):
    """
    Abstract base for all B Scout agents.
    Provides LLM access, diagnostics recording, and room interaction.
    """

    name: str = "BaseAgent"
    role: str = "Agent"
    REASONING_FRAMEWORK: str = "native"

    def __init__(self, llm_router: LLMRouter | None = None) -> None:
        self.llm_router: LLMRouter = llm_router or get_llm_router()
        self.last_diagnostics: LLMDiagnostics | None = None
        self._call_count: int = 0
        self._total_cost: float = 0.0
        self._logger = get_logger(f"agents.{self.name.lower().replace(' ', '_')}")

    async def call_llm(
        self,
        prompt: str,
        system: str = "",
        max_tokens: int = 2000,
        temperature: float = 0.7,
    ) -> str:
        """
        Call LLM via router, record diagnostics. Never raises.
        Returns empty string on total failure.
        """
        result = await self.llm_router.complete(
            prompt=prompt,
            system=system,
            agent_name=self.name,
            max_tokens=max_tokens,
            temperature=temperature,
        )
        self.last_diagnostics = result.diagnostics
        self._call_count += 1
        self._total_cost += result.diagnostics.cost_usd
        self._logger.debug(
            "llm_call",
            provider=result.diagnostics.provider,
            tokens_out=result.diagnostics.output_tokens,
            cost=result.diagnostics.cost_usd,
            latency=result.diagnostics.latency_sec,
        )
        return result.text

    def get_diagnostics_dict(self) -> dict[str, Any]:
        if not self.last_diagnostics:
            return {}
        return {
            "provider": self.last_diagnostics.provider,
            "model": self.last_diagnostics.model_name,
            "model_code": self.last_diagnostics.model_code,
            "latency_sec": self.last_diagnostics.latency_sec,
            "input_tokens": self.last_diagnostics.input_tokens,
            "output_tokens": self.last_diagnostics.output_tokens,
            "cost_usd": round(self.last_diagnostics.cost_usd, 6),
            "status": self.last_diagnostics.status,
            "framework": self.REASONING_FRAMEWORK,
            "call_count": self._call_count,
            "total_cost_usd": round(self._total_cost, 6),
        }

    @abstractmethod
    async def run(self, room: "Room", context: dict[str, Any]) -> None:
        """Execute agent workflow. Must be implemented by subclasses."""
        ...
