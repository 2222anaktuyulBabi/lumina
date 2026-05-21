"""HTML compiler — assemble the standalone artifact."""

import json
import html as html_lib
import re
from datetime import datetime, timezone
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape


TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"


def _md_to_html(md: str) -> str:
    """Minimal markdown → HTML. Supports headers, bold, italic, code, lists, paragraphs, citations."""
    if not md:
        return ""
    lines = md.split("\n")
    out: list[str] = []
    in_list = False
    in_code = False
    code_buf: list[str] = []

    def flush_list():
        nonlocal in_list
        if in_list:
            out.append("</ul>")
            in_list = False

    for raw in lines:
        line = raw.rstrip()

        # Code fences
        if line.startswith("```"):
            if in_code:
                out.append("<pre><code>" + html_lib.escape("\n".join(code_buf)) + "</code></pre>")
                code_buf = []
                in_code = False
            else:
                flush_list()
                in_code = True
            continue
        if in_code:
            code_buf.append(line)
            continue

        # Headers
        if line.startswith("### "):
            flush_list()
            out.append(f"<h3>{_inline(line[4:])}</h3>")
            continue
        if line.startswith("## "):
            flush_list()
            out.append(f"<h2>{_inline(line[3:])}</h2>")
            continue
        if line.startswith("# "):
            flush_list()
            out.append(f"<h1>{_inline(line[2:])}</h1>")
            continue

        # Bullets
        if re.match(r"^[-*]\s+", line):
            if not in_list:
                out.append("<ul>")
                in_list = True
            bullet_text = re.sub(r"^[-*]\s+", "", line)
            out.append(f"<li>{_inline(bullet_text)}</li>")
            continue
        if line.strip() == "":
            flush_list()
            out.append("")
            continue

        flush_list()
        out.append(f"<p>{_inline(line)}</p>")

    flush_list()
    if in_code and code_buf:
        out.append("<pre><code>" + html_lib.escape("\n".join(code_buf)) + "</code></pre>")

    return "\n".join(o for o in out if o is not None)


def _inline(text: str) -> str:
    """Inline markdown — bold, italic, code, citations."""
    text = html_lib.escape(text, quote=False)
    # Code spans
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    # Bold
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", text)
    # Italic (avoid matching ** which is already gone)
    text = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"<em>\1</em>", text)
    text = re.sub(r"(?<!\w)_([^_\n]+)_(?!\w)", r"<em>\1</em>", text)
    # Citations [N] → linked superscripts
    text = re.sub(
        r"\[(\d+)\]",
        r'<sup class="cite"><a href="#cite-\1">[\1]</a></sup>',
        text,
    )
    return text


def render_artifact(result: dict) -> str:
    """Render the pipeline result as a self-contained HTML page."""
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
    )
    env.filters["tojson_safe"] = lambda v: json.dumps(v, ensure_ascii=False)

    tmpl = env.get_template("artifact.html.j2")

    article_html = _md_to_html(result.get("article_md", ""))

    # Pre-process concept map to ensure consistent shape
    cm = result.get("concept_map") or {"nodes": [], "edges": []}
    nodes = cm.get("nodes", []) or []
    edges = cm.get("edges", []) or []

    # Filter edges to known nodes
    node_ids = {n.get("id") for n in nodes if n.get("id")}
    edges = [e for e in edges if e.get("source") in node_ids and e.get("target") in node_ids]

    return tmpl.render(
        question=result.get("question", ""),
        topic=result.get("topic", ""),
        depth=result.get("depth", "standard"),
        article_html=article_html,
        sources=result.get("sources", []),
        subquestions=result.get("subquestions", []),
        validation=result.get("validation", {}),
        concept_map={"nodes": nodes, "edges": edges},
        mermaid_diagrams=result.get("mermaid_diagrams", []),
        total_tokens=result.get("total_tokens", 0),
        elapsed=result.get("elapsed_seconds", 0),
        run_id=result.get("run_id", ""),
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
