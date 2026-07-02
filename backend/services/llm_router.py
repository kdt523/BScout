"""
B Scout — LLM Router Service
Production-grade multi-provider LLM router with automatic fallback,
cost tracking, latency tracking, and health checking.

Provider chain (default):
  1. Anthropic (claude-sonnet-4-5)
  2. Google Gemini (gemini-2.5-flash)
  3. OpenAI (gpt-4o-mini)
  4. AI/ML API (deepseek-v4-flash)
  5. Featherless AI (Qwen/Qwen2.5-7B-Instruct)
  6. Band AI (band agent)

Agent-specific routing overrides are applied before fallback.
"""
from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from config import settings
from core.logging import get_logger
from schemas.common import LLMDiagnostics, LLMResult

logger = get_logger("llm_router")

# ---------------------------------------------------------------------------
# Cost table (per million tokens: [input, output])
# ---------------------------------------------------------------------------
COST_TABLE: dict[str, tuple[float, float]] = {
    "claude-sonnet-4-5": (3.00, 15.00),
    "claude-3-5-sonnet-20241022": (3.00, 15.00),
    "claude-sonnet-4-6": (3.00, 15.00),
    "gemini-2.5-flash": (0.075, 0.30),
    "gemini-2.0-flash": (0.075, 0.30),
    "gpt-4o-mini": (0.15, 0.60),
    "deepseek-v4-flash": (0.14, 0.28),
    "deepseek-chat": (0.14, 0.28),
    "Qwen/Qwen2.5-7B-Instruct": (0.0, 0.0),
    "Qwen/Qwen3-8B": (0.0, 0.0),
}


def _calc_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    rate = COST_TABLE.get(model, (0.002, 0.002))
    return (input_tokens * rate[0] + output_tokens * rate[1]) / 1_000_000


# ---------------------------------------------------------------------------
# Agent → provider routing table
# ---------------------------------------------------------------------------
AGENT_ROUTING: dict[str, list[str]] = {
    "Orchestrator": ["anthropic", "gemini", "openai", "aimlapi", "featherless", "band"],
    "Location Scout": ["gemini", "featherless", "anthropic", "openai", "aimlapi", "band"],
    "Competitor Analyst": ["aimlapi", "featherless", "openai", "gemini", "anthropic", "band"],
    "Business Planner": ["anthropic", "gemini", "openai", "aimlapi", "featherless", "band"],
}
DEFAULT_ROUTING = ["anthropic", "gemini", "openai", "aimlapi", "featherless", "band"]


# ---------------------------------------------------------------------------
# Base provider
# ---------------------------------------------------------------------------
class LLMProvider(ABC):
    provider_id: str
    model_code: str
    model_name: str

    @property
    def is_available(self) -> bool:
        return False

    @abstractmethod
    async def complete(
        self,
        prompt: str,
        system: str,
        max_tokens: int,
        temperature: float,
    ) -> LLMResult:
        ...


# ---------------------------------------------------------------------------
# Anthropic Provider
# ---------------------------------------------------------------------------
class AnthropicProvider(LLMProvider):
    provider_id = "anthropic"
    model_code = "claude-sonnet-4-5"
    model_name = "Claude Sonnet 4.5"

    @property
    def is_available(self) -> bool:
        return bool(settings.ANTHROPIC_API_KEY)

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        import anthropic
        t0 = time.perf_counter()
        client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
        try:
            kwargs: dict[str, Any] = {
                "model": self.model_code,
                "max_tokens": max_tokens,
                "messages": [{"role": "user", "content": prompt}],
            }
            if system:
                kwargs["system"] = system
            resp = await client.messages.create(**kwargs)
            elapsed = time.perf_counter() - t0
            text = resp.content[0].text if resp.content else ""
            in_tok = resp.usage.input_tokens if resp.usage else 0
            out_tok = resp.usage.output_tokens if resp.usage else 0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=_calc_cost(self.model_code, in_tok, out_tok),
                    status="ok",
                ),
            )
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            logger.warning("anthropic_failed", error=str(exc)[:200])
            raise
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# Gemini Provider
# ---------------------------------------------------------------------------
class GeminiProvider(LLMProvider):
    provider_id = "gemini"
    model_code = "gemini-2.5-flash"
    model_name = "Gemini 2.5 Flash"

    @property
    def is_available(self) -> bool:
        return bool(settings.GEMINI_API_KEY)

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        import google.generativeai as genai
        t0 = time.perf_counter()
        try:
            def _sync_call():
                genai.configure(api_key=settings.GEMINI_API_KEY)
                cfg = genai.types.GenerationConfig(
                    max_output_tokens=max_tokens,
                    temperature=temperature,
                )
                model = genai.GenerativeModel(
                    model_name=self.model_code,
                    system_instruction=system or None,
                    generation_config=cfg,
                )
                return model.generate_content(prompt)

            resp = await asyncio.to_thread(_sync_call)
            elapsed = time.perf_counter() - t0
            text = resp.text if hasattr(resp, "text") else ""
            in_tok = getattr(resp.usage_metadata, "prompt_token_count", 0) if hasattr(resp, "usage_metadata") else 0
            out_tok = getattr(resp.usage_metadata, "candidates_token_count", 0) if hasattr(resp, "usage_metadata") else 0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=_calc_cost(self.model_code, in_tok, out_tok),
                    status="ok",
                ),
            )
        except Exception as exc:
            logger.warning("gemini_failed", error=str(exc)[:200])
            raise


