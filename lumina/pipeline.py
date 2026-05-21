"""Pipeline orchestrator — runs all 7 agents end-to-end."""

import asyncio
import time
import uuid
from typing import Optional

from lumina.client import MiMoClient
from lumina.tracker import TokenTracker
from lumina.config import DEPTH_PRESETS
from lumina.agents.decomposer import Decomposer
from lumina.agents.researcher import Researcher
from lumina.agents.extractor import Extractor
from lumina.agents.validator import Validator
from lumina.agents.narrator import Narrator
from lumina.agents.visualizer import Visualizer


class Pipeline:
    """Orchestrates the 7-agent research pipeline."""

    def __init__(self, client: MiMoClient, tracker: TokenTracker):
        self.client = client
        self.tracker = tracker
        self.decomposer = Decomposer(client)
        self.researcher = Researcher(client)
        self.extractor = Extractor(client)
        self.validator = Validator(client)
        self.narrator = Narrator(client)
        self.visualizer = Visualizer(client)

    def _record(self, run_id: str, agent: str, tokens: int):
        self.tracker.record(tokens, agent=agent, run_id=run_id)

    async def run(
        self,
        question: str,
        depth: str = "standard",
        progress_cb=None,
    ) -> dict:
        """Run full pipeline. Returns dict with all stage outputs + final artifact data."""
        run_id = str(uuid.uuid4())[:8]
        start = time.time()
        preset = DEPTH_PRESETS.get(depth, DEPTH_PRESETS["standard"])
        max_subq = preset["subquestions"]
        max_sources = preset["sources_per_subq"]
        narrator_max = preset["narrator_max_tokens"]
        validate = preset["validator_enabled"]

        def emit(stage, **kw):
            if progress_cb:
                try:
                    progress_cb(stage, **kw)
                except Exception:
                    pass

        # === Stage 1: Decompose ===
        emit("decompose", status="start")
        decomp = await self.decomposer.run(question, max_subquestions=max_subq)
        self._record(run_id, "decomposer", decomp["tokens"])
        subquestions = decomp["subquestions"]
        topic = decomp["topic"]
        emit("decompose", status="done", count=len(subquestions))

        if not subquestions:
            return {
                "run_id": run_id,
                "error": "Decomposer returned no sub-questions",
                "decomp_raw": decomp.get("raw", ""),
            }

        # === Stage 2: Research (parallel) ===
        emit("research", status="start", count=len(subquestions))
        research_tasks = [
            self.researcher.run(sq, max_sources=max_sources) for sq in subquestions
        ]
        research_results = await asyncio.gather(*research_tasks, return_exceptions=True)
        clean_research = []
        for i, r in enumerate(research_results):
            if isinstance(r, Exception):
                clean_research.append({"subquestion_id": subquestions[i]["id"], "sources": [], "tokens": 0})
                continue
            self._record(run_id, "researcher", r.get("tokens", 0))
            clean_research.append(r)
        total_sources = sum(len(r["sources"]) for r in clean_research)
        emit("research", status="done", total_sources=total_sources)

        # === Stage 3: Extract (parallel) ===
        emit("extract", status="start")
        extract_tasks = [
            self.extractor.run(sq, r["sources"])
            for sq, r in zip(subquestions, clean_research)
        ]
        extract_results = await asyncio.gather(*extract_tasks, return_exceptions=True)
        all_facts: list[dict] = []
        clean_extract = []
        for i, r in enumerate(extract_results):
            if isinstance(r, Exception):
                clean_extract.append({"subquestion_id": subquestions[i]["id"], "facts": []})
                continue
            self._record(run_id, "extractor", r.get("tokens", 0))
            clean_extract.append(r)
            for f in r.get("facts", []):
                all_facts.append({
                    "subquestion_id": r["subquestion_id"],
                    "text": f.get("text", ""),
                    "confidence": f.get("confidence", "medium"),
                    "source_idx": f.get("source_idx", 0),
                })
        emit("extract", status="done", facts=len(all_facts))

        # Flatten sources & assign global indices
        all_sources: list[dict] = []
        seen_urls = set()
        for r in clean_research:
            for s in r["sources"]:
                if s.get("url") and s["url"] not in seen_urls:
                    seen_urls.add(s["url"])
                    all_sources.append(s)

        # === Stage 4: Validate ===
        validation = {"consensus": [], "contradictions": [], "uncertain": [], "reliability_score": 0.5}
        if validate and all_facts:
            emit("validate", status="start")
            validation = await self.validator.run(all_facts)
            self._record(run_id, "validator", validation.get("tokens", 0))
            emit("validate", status="done", reliability=validation["reliability_score"])

        # === Stage 5: Narrate ===
        emit("narrate", status="start")
        narration = await self.narrator.run(
            question=question,
            topic=topic,
            subquestions=subquestions,
            validation=validation,
            all_facts=all_facts,
            all_sources=all_sources,
            max_tokens=narrator_max,
        )
        self._record(run_id, "narrator", narration["tokens"])
        emit("narrate", status="done", chars=len(narration["article_md"]))

        # === Stage 6: Visualize ===
        emit("visualize", status="start")
        viz = await self.visualizer.run(
            article_md=narration["article_md"],
            topic=topic,
            all_facts=all_facts,
        )
        self._record(run_id, "visualizer", viz.get("tokens", 0))
        emit("visualize", status="done",
             nodes=len(viz["concept_map"].get("nodes", [])),
             diagrams=len(viz["mermaid_diagrams"]))

        elapsed = time.time() - start
        total_tokens = sum([
            decomp["tokens"],
            sum(r.get("tokens", 0) for r in clean_research),
            sum(r.get("tokens", 0) for r in clean_extract),
            validation.get("tokens", 0),
            narration["tokens"],
            viz.get("tokens", 0),
        ])

        return {
            "run_id": run_id,
            "question": question,
            "topic": topic,
            "depth": depth,
            "subquestions": subquestions,
            "research": clean_research,
            "extract": clean_extract,
            "facts": all_facts,
            "sources": all_sources,
            "validation": validation,
            "article_md": narration["article_md"],
            "concept_map": viz["concept_map"],
            "mermaid_diagrams": viz["mermaid_diagrams"],
            "total_tokens": total_tokens,
            "elapsed_seconds": round(elapsed, 2),
            "errors": [
                e for e in [
                    decomp.get("error"),
                    narration.get("error"),
                    viz.get("error"),
                ] if e
            ],
        }
