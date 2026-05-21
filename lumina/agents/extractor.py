"""Agent 3: Extractor — pull facts + claims from raw source text."""

from lumina.client import MiMoClient
from lumina.agents.decomposer import _parse_json
from lumina.lang import lang_instruction


SYSTEM = """You are an information extraction agent.

You read snippets from search results (titles, abstracts, descriptions) for a sub-question. You extract atomic FACTS that answer or relate to the sub-question.

For each fact:
- Keep it crisp (one sentence)
- Tag it with confidence (high/medium/low)
- Cite source index (the index in the provided sources list)

Output STRICT JSON:
{
  "facts": [
    {"text": "...", "confidence": "high|medium|low", "source_idx": 0},
    ...
  ]
}

Aim for 4-12 facts per sub-question. Ignore boilerplate / SEO fluff.
"""


class Extractor:
    """Reads sources and extracts structured facts."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        subquestion: dict,
        sources: list[dict],
        lang: str = "en",
    ) -> dict:
        if not sources:
            return {"subquestion_id": subquestion["id"], "facts": [], "tokens": 0}

        # Build source block for the model
        src_block = []
        for i, s in enumerate(sources):
            src_block.append(
                f"[{i}] TITLE: {s.get('title','')}\n"
                f"    URL: {s.get('url','')}\n"
                f"    SNIPPET: {s.get('snippet','')[:600]}"
            )
        src_text = "\n\n".join(src_block)

        user = (
            f"Sub-question: {subquestion['question']}\n\n"
            f"Sources:\n{src_text}\n\n"
            "Return JSON only."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.2,
            max_tokens=1500,
        )
        content = resp.get("content", "") or ""
        parsed = _parse_json(content)
        return {
            "subquestion_id": subquestion["id"],
            "facts": parsed.get("facts", []),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
