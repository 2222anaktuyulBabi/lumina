"""FastAPI server — research jobs + Q&A endpoint + artifact serving."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from lumina.client import MiMoClient
from lumina.config import settings
from lumina.pipeline import Pipeline
from lumina.renderer.compiler import render_artifact
from lumina.tracker import TokenTracker


tracker = TokenTracker(
    daily_budget=settings.daily_token_budget,
    persist_path="output/.tokens.json",
)
client = MiMoClient(
    api_key=settings.mimo_api_key,
    base_url=settings.mimo_base_url,
    model=settings.mimo_model,
)
pipeline = Pipeline(client, tracker)


class ResearchRequest(BaseModel):
    question: str = Field(..., min_length=4)
    depth: str = "standard"


class ChatRequest(BaseModel):
    question: str
    context: str = ""


@asynccontextmanager
async def lifespan(app: FastAPI):
    Path("output").mkdir(exist_ok=True)
    yield


app = FastAPI(
    title="Lumina",
    description="Visual Research Engine — turn any question into an interactive HTML artifact.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.cors_origins],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
def root_page():
    """Minimal landing UI."""
    return """<!DOCTYPE html><html><head><title>Lumina</title>
<style>
  body { font-family: -apple-system, sans-serif; background: #0d0e14; color: #e6e9f2; margin: 0; padding: 60px 24px; }
  .wrap { max-width: 720px; margin: 0 auto; }
  h1 { font-size: 2rem; margin-bottom: 8px; }
  .sub { color: #8b91a7; margin-bottom: 32px; }
  textarea, select, button { font: inherit; padding: 10px 14px; border-radius: 8px; }
  textarea { width: 100%; min-height: 80px; background: #161823; color: #e6e9f2; border: 1px solid #242838; }
  select, button { margin-top: 12px; background: #161823; color: #e6e9f2; border: 1px solid #242838; }
  button { background: #b794f6; color: #0d0e14; border: none; padding: 12px 24px; cursor: pointer; font-weight: 600; }
  #status { margin-top: 18px; color: #8b91a7; font-size: 0.9rem; }
</style></head><body><div class="wrap">
  <h1>🌟 Lumina</h1>
  <div class="sub">Ask anything. Get a self-contained interactive research artifact.</div>
  <textarea id="q" placeholder="Type your question…"></textarea><br>
  <select id="depth">
    <option value="quick">Quick (~30s)</option>
    <option value="standard" selected>Standard (~60s)</option>
    <option value="deep">Deep (~3min)</option>
  </select>
  <button onclick="research()">Research</button>
  <div id="status"></div>
</div>
<script>
async function research() {
  const q = document.getElementById('q').value.trim();
  const depth = document.getElementById('depth').value;
  if (!q) return;
  document.getElementById('status').textContent = 'Running pipeline… (' + depth + ')';
  const r = await fetch('/api/research', {
    method: 'POST', headers: {'Content-Type':'application/json'},
    body: JSON.stringify({ question: q, depth })
  });
  if (!r.ok) {
    document.getElementById('status').textContent = 'Error: ' + r.status;
    return;
  }
  const html = await r.text();
  const w = window.open('', '_blank');
  w.document.write(html);
  w.document.close();
  document.getElementById('status').textContent = 'Done — artifact opened in new tab.';
}
</script></body></html>"""


@app.post("/api/research", response_class=HTMLResponse)
async def api_research(req: ResearchRequest):
    """Run the pipeline and return the rendered HTML artifact."""
    result = await pipeline.run(req.question, depth=req.depth)
    if result.get("error"):
        raise HTTPException(status_code=500, detail=result["error"])
    html = render_artifact(result)
    return HTMLResponse(content=html)


@app.post("/api/chat")
async def api_chat(req: ChatRequest):
    """Q&A against an artifact context."""
    system = (
        "You are Lumina, a research assistant. Answer the user's follow-up question "
        "using the provided article context. Be concise (2-5 sentences) and cite "
        "specific facts. If the context doesn't cover the question, say so."
    )
    user = f"Article context:\n{req.context[:8000]}\n\nQuestion: {req.question}"
    resp = await client.chat(
        messages=[{"role": "user", "content": user}],
        system=system,
        temperature=0.3,
        max_tokens=600,
    )
    tracker.record(resp.get("tokens", {}).get("total", 0), agent="qa", run_id="chat")
    return JSONResponse({
        "content": resp.get("content"),
        "tokens": resp.get("tokens", {}).get("total", 0),
    })


@app.get("/api/stats")
def api_stats():
    return tracker.stats()


@app.get("/api/health")
def health():
    return {"status": "ok", "version": "0.1.0"}
