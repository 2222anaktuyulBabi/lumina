"""Smoke test — verify all modules import + compiler runs end-to-end on synthetic data."""

import json
from datetime import datetime, timezone


def test_imports():
    """All modules should import without errors."""
    import lumina
    import lumina.client
    import lumina.config
    import lumina.tracker
    import lumina.pipeline
    import lumina.cli
    import lumina.server
    import lumina.agents.decomposer
    import lumina.agents.researcher
    import lumina.agents.extractor
    import lumina.agents.validator
    import lumina.agents.narrator
    import lumina.agents.visualizer
    import lumina.sources.arxiv
    import lumina.sources.web
    import lumina.renderer.compiler
    assert lumina.__version__ == "0.1.0"


def test_decomposer_json_parse():
    """JSON parser should handle code-fenced and bare JSON."""
    from lumina.agents.decomposer import _parse_json
    assert _parse_json('{"a": 1}') == {"a": 1}
    assert _parse_json('```json\n{"a": 2}\n```') == {"a": 2}
    assert _parse_json('Some preamble\n{"a": 3}\nTrailing text') == {"a": 3}
    assert _parse_json("garbage") == {}


def test_compiler_renders():
    """Compiler should produce a self-contained HTML page from synthetic data."""
    from lumina.renderer.compiler import render_artifact

    fake = {
        "run_id": "test1234",
        "question": "How does photosynthesis work?",
        "topic": "Photosynthesis basics",
        "depth": "standard",
        "subquestions": [
            {"id": "sq1", "question": "What are the inputs?", "angle": "mechanism"},
            {"id": "sq2", "question": "Where does the energy come from?", "angle": "mechanism"},
        ],
        "sources": [
            {"title": "Plant Biology Textbook", "url": "https://example.com/1", "reliability": "high"},
            {"title": "Wikipedia: Photosynthesis", "url": "https://en.wikipedia.org/wiki/Photosynthesis", "reliability": "medium"},
        ],
        "facts": [
            {"text": "Plants absorb sunlight via chlorophyll.", "confidence": "high", "source_idx": 0},
            {"text": "CO2 + H2O + light → C6H12O6 + O2.", "confidence": "high", "source_idx": 1},
        ],
        "validation": {
            "consensus": [{"claim": "Light is essential for photosynthesis.", "supporting_indices": [0, 1]}],
            "contradictions": [],
            "uncertain": [],
            "reliability_score": 0.9,
        },
        "article_md": "## Overview\n\nPhotosynthesis is the process by which plants convert light into energy [1]. It happens in chloroplasts [2].\n\n- Step 1: Light absorption\n- Step 2: Water splitting\n",
        "concept_map": {
            "nodes": [
                {"id": "light", "label": "Light", "group": 1},
                {"id": "chloro", "label": "Chlorophyll", "group": 2},
                {"id": "co2", "label": "CO2", "group": 3},
                {"id": "glucose", "label": "Glucose", "group": 4},
            ],
            "edges": [
                {"source": "light", "target": "chloro", "relation": "absorbed by", "weight": 2},
                {"source": "chloro", "target": "glucose", "relation": "produces", "weight": 3},
                {"source": "co2", "target": "glucose", "relation": "input for", "weight": 2},
            ],
        },
        "mermaid_diagrams": [
            {"title": "Photosynthesis flow", "type": "flowchart", "code": "flowchart LR\n  A[Light] --> B[Chlorophyll]\n  B --> C[Glucose]"},
        ],
        "total_tokens": 12345,
        "elapsed_seconds": 45.2,
    }

    html = render_artifact(fake)
    assert "<!DOCTYPE html>" in html
    assert "How does photosynthesis work?" in html
    assert "Plant Biology Textbook" in html
    assert "force" in html.lower() or "d3" in html.lower()
    assert "mermaid" in html.lower()
    # Citations should be wrapped
    assert "cite-1" in html
    # Concept map data should be inline JSON
    assert '"light"' in html
    assert '"chloro"' in html


def test_md_to_html_basics():
    """Inline markdown features."""
    from lumina.renderer.compiler import _md_to_html

    out = _md_to_html("## Hello\n\nThis is **bold** and *italic* with [1] cite.")
    assert "<h2>Hello</h2>" in out
    assert "<strong>bold</strong>" in out
    assert "<em>italic</em>" in out
    assert "cite-1" in out


def test_token_tracker():
    """TokenTracker records and returns stats."""
    from lumina.tracker import TokenTracker
    t = TokenTracker(daily_budget=1000, persist_path=None)
    t.record(100, agent="x", run_id="r1")
    t.record(250, agent="y", run_id="r1")
    s = t.stats()
    assert s["lifetime_total"] == 350
    assert s["daily_used"] == 350
    assert s["daily_remaining"] == 650
    assert s["by_agent"]["x"] == 100
    assert s["by_agent"]["y"] == 250
    assert s["run_count"] == 1


if __name__ == "__main__":
    test_imports()
    test_decomposer_json_parse()
    test_compiler_renders()
    test_md_to_html_basics()
    test_token_tracker()
    print("All tests passed.")
