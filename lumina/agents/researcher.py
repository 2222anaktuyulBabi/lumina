"""Agent 2: Researcher — search arxiv + web per sub-question."""

import asyncio
from typing import Optional

from lumina.client import MiMoClient
from lumina.lang import lang_instruction
from lumina.sources.arxiv import search_arxiv
from lumina.sources.web import search_duckduckgo


SYSTEM = """You are a research planner.

Given a sub-question, decide what to search for. Output STRICT JSON:
{
  "queries": [
    {"engine": "arxiv|web", "query": "search string"},
    ...
  ]
}

Use 2-4 queries per sub-question. Use arxiv for scientific/technical topics, web for general/current events. Mix engines when relevant. IMPORTANT: search queries themselves should be in English (search engines work best with English) regardless of the user's display language.
"""


class Researcher:
    """Generates search queries and fetches sources for a sub-question."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        subquestion: dict,
        max_sources: int = 5,
        lang: str = "en",
    ) -> dict:
        # Phase 1: agent generates queries
        user = f"Sub-question: {subquestion['question']}\nAngle: {subquestion.get('angle','')}\nReturn JSON only."
        plan_resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,  # queries always in English for search effectiveness
            temperature=0.4,
            max_tokens=600,
        )
        plan_tokens = plan_resp.get("tokens", {}).get("total", 0)
        from lumina.agents.decomposer import _parse_json
        plan = _parse_json(plan_resp.get("content", "") or "")
        queries = plan.get("queries", []) or [
            {"engine": "web", "query": subquestion["question"]}
        ]

        # Phase 2: fetch in parallel
        sources: list[dict] = []
        tasks = []
        for q in queries[:4]:
            if q.get("engine") == "arxiv":
                tasks.append(search_arxiv(q["query"], max_results=max(2, max_sources // 2)))
            else:
                tasks.append(search_duckduckgo(q["query"], max_results=max(2, max_sources // 2)))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if isinstance(r, Exception):
                continue
            sources.extend(r or [])

        # Dedupe by URL, cap
        seen = set()
        unique = []
        for s in sources:
            url = s.get("url", "")
            if url and url not in seen:
                seen.add(url)
                unique.append(s)
            if len(unique) >= max_sources:
                break

        return {
            "subquestion_id": subquestion["id"],
            "queries": queries,
            "sources": unique,
            "tokens": plan_tokens,
        }
