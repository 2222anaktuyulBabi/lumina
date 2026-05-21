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
from lumina.agents.flash import FlashAgent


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
        self.flash = FlashAgent(client)

    def _record(self, run_id: str, agent: str, tokens: int):
        self.tracker.record(tokens, agent=agent, run_id=run_id)

    async def _run_flash(
        self,
        question: str,
        lang: str,
        progress_cb=None,
    ) -> dict:
        """Single-call flash mode — ~15-25s, no external search."""
        run_id = str(uuid.uuid4())[:8]
        start = time.time()

        def emit(stage, **kw):
            if progress_cb:
                try:
                    progress_cb(stage, **kw)
                except Exception:
                    pass

        emit("flash", status="start")
        result = await self.flash.run(question, lang=lang)
        self._record(run_id, "flash", result["tokens"])
        emit("flash", status="done", chars=len(result.get("article_md", "")))

        elapsed = time.time() - start
        all_facts = [
            {
                "subquestion_id": "sq1",
                "text": f.get("text", ""),
                "confidence": f.get("confidence", "medium"),
                "source_idx": 0,
            }
            for f in result.get("facts", [])
        ]
        return {
            "run_id": run_id,
            "question": question,
            "topic": result.get("topic", question[:60]),
            "depth": "flash",
            "lang": lang,
            "subquestions": result.get("subquestions", []),
            "research": [],
            "extract": [],
            "facts": all_facts,
            "sources": result.get("sources", []),
            "validation": {
                "consensus": [],
                "contradictions": [],
                "uncertain": [],
                "reliability_score": 0.5,
            },
            "article_md": result.get("article_md", ""),
            "concept_map": result.get("concept_map", {"nodes": [], "edges": []}),
            "mermaid_diagrams": result.get("mermaid_diagrams", []),
            "elapsed_seconds": round(elapsed, 2),
            "total_tokens": result["tokens"],
            "errors": [result["error"]] if result.get("error") else [],
        }

    async def run(
        self,
        question: str,
        depth: str = "standard",
        progress_cb=None,
        lang: str = "auto",
    ) -> dict:
        """Run full pipeline. Returns dict with all stage outputs + final artifact data.

        lang: 'auto' (detect from question), 'en', 'id', or other ISO code.
        """
        run_id = str(uuid.uuid4())[:8]
        start = time.time()
        preset = DEPTH_PRESETS.get(depth, DEPTH_PRESETS["standard"])
        max_subq = preset["subquestions"]
        max_sources = preset["sources_per_subq"]
        narrator_max = preset["narrator_max_tokens"]
        validate = preset["validator_enabled"]

        # Resolve language
        if lang == "auto":
            from lumina.lang import detect_lang
            lang = detect_lang(question)

        # Flash mode: short-circuit to single-call agent
        if depth == "flash":
            return await self._run_flash(question, lang=lang, progress_cb=progress_cb)

        def emit(stage, **kw):
            if progress_cb:
                try:
                    progress_cb(stage, **kw)
                except Exception:
                    pass

        # === Stage 1: Decompose ===
        emit("decompose", status="start")
        decomp = await self.decomposer.run(question, max_subquestions=max_subq, lang=lang)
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
            self.researcher.run(sq, max_sources=max_sources, lang=lang) for sq in subquestions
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
            self.extractor.run(sq, r["sources"], lang=lang)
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
            validation = await self.validator.run(all_facts, lang=lang)
            self._record(run_id, "validator", validation.get("tokens", 0))
            emit("validate", status="done", reliability=validation["reliability_score"])

        # === Stage 5+6: Narrate + Visualize PARALLEL ===
        # Visualizer doesn't need article_md anymore — it works from facts/topic/subqs.
        # This saves ~25s on quick mode.
        emit("narrate", status="start")
        emit("visualize", status="start")
        narrate_task = self.narrator.run(
            question=question,
            topic=topic,
            subquestions=subquestions,
            validation=validation,
            all_facts=all_facts,
            all_sources=all_sources,
            max_tokens=narrator_max,
            lang=lang,
        )
        viz_task = self.visualizer.run(
            article_md="",  # article-independent
            topic=topic,
            all_facts=all_facts,
            question=question,
            subquestions=subquestions,
            lang=lang,
        )
        narration, viz = await asyncio.gather(narrate_task, viz_task)
        self._record(run_id, "narrator", narration["tokens"])
        self._record(run_id, "visualizer", viz.get("tokens", 0))
        emit("narrate", status="done", chars=len(narration["article_md"]))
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
            "lang": lang,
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
