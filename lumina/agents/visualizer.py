"""Agent 6: Visualizer — generate concept-map JSON + Mermaid diagram specs."""

from lumina.client import MiMoClient
from lumina.agents.decomposer import _parse_json


SYSTEM = """You are a knowledge visualization agent.

Given an article and its key facts, produce:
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
    """Generates concept-map JSON and Mermaid diagrams."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        article_md: str,
        topic: str,
        all_facts: list[dict],
    ) -> dict:
        facts_block = "\n".join(
            f"- {f.get('text','')}" for f in all_facts[:40]
        )
        user = (
            f"Topic: {topic}\n\n"
            f"Article (first 3500 chars):\n{article_md[:3500]}\n\n"
            f"Key facts:\n{facts_block}\n\n"
            "Return JSON only."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM,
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
