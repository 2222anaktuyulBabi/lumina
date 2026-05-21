"""Agent 6: Visualizer — generate concept-map JSON + Mermaid diagram specs."""

from lumina.client import MiMoClient
from lumina.agents.decomposer import _parse_json
from lumina.lang import lang_instruction


SYSTEM = """You are a knowledge visualization agent.

Given a topic and key facts, produce:
1. A CONCEPT MAP as a node/edge graph (for D3 force-directed visualization)
2. 1-3 MERMAID diagrams that capture the most important structures (sequences, flowcharts, graphs)

Concept map rules:
- 12-30 nodes
- Each node: id (short slug), label (3-5 words), group (theme color, 1-6)
- Each edge: source id, target id, relation (e.g. "enables", "causes", "competes with"), weight (1-3)

Mermaid rules:
- Use only flowchart, sequenceDiagram, or graph LR syntax
- Keep each diagram under 25 nodes — readable on a single screen
- Pick the diagram type that best fits the content

Output STRICT JSON:
{
  "concept_map": {
    "nodes": [{"id": "slug", "label": "...", "group": 1}],
    "edges": [{"source": "id1", "target": "id2", "relation": "...", "weight": 2}]
  },
  "mermaid_diagrams": [
    {"title": "How X works", "type": "flowchart", "code": "flowchart LR\\n  A[..] --> B[..]"}
  ]
}
"""


class Visualizer:
    """Generates concept-map JSON and Mermaid diagrams from facts (article-independent)."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        article_md: str = "",
        topic: str = "",
        all_facts: list[dict] = None,
        question: str = "",
        subquestions: list[dict] = None,
        lang: str = "en",
    ) -> dict:
        all_facts = all_facts or []
        subquestions = subquestions or []
        facts_block = "\n".join(
            f"- {f.get('text','')}" for f in all_facts[:40]
        )
        sq_block = "\n".join(
            f"- {s.get('question','')}" for s in subquestions[:10]
        )
        # Article is OPTIONAL — when called in parallel with narrator, it's empty
        article_part = (
            f"Article excerpt (first 2000 chars):\n{article_md[:2000]}\n\n"
            if article_md else ""
        )
        user = (
            f"Question: {question or topic}\n"
            f"Topic: {topic}\n\n"
            f"Sub-questions covered:\n{sq_block}\n\n"
            f"Key facts (use these as the main source of truth):\n{facts_block}\n\n"
            f"{article_part}"
            "Return JSON only."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.4,
            max_tokens=2500,
        )
        content = resp.get("content", "") or ""
        parsed = _parse_json(content)
        return {
            "concept_map": parsed.get("concept_map", {"nodes": [], "edges": []}),
            "mermaid_diagrams": parsed.get("mermaid_diagrams", []),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
