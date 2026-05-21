"""Agent 5: Narrator — write the long-form article."""

from lumina.client import MiMoClient
from lumina.lang import lang_instruction


SYSTEM = """You are a senior science / research writer.

You will be given:
- A research question
- A set of sub-questions
- Validated facts grouped by consensus / contradictions
- A list of cited sources

Write a flowing, engaging long-form article that answers the question. Rules:
- Open with a 1-paragraph hook that frames why this matters
- Structure: ## Headers for major themes, prose under each
- Use inline citations like [1], [3], [5] referring to the source list. Place citations at end of the relevant sentence.
- When facts contradict, present both sides honestly
- When something is uncertain, say so — do not invent confidence
- End with a "What to watch" or "Open questions" section
- Avoid filler ("In conclusion", "It's important to note")
- Length: aim for the configured target — quality over fluff

Output the article as Markdown. NO front-matter, just the body.
"""


class Narrator:
    """Generates the long-form article."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        question: str,
        topic: str,
        subquestions: list[dict],
        validation: dict,
        all_facts: list[dict],
        all_sources: list[dict],
        max_tokens: int = 3500,
        lang: str = "en",
    ) -> dict:
        sq_block = "\n".join(
            f"- {s.get('id','?')}: {s.get('question','')} ({s.get('angle','')})"
            for s in subquestions
        )
        consensus = "\n".join(
            f"- {c.get('claim','')}  [supports: {c.get('supporting_indices', [])}]"
            for c in validation.get("consensus", [])
        )
        contradictions = "\n".join(
            f"- A: {c.get('a','')}\n  B: {c.get('b','')}  [indices: {c.get('indices', [])}]"
            for c in validation.get("contradictions", [])
        )
        sources_block = "\n".join(
            f"[{i+1}] {s.get('title','')[:120]} — {s.get('url','')}"
            for i, s in enumerate(all_sources)
        )
        facts_block = "\n".join(
            f"[{i}] {f.get('text','')}" for i, f in enumerate(all_facts)
        )

        user = (
            f"Question: {question}\n"
            f"Topic: {topic}\n\n"
            f"Sub-questions:\n{sq_block}\n\n"
            f"Consensus claims:\n{consensus or '(none reported)'}\n\n"
            f"Contradictions:\n{contradictions or '(none)'}\n\n"
            f"All extracted facts (referenceable by index):\n{facts_block}\n\n"
            f"Sources (cite as [N], 1-indexed):\n{sources_block}\n\n"
            f"Write the article now."
        )
        resp = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.55,
            max_tokens=max_tokens,
        )
        return {
            "article_md": resp.get("content", "") or "",
            "tokens": resp.get("tokens", {}).get("total", 0),
            "error": resp.get("error"),
        }
