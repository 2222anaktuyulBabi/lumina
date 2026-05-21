"""DuckDuckGo HTML search — no API key required."""

import re
from typing import Optional
from urllib.parse import quote_plus, parse_qs, urlparse

import httpx
from bs4 import BeautifulSoup


DDG_HTML = "https://html.duckduckgo.com/html/"

UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36"
)


async def search_duckduckgo(query: str, max_results: int = 5) -> list[dict]:
    """Scrape DDG HTML for results. Returns [{title, url, snippet, source}]."""
    try:
        async with httpx.AsyncClient(
            timeout=20.0,
            follow_redirects=True,
            headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"},
        ) as c:
            r = await c.post(DDG_HTML, data={"q": query, "kl": "us-en"})
            r.raise_for_status()
            html = r.text
    except Exception:
        return []

    soup = BeautifulSoup(html, "html.parser")
    out = []

    for res in soup.select(".result")[:max_results * 2]:
        a = res.select_one("a.result__a")
        snippet_el = res.select_one(".result__snippet")
        if not a:
            continue
        href = a.get("href", "")
        # DDG wraps URLs as redirects; unwrap them
        url = _unwrap_ddg(href)
        title = a.get_text(strip=True)
        snippet = snippet_el.get_text(strip=True) if snippet_el else ""
        if not url or not title:
            continue
        out.append({
            "source": "web",
            "title": title,
            "url": url,
            "snippet": snippet[:800],
            "reliability": _reliability_from_domain(url),
        })
        if len(out) >= max_results:
            break
    return out


def _unwrap_ddg(href: str) -> Optional[str]:
    """DDG result URLs look like //duckduckgo.com/l/?uddg=https%3A%2F%2F..."""
    if not href:
        return None
    if href.startswith("//"):
        href = "https:" + href
    if "duckduckgo.com/l/" in href or "duckduckgo.com/y.js" in href:
        try:
            qs = parse_qs(urlparse(href).query)
            real = qs.get("uddg", [None])[0]
            if real:
                return real
        except Exception:
            pass
    return href


def _reliability_from_domain(url: str) -> str:
    """Crude domain-based reliability heuristic."""
    if not url:
        return "unknown"
    host = urlparse(url).netloc.lower()
    high = (
        "nature.com", "science.org", "nih.gov", "ncbi.nlm.nih.gov",
        "arxiv.org", "acm.org", "ieee.org", ".edu", ".gov",
        "wikipedia.org", "scholar.google",
    )
    medium = (
        "techcrunch.com", "wired.com", "theverge.com", "arstechnica.com",
        "ft.com", "economist.com", "reuters.com", "apnews.com",
        "bbc.com", "nytimes.com", "wsj.com",
    )
    for d in high:
        if d in host:
            return "high"
    for d in medium:
        if d in host:
            return "medium"
    return "low"
