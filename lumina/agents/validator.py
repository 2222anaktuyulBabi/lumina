"""Agent 4: Validator — cross-reference facts, flag contradictions."""

from lumina.client import MiMoClient
from lumina.agents.decomposer import _parse_json
from lumina.lang import lang_instruction


SYSTEM = """You are a claim validation agent.

You receive a list of FACTS extracted from multiple sources for a research question. Your job:
1. Group facts that say the same thing (consensus)
2. Identify contradictions between facts
3. Flag low-confidence claims

Output STRICT JSON:
{
  "consensus": [
    {"claim": "stable fact agreed by multiple sources", "supporting_indices": [0, 3, 7]}
  ],
  "contradictions": [
    {"a": "fact A text", "b": "fact B text", "indices": [2, 5]}
  ],
  "uncertain": [
    {"claim": "...", "reason": "single source / low confidence", "indices": [4]}
  ],
  "reliability_score": 0.0
}

reliability_score: 0.0 (every claim contested) to 1.0 (strong consensus, no contradictions).
"""


class Validator:
    """Cross-references extracted facts."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(self, all_facts: list[dict], lang: str = "en") -> dict:
        if not all_facts:
            return {"consensus": [], "contradictions": [], "uncertain": [], "reliability_score": 0.5, "tokens": 0}

        fact_block = "\n".join(
            f"[{i}] ({f.get('confidence','?')}): {f.get('text','')}"
            for i, f in enumerate(all_facts)
        )
        user = f"Facts:\n{fact_block}\n\nReturn JSON only."
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.2,
            max_tokens=2500,
        )
        content = resp.get("content", "") or ""
        parsed = _parse_json(content)
        return {
            "consensus": parsed.get("consensus", []),
            "contradictions": parsed.get("contradictions", []),
            "uncertain": parsed.get("uncertain", []),
            "reliability_score": parsed.get("reliability_score", 0.5),
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
