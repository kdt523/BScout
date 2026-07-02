"""
B Scout — LangChain Reasoner
Internal reasoning engine for the Competitor Analyst agent.
Uses LangChain LCEL: ChatPromptTemplate | ChatOpenAI | StrOutputParser
"""
from __future__ import annotations

import asyncio
import time
from typing import Any

from config import settings
from core.logging import get_logger

logger = get_logger("langchain_reasoner")


class LangChainReasoner:
    """
    LCEL-based reasoning chain for the Competitor Analyst.
    Provider priority: AIMLAPI → Featherless → OpenAI
    """

    FRAMEWORK = "LangChain"

    def _build_chain(self):
        """Build and return the LCEL chain with the best available provider."""
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate
        from langchain_openai import ChatOpenAI

        prompt = ChatPromptTemplate.from_messages([
            ("system", "{system_instruction}"),
            ("human", "{user_prompt}"),
        ])

        # Provider selection order
        if settings.AIMLAPI_API_KEY:
            llm = ChatOpenAI(
                model=settings.AIMLAPI_MODEL,
                api_key=settings.AIMLAPI_API_KEY,
                base_url=settings.AIMLAPI_BASE_URL,
                temperature=0.7,
                timeout=25.0,
                max_tokens=2000,
            )
            provider = "aimlapi"
            model = settings.AIMLAPI_MODEL
        elif settings.FEATHERLESS_API_KEY:
            llm = ChatOpenAI(
                model=settings.FEATHERLESS_MODEL,
                api_key=settings.FEATHERLESS_API_KEY,
                base_url=settings.FEATHERLESS_BASE_URL,
                temperature=0.7,
                timeout=25.0,
                max_tokens=2000,
            )
            provider = "featherless"
            model = settings.FEATHERLESS_MODEL
        elif settings.OPENAI_API_KEY:
            llm = ChatOpenAI(
                model="gpt-4o-mini",
                api_key=settings.OPENAI_API_KEY,
                temperature=0.7,
                timeout=25.0,
                max_tokens=2000,
            )
            provider = "openai"
            model = "gpt-4o-mini"
        else:
            return None, "none", "none"

        chain = prompt | llm | StrOutputParser()
        return chain, provider, model

    async def run(
        self,
        user_prompt: str,
        system_instruction: str,
    ) -> tuple[str, dict[str, Any]]:
        """
        Invoke the LangChain LCEL chain.
        Returns (text, diagnostics_dict).
        """
        t0 = time.perf_counter()
        try:
            chain, provider, model = self._build_chain()
            if chain is None:
                return "", self._fallback_diagnostics("no_provider")

            text = await chain.ainvoke({
                "system_instruction": system_instruction,
                "user_prompt": user_prompt,
            })
            elapsed = time.perf_counter() - t0

            diagnostics = {
                "framework": self.FRAMEWORK,
                "provider": provider,
                "model": model,
                "latency_sec": round(elapsed, 3),
                "status": "ok",
            }
            logger.info(
                "langchain_complete",
                provider=provider,
                model=model,
                latency=round(elapsed, 3),
            )
            return text, diagnostics

        except Exception as exc:
            elapsed = time.perf_counter() - t0
            logger.warning("langchain_failed", error=str(exc)[:200], latency=round(elapsed, 3))
            return "", self._fallback_diagnostics(f"error: {str(exc)[:100]}")

    def _fallback_diagnostics(self, status: str) -> dict[str, Any]:
        return {
            "framework": self.FRAMEWORK,
            "provider": "none",
            "model": "none",
            "latency_sec": 0.0,
            "status": status,
        }