# ---------------------------------------------------------------------------
# OpenAI Provider
# ---------------------------------------------------------------------------
class OpenAIProvider(LLMProvider):
    provider_id = "openai"
    model_code = "gpt-4o-mini"
    model_name = "GPT-4o Mini"

    @property
    def is_available(self) -> bool:
        return bool(settings.OPENAI_API_KEY)

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        from openai import AsyncOpenAI
        t0 = time.perf_counter()
        client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            resp = await client.chat.completions.create(
                model=self.model_code,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            elapsed = time.perf_counter() - t0
            text = resp.choices[0].message.content or ""
            in_tok = resp.usage.prompt_tokens if resp.usage else 0
            out_tok = resp.usage.completion_tokens if resp.usage else 0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=_calc_cost(self.model_code, in_tok, out_tok),
                    status="ok",
                ),
            )
        except Exception as exc:
            logger.warning("openai_failed", error=str(exc)[:200])
            raise
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# AI/ML API Provider (DeepSeek via OpenAI-compatible)
# ---------------------------------------------------------------------------
class AIMLAPIProvider(LLMProvider):
    provider_id = "aimlapi"
    model_name = "DeepSeek V4 Flash"

    @property
    def model_code(self) -> str:  # type: ignore[override]
        return settings.AIMLAPI_MODEL

    @property
    def is_available(self) -> bool:
        return bool(settings.AIMLAPI_API_KEY)

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        from openai import AsyncOpenAI
        t0 = time.perf_counter()
        client = AsyncOpenAI(
            api_key=settings.AIMLAPI_API_KEY,
            base_url=settings.AIMLAPI_BASE_URL,
            timeout=15.0,
        )
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            resp = await client.chat.completions.create(
                model=self.model_code,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            elapsed = time.perf_counter() - t0
            text = resp.choices[0].message.content or ""
            in_tok = resp.usage.prompt_tokens if resp.usage else 0
            out_tok = resp.usage.completion_tokens if resp.usage else 0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=_calc_cost(self.model_code, in_tok, out_tok),
                    status="ok",
                ),
            )
        except Exception as exc:
            logger.warning("aimlapi_failed", error=str(exc)[:200])
            raise
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# Featherless AI Provider (Qwen via OpenAI-compatible)
# ---------------------------------------------------------------------------
class FeatherlessProvider(LLMProvider):
    provider_id = "featherless"
    model_name = "Qwen 2.5 7B Instruct"

    @property
    def model_code(self) -> str:  # type: ignore[override]
        return settings.FEATHERLESS_MODEL

    @property
    def is_available(self) -> bool:
        return bool(settings.FEATHERLESS_API_KEY)

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        from openai import AsyncOpenAI
        t0 = time.perf_counter()
        client = AsyncOpenAI(
            api_key=settings.FEATHERLESS_API_KEY,
            base_url=settings.FEATHERLESS_BASE_URL,
            timeout=15.0,
        )
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})
            resp = await client.chat.completions.create(
                model=self.model_code,
                messages=messages,
                max_tokens=min(max_tokens, 4096),
                temperature=temperature,
            )
            elapsed = time.perf_counter() - t0
            text = resp.choices[0].message.content or ""
            in_tok = resp.usage.prompt_tokens if resp.usage else 0
            out_tok = resp.usage.completion_tokens if resp.usage else 0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=in_tok,
                    output_tokens=out_tok,
                    cost_usd=0.0,
                    status="ok",
                ),
            )
        except Exception as exc:
            logger.warning("featherless_failed", error=str(exc)[:200])
            raise
        finally:
            await client.close()


