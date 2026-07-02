"""
B Scout — SERP Client
Web search with BrightData Web Unlocker → DuckDuckGo fallback.
"""
from __future__ import annotations

import asyncio
import time
from typing import TYPE_CHECKING, Any

import httpx
from bs4 import BeautifulSoup

from config import settings
from core.logging import get_logger
from services.research.base import SearchResult

if TYPE_CHECKING:
    from services.market_profile import MarketProfile

logger = get_logger("serp_client")

# User agents for web requests
_USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
_BSCOUT_UA = "BScout/2.0 Research/1.0"


class SERPClient:
    """
    Multi-strategy SERP client.
    1. BrightData Web Unlocker API (if configured)
    2. Direct DuckDuckGo HTML POST (free fallback)
    Returns structured SearchResult list. Never raises.
    """

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout
        self._http_client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is None or self._http_client.is_closed:
            self._http_client = httpx.AsyncClient(
                timeout=self.timeout,
                headers={"User-Agent": _USER_AGENT},
                follow_redirects=True,
            )
        return self._http_client

    async def close(self) -> None:
        if self._http_client and not self._http_client.is_closed:
            await self._http_client.aclose()

    # -------------------------------------------------------------------------
    # Public API
    # -------------------------------------------------------------------------
    async def search(self, query: str, market_profile: Any = None) -> list[SearchResult]:
        """Search with BrightData first, then DuckDuckGo."""
        t0 = time.perf_counter()

        if settings.has_brightdata:
            try:
                results = await self._brightdata_search(query)
                if results:
                    elapsed = int((time.perf_counter() - t0) * 1000)
                    logger.debug("serp_brightdata", query=query[:60], count=len(results), ms=elapsed)
                    return results
            except Exception as exc:
                logger.warning("brightdata_serp_failed", error=str(exc)[:100])

        try:
            results = await self._duckduckgo_search(query)
            elapsed = int((time.perf_counter() - t0) * 1000)
            logger.debug("serp_ddg", query=query[:60], count=len(results), ms=elapsed)
            return results
        except Exception as exc:
            logger.warning("ddg_serp_failed", error=str(exc)[:100])
            return []

    async def multi_search(self, queries: list[str], market_profile: Any = None) -> list[SearchResult]:
        """Run multiple searches concurrently."""
        tasks = [self.search(q, market_profile) for q in queries]
        results_list = await asyncio.gather(*tasks, return_exceptions=True)
        all_results: list[SearchResult] = []
        for i, res in enumerate(results_list):
            if isinstance(res, Exception):
                logger.warning("multi_search_error", query=queries[i][:60], error=str(res)[:100])
            elif isinstance(res, list):
                all_results.extend(res)
        return all_results

    # -------------------------------------------------------------------------
    # BrightData
    # -------------------------------------------------------------------------
    async def _brightdata_search(self, query: str) -> list[SearchResult]:
        client = await self._get_client()
        payload = {
            "zone": settings.BRIGHTDATA_ZONE_NAME,
            "url": f"https://www.google.com/search?q={query}&num=10",
            "format": "raw",
        }
        headers = {
            "Authorization": f"Bearer {settings.BRIGHTDATA_API_KEY}",
            "Content-Type": "application/json",
        }
        resp = await client.post(
            "https://api.brightdata.com/request",
            json=payload,
            headers=headers,
        )
        resp.raise_for_status()
        return self._parse_google_html(resp.text, query, "brightdata")

    def _parse_google_html(self, html: str, query: str, source: str) -> list[SearchResult]:
        soup = BeautifulSoup(html, "lxml")
        results = []
        for div in soup.select("div.g, div[data-sokoban-container]")[:8]:
            title_el = div.select_one("h3")
            snippet_el = div.select_one("div.VwiC3b, span.st, div[data-sncf]")
            link_el = div.select_one("a[href]")
            title = title_el.get_text(strip=True) if title_el else ""
            snippet = snippet_el.get_text(strip=True) if snippet_el else ""
            url = link_el["href"] if link_el else ""
            if title:
                results.append(SearchResult(
                    title=title, snippet=snippet, url=str(url),
                    search_query=query, source=source,  # type: ignore[arg-type]
                ))
        return results

    # -------------------------------------------------------------------------
    # DuckDuckGo HTML
    # -------------------------------------------------------------------------
    async def _duckduckgo_search(self, query: str) -> list[SearchResult]:
        import asyncio
        from duckduckgo_search import DDGS

        results = []
        try:
            def _sync_search():
                return list(DDGS().text(query, max_results=8))

            ddg_results = await asyncio.wait_for(asyncio.to_thread(_sync_search), timeout=10.0)
            for r in ddg_results:
                results.append(SearchResult(
                    title=r.get("title", ""),
                    snippet=r.get("body", ""),
                    url=r.get("href", ""),
                    search_query=query,
                    source="duckduckgo_search",
                ))
        except Exception as exc:
            logger.warning("ddg_search_failed", error=str(exc))
        return results
