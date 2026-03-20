"""
StartupLens — Research Service (Tavily Integration).

Orchestrates multi-source research for a startup:
1. Tavily web search (news, funding, team, product, legal)
2. Source validation + SSRF check on all returned URLs
3. Prompt injection sanitization of all crawled content
4. Returns structured SourceCitation list with confidence scores
"""

import asyncio
import logging
from datetime import datetime
from typing import Optional

from tavily import TavilyClient

from config import get_settings
from models.schemas import SourceCitation, SourceType
from security.url_guard import validate_url, SSRFBlockedError
from security.prompt_guard import sanitize_external_content

logger = logging.getLogger("startuplens.research")
settings = get_settings()

# Research query templates — structured to minimize prompt injection surface
_QUERY_TEMPLATES = {
    "team": "{startup} founders CEO leadership team background",
    "funding": "{startup} funding rounds investors valuation raised",
    "product": "{startup} product service technology what they do",
    "market": "{startup} market size competitors industry traction",
    "legal": "{startup} legal issues lawsuits regulatory compliance",
    "news": "{startup} latest news announcements 2024 2025",
}

# Source type confidence weights
_SOURCE_CONFIDENCE = {
    "sec.gov": 95.0,
    "crunchbase.com": 85.0,
    "linkedin.com": 75.0,
    "techcrunch.com": 80.0,
    "bloomberg.com": 85.0,
    "reuters.com": 85.0,
    "forbes.com": 78.0,
}

_DEFAULT_CONFIDENCE = 60.0


def _estimate_confidence(url: str, score: Optional[float]) -> float:
    """
    Estimate source confidence from domain reputation + Tavily relevance score.
    """
    base = _DEFAULT_CONFIDENCE
    for domain, weight in _SOURCE_CONFIDENCE.items():
        if domain in url:
            base = weight
            break

    # Blend with Tavily relevance score if available (0–1 → 0–20 bonus)
    if score is not None:
        base = min(100.0, base + (score * 20))

    return round(base, 1)


def _infer_source_type(url: str) -> SourceType:
    """Map URL domain to a SourceType enum."""
    if "sec.gov" in url:
        return SourceType.SEC_EDGAR
    if "crunchbase.com" in url:
        return SourceType.CRUNCHBASE
    if any(n in url for n in ["techcrunch", "bloomberg", "reuters", "forbes", "wsj"]):
        return SourceType.NEWS
    return SourceType.WEB


class ResearchService:
    """
    Multi-query Tavily research with security controls.

    All returned content passes through:
    - SSRF URL guard (RISK-03)
    - Prompt injection sanitizer (RISK-01)
    """

    def __init__(self):
        if not settings.tavily_api_key:
            logger.warning({"event": "tavily_key_missing", "message": "TAVILY_API_KEY not set — research will be mocked"})
        self._client = TavilyClient(api_key=settings.tavily_api_key) if settings.tavily_api_key else None

    async def research_startup(
        self,
        startup_name: str,
        startup_url: Optional[str] = None,
    ) -> tuple[list[SourceCitation], dict[str, str]]:
        """
        Run parallel research queries for a startup.

        Returns:
            - List of SourceCitation (SSRF-checked + sanitized)
            - Dict of raw section content keyed by section name
        """
        if self._client is None:
            logger.warning({"event": "tavily_mock", "startup": startup_name})
            return self._mock_research(startup_name)

        # Run all query categories in parallel
        tasks = {
            section: asyncio.create_task(
                self._search_category(startup_name, section, template)
            )
            for section, template in _QUERY_TEMPLATES.items()
        }

        results = await asyncio.gather(*tasks.values(), return_exceptions=True)
        section_names = list(tasks.keys())

        all_citations: list[SourceCitation] = []
        section_content: dict[str, str] = {}

        for section, result in zip(section_names, results):
            if isinstance(result, Exception):
                logger.error({
                    "event": "research_query_failed",
                    "section": section,
                    "error": str(result),
                })
                section_content[section] = ""
                continue

            citations, content = result
            all_citations.extend(citations)
            section_content[section] = content

        # Deduplicate citations by URL
        seen_urls: set[str] = set()
        unique_citations = []
        for c in all_citations:
            if c.url not in seen_urls:
                seen_urls.add(c.url)
                unique_citations.append(c)

        logger.info({
            "event": "research_complete",
            "startup": startup_name,
            "total_sources": len(unique_citations),
        })

        return unique_citations, section_content

    async def _search_category(
        self,
        startup_name: str,
        section: str,
        template: str,
    ) -> tuple[list[SourceCitation], str]:
        """Execute a single Tavily search and sanitize results."""
        query = template.format(startup=startup_name)

        try:
            # Run sync Tavily client in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            response = await loop.run_in_executor(
                None,
                lambda: self._client.search(
                    query=query,
                    search_depth=settings.tavily_search_depth,
                    max_results=settings.tavily_max_results,
                    include_answer=True,
                ),
            )
        except Exception as e:
            raise RuntimeError(f"Tavily search failed for '{section}': {e}") from e

        citations: list[SourceCitation] = []
        section_text_parts: list[str] = []

        # Process each result through security pipeline
        for result in response.get("results", []):
            url = result.get("url", "")
            content = result.get("content", "")
            title = result.get("title", "")
            score = result.get("score")

            # RISK-03: SSRF URL validation
            try:
                validate_url(url)
            except SSRFBlockedError as e:
                logger.warning({
                    "event": "ssrf_blocked",
                    "url": url,
                    "reason": str(e),
                })
                continue

            # RISK-01: Sanitize crawled content
            sanitized = sanitize_external_content(content)
            if sanitized.injection_attempts:
                logger.warning({
                    "event": "prompt_injection_detected",
                    "url": url,
                    "patterns": sanitized.injection_attempts,
                })

            citations.append(
                SourceCitation(
                    url=url,
                    title=title,
                    snippet=sanitized.content[:500],
                    source_type=_infer_source_type(url),
                    confidence_score=_estimate_confidence(url, score),
                    retrieved_at=datetime.utcnow(),
                    is_verified=not sanitized.was_modified,
                )
            )
            section_text_parts.append(f"[{title}] {sanitized.content}")

        # Include Tavily's synthesized answer if available
        answer = response.get("answer", "")
        if answer:
            sanitized_answer = sanitize_external_content(answer)
            section_text_parts.insert(0, sanitized_answer.content)

        return citations, "\n\n".join(section_text_parts)

    def _mock_research(
        self, startup_name: str
    ) -> tuple[list[SourceCitation], dict[str, str]]:
        """
        Return mock research data when Tavily API key is not configured.
        Used for local development and testing.
        """
        mock_citations = [
            SourceCitation(
                url=f"https://techcrunch.com/{startup_name.lower().replace(' ', '-')}-funding",
                title=f"{startup_name} raises Series A",
                snippet=f"{startup_name} has raised significant funding to expand its operations.",
                source_type=SourceType.NEWS,
                confidence_score=75.0,
                is_verified=True,
            ),
            SourceCitation(
                url=f"https://crunchbase.com/organization/{startup_name.lower().replace(' ', '-')}",
                title=f"{startup_name} — Crunchbase",
                snippet=f"Company profile for {startup_name} including funding history and team.",
                source_type=SourceType.CRUNCHBASE,
                confidence_score=85.0,
                is_verified=True,
            ),
        ]
        mock_content = {
            section: f"[MOCK DATA] Research data for {startup_name} — {section} section. Configure TAVILY_API_KEY for live data."
            for section in _QUERY_TEMPLATES
        }
        return mock_citations, mock_content
