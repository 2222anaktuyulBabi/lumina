"""Flash agent — single LLM call, no search. Generates article + concept map directly from model knowledge.

This is the fastest mode (~15-25s). It trades source verification for speed.
"""

from lumina.client import MiMoClient
from lumina.agents.decomposer import _parse_json
from lumina.lang import lang_instruction


SYSTEM = """You are a research synthesis agent.

Given a question, produce a CONCISE research artifact using your training knowledge. No external search.

Output STRICT JSON with this exact structure:
{
  "topic": "Short topic title (3-6 words)",
  "subquestions": [
    {"id": "sq1", "question": "...", "angle": "fundamentals|mechanism|history|comparison|implications"}
  ],
  "article_md": "# Heading\\n\\n2-3 short paragraphs of markdown. Use ## H2 sections. Inline citations [1] [2]. Tight, dense, no filler. Total 800-1200 chars.",
  "facts": [
    {"text": "concrete fact statement", "confidence": "high|medium|low"}
  ],
  "concept_map": {
    "nodes": [{"id": "slug", "label": "3-5 word label", "group": 1}],
    "edges": [{"source": "id1", "target": "id2", "relation": "enables|causes|requires|competes", "weight": 2}]
  },
  "mermaid_diagrams": [
    {"title": "Title", "type": "flowchart", "code": "flowchart LR\\n  A[..] --> B[..]"}
  ],
  "sources": [
    {"title": "Generic Reference Title", "url": "", "snippet": "Brief description", "source": "knowledge"}
  ]
}

KEEP TIGHT:
- 3 subquestions only
- 8-12 concept-map nodes, 10-15 edges
- 1 mermaid diagram (flowchart)
- 4-6 facts
- 3-5 sources
- article_md under 1200 chars total — be dense, not verbose
"""


class FlashAgent:
    """One-shot research synthesis from model knowledge — no web search."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(self, question: str, lang: str = "en", max_tokens: int = 1800) -> dict:
        user = f"Research question: {question}\n\nReturn STRICT JSON only, no preamble."
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.5,
            max_tokens=max_tokens,
        )
        content = resp.get("content", "") or ""
        parsed = _parse_json(content)
        return {
            "topic": parsed.get("topic", question[:60]),
            "subquestions": parsed.get("subquestions", []),
            "article_md": parsed.get("article_md", ""),
            "facts": parsed.get("facts", []),
            "concept_map": parsed.get("concept_map", {"nodes": [], "edges": []}),
            "mermaid_diagrams": parsed.get("mermaid_diagrams", []),
            "sources": parsed.get("sources", []),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
