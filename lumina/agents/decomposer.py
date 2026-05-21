"""Agent 1: Decomposer — split a question into sub-questions."""

import json
import re
from typing import Optional

from lumina.client import MiMoClient
from lumina.lang import lang_instruction


SYSTEM = """You are a research decomposition agent.

Given a user question, break it into 4-10 sub-questions that, when answered together, fully cover the original question. The sub-questions should be:
- Specific and self-contained
- Diverse (mechanism, history, status, comparison, implications, controversies, etc.)
- Ordered from foundational to advanced

Output STRICT JSON only, in this shape:
{
  "topic": "short topic label, 3-7 words",
  "subquestions": [
    {"id": "sq1", "question": "...", "angle": "mechanism|history|status|comparison|implications|controversies|definition|future"},
    ...
  ]
}
"""


class Decomposer:
    """Splits a question into structured sub-questions."""

    def __init__(self, client: MiMoClient):
        self.client = client

    async def run(
        self,
        question: str,
        max_subquestions: int = 7,
        lang: str = "en",
    ) -> dict:
        user = (
            f"Question: {question}\n\n"
            f"Produce {max_subquestions} sub-questions. Return JSON only."
        )
        result = await self.client.chat(
            messages=[{"role": "user", "content": user}],
            system=SYSTEM + lang_instruction(lang),
            temperature=0.4,
            max_tokens=1500,
        )
        content = result.get("content", "") or ""
        parsed = _parse_json(content)
        return {
            "topic": parsed.get("topic", question[:40]),
            "subquestions": parsed.get("subquestions", []),
            "tokens": result.get("tokens", {}).get("total", 0),
            "raw": content,
            "error": result.get("error"),
        }


def _parse_json(text: str) -> dict:
    """Tolerant JSON parser — strips fences and trailing commentary."""
    if not text:
        return {}
    text = text.strip()
    # Strip code fences
    text = re.sub(r"^```(?:json)?\s*", "", text)
    text = re.sub(r"\s*```$", "", text)
    # Find first { ... } block
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        text = m.group(0)
    try:
        return json.loads(text)
    except Exception:
        return {}
