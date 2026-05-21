"""arXiv search via the public Atom API."""

import asyncio
from typing import Optional

import feedparser
import httpx


ARXIV_API = "http://export.arxiv.org/api/query"


async def search_arxiv(query: str, max_results: int = 5) -> list[dict]:
    """Search arxiv for the query, return list of {title, url, snippet, source}."""
    params = {
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": max_results,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as c:
            r = await c.get(ARXIV_API, params=params)
            r.raise_for_status()
            text = r.text
    except Exception as e:
        return []

    try:
        feed = feedparser.parse(text)
    except Exception:
        return []

    out = []
    for e in feed.entries[:max_results]:
        title = (getattr(e, "title", "") or "").strip().replace("\n", " ")
        summary = (getattr(e, "summary", "") or "").strip().replace("\n", " ")
        link = getattr(e, "id", None) or getattr(e, "link", "")
        authors = ", ".join(a.name for a in getattr(e, "authors", []) if hasattr(a, "name"))
        published = getattr(e, "published", "")
        out.append({
            "source": "arxiv",
            "title": title,
            "url": link,
            "snippet": summary[:1200],
            "authors": authors,
            "published": published,
            "reliability": "high",  # arxiv = peer-precursor academic
        })
    return out