# ---------------------------------------------------------------------------
# Band AI Provider
# ---------------------------------------------------------------------------
class BandProvider(LLMProvider):
    provider_id = "band"
    model_code = "band-agent"
    model_name = "Band AI Agent"

    @property
    def is_available(self) -> bool:
        return bool(getattr(settings, "BAND_API_KEY", "")) and bool(getattr(settings, "BAND_AGENT_ID", ""))

    async def complete(self, prompt: str, system: str, max_tokens: int, temperature: float) -> LLMResult:
        import httpx
        t0 = time.perf_counter()
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{settings.BAND_BASE_URL}/agents/{settings.BAND_AGENT_ID}/chat",
                    headers={
                        "Authorization": f"Bearer {settings.BAND_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={"message": full_prompt, "max_tokens": max_tokens},
                )
                resp.raise_for_status()
                data = resp.json()
                text = data.get("response") or data.get("text") or data.get("content") or ""
            elapsed = time.perf_counter() - t0
            return LLMResult(
                text=text,
                diagnostics=LLMDiagnostics(
                    provider=self.provider_id,
                    model_name=self.model_name,
                    model_code=self.model_code,
                    latency_sec=round(elapsed, 3),
                    input_tokens=0,
                    output_tokens=0,
                    cost_usd=0.0,
                    status="ok",
                ),
            )
        except Exception as exc:
            logger.warning("band_failed", error=str(exc)[:200])
            raise


# ---------------------------------------------------------------------------
# LLM Router
# ---------------------------------------------------------------------------
class LLMRouter:
    """
    Routes LLM calls to the best available provider with automatic fallback.
    Never raises to the caller — returns empty string on total failure.
    """

    def __init__(self) -> None:
        self._providers: dict[str, LLMProvider] = {
            "anthropic": AnthropicProvider(),
            "gemini": GeminiProvider(),
            "openai": OpenAIProvider(),
            "aimlapi": AIMLAPIProvider(),
            "featherless": FeatherlessProvider(),
            "band": BandProvider(),
        }

    def _get_chain(self, agent_name: str) -> list[LLMProvider]:
        order = AGENT_ROUTING.get(agent_name, DEFAULT_ROUTING)
        return [self._providers[pid] for pid in order if pid in self._providers]

    async def complete(
        self,
        prompt: str,
        system: str = "",
        agent_name: str = "",
        max_tokens: int = 2000,
        temperature: float = 0.7,
    ) -> LLMResult:
        """Try providers in order. Return empty LLMResult if all fail."""
        chain = self._get_chain(agent_name)
        last_error = ""

        for provider in chain:
            if not provider.is_available:
                logger.debug("provider_skipped", provider=provider.provider_id, reason="no_key")
                continue
            try:
                result = await provider.complete(prompt, system, max_tokens, temperature)
                logger.info(
                    "llm_success",
                    agent=agent_name,
                    provider=provider.provider_id,
                    model=provider.model_code,
                    tokens_out=result.diagnostics.output_tokens,
                    cost=result.diagnostics.cost_usd,
                    latency=result.diagnostics.latency_sec,
                )
                return result
            except Exception as exc:
                last_error = str(exc)[:200]
                logger.warning(
                    "llm_provider_failed",
                    agent=agent_name,
                    provider=provider.provider_id,
                    error=last_error,
                )
                continue

        logger.error("all_llm_providers_failed", agent=agent_name, last_error=last_error)
        return LLMResult(
            text="",
            diagnostics=LLMDiagnostics(
                provider="none",
                model_name="none",
                model_code="none",
                status=f"all_failed: {last_error}",
            ),
        )

    def available_providers(self) -> dict[str, bool]:
        return {pid: p.is_available for pid, p in self._providers.items()}


# ---------------------------------------------------------------------------
# Global singleton
# ---------------------------------------------------------------------------
_router: LLMRouter | None = None


def get_llm_router() -> LLMRouter:
    global _router
    if _router is None:
        _router = LLMRouter()
    return _router
