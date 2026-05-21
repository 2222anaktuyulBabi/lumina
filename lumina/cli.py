"""Lumina CLI — `lumina ask "question"` produces a standalone HTML artifact."""

import asyncio
import re
import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, TimeElapsedColumn

from lumina.client import MiMoClient
from lumina.tracker import TokenTracker
from lumina.config import settings
from lumina.pipeline import Pipeline
from lumina.renderer.compiler import render_artifact


app = typer.Typer(no_args_is_help=True, add_completion=False)
console = Console()


def _slug(text: str, max_len: int = 60) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", text.strip().lower()).strip("-")
    return s[:max_len] or "research"


@app.command()
def ask(
    question: str = typer.Argument(..., help="The research question."),
    output: Path = typer.Option(None, "--output", "-o", help="Output HTML path."),
    depth: str = typer.Option(None, "--depth", "-d", help="quick | standard | deep"),
):
    """Run the research pipeline and emit a standalone HTML artifact."""
    chosen_depth = depth or settings.depth

    # Decide output path
    if output is None:
        Path("output").mkdir(exist_ok=True)
        output = Path("output") / f"{_slug(question)}.html"

    client = MiMoClient(
        api_key=settings.mimo_api_key,
        base_url=settings.mimo_base_url,
        model=settings.mimo_model,
    )
    tracker = TokenTracker(
        daily_budget=settings.daily_token_budget,
        persist_path=str(Path("output") / ".tokens.json"),
    )
    pipeline = Pipeline(client, tracker)

    console.print(f"[bold magenta]Lumina[/bold magenta] — researching: [cyan]{question}[/cyan]")
    console.print(f"[dim]Depth: {chosen_depth} · Output: {output}[/dim]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        TimeElapsedColumn(),
        console=console,
        transient=False,
    ) as progress:
        tasks = {}

        def cb(stage, status="", **kw):
            label = {
                "decompose": "Decomposing question…",
                "research": "Searching arxiv + web…",
                "extract": "Extracting facts…",
                "validate": "Validating claims…",
                "narrate": "Writing article…",
                "visualize": "Building concept map…",
            }.get(stage, stage)
            if status == "start":
                tasks[stage] = progress.add_task(label, total=None)
            elif status == "done":
                tid = tasks.get(stage)
                if tid is not None:
                    detail = ", ".join(f"{k}={v}" for k, v in kw.items())
                    progress.update(tid, description=f"[green]✓[/green] {label} {detail}", completed=1, total=1)

        result = asyncio.run(pipeline.run(question, depth=chosen_depth, progress_cb=cb))

    if result.get("error"):
        console.print(f"[red]Error: {result['error']}[/red]")
        raise typer.Exit(1)

    html = render_artifact(result)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")

    console.print()
    console.print(f"[green]✓[/green] Artifact written to [bold]{output}[/bold]")
    console.print(f"  · {result['total_tokens']} tokens · {result['elapsed_seconds']}s")
    console.print(f"  · {len(result['sources'])} sources · {len(result['facts'])} facts")
    console.print(f"  · concept map: {len(result['concept_map'].get('nodes', []))} nodes")


@app.command()
def stats():
    """Show token usage statistics."""
    tracker = TokenTracker(
        daily_budget=settings.daily_token_budget,
        persist_path=str(Path("output") / ".tokens.json"),
    )
    s = tracker.stats()
    console.print(s)


def main():
    app()


if __name__ == "__main__":
    main()
