"""Google News RSS fallback for latest news when Gemini Search Grounding is unavailable."""

import logging
import xml.etree.ElementTree as ET
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError

logger = logging.getLogger("agrisaathi.news")


async def fetch_google_news_rss(
    *,
    query: str,
    region: str = "Uttar Pradesh, India",
    timeout_seconds: float = 8.0,
    limit: int = 5,
) -> dict[str, Any]:
    """Fetch recent news headlines and links from Google News RSS (no API key required)."""
    search_query = f"{query} {region}".strip() if region and region.lower() not in query.lower() else query
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in search_query)
    hl = "hi" if has_devanagari else "en-IN"
    ceid = "IN:hi" if has_devanagari else "IN:en"

    try:
        async with httpx.AsyncClient(timeout=timeout_seconds, follow_redirects=True) as client:
            resp = await client.get(
                "https://news.google.com/rss/search",
                params={"q": search_query, "hl": hl, "gl": "IN", "ceid": ceid},
            )
            resp.raise_for_status()
            xml_text = resp.text
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Google News RSS fetch failed (%s)", type(exc).__name__)
        raise ExternalServiceError("News search is temporarily unavailable.") from exc

    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        logger.warning("Google News RSS parse failed")
        raise ExternalServiceError("News search returned an invalid feed.") from exc

    items = root.findall("./channel/item")[:limit]
    headlines: list[str] = []
    sources: list[dict[str, str]] = []
    for item in items:
        title = (item.findtext("title") or "").strip()
        pub_date = (item.findtext("pubDate") or "").strip()
        link = (item.findtext("link") or "").strip()
        if not title:
            continue
        headlines.append(f"- {title}" + (f" ({pub_date})" if pub_date else ""))
        if link:
            sources.append({"name": title[:80], "url": link, "date": pub_date})

    if not headlines:
        return {
            "summary": f"No recent news articles were found for '{query}'.",
            "sources": [],
        }

    return {
        "summary": "Recent news headlines:\n" + "\n".join(headlines),
        "sources": sources,
    }
