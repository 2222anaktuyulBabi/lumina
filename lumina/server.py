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
    lang: str = "auto"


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
    """Linear-styled landing UI."""
    return """<!DOCTYPE html><html lang="en"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Lumina · Visual Research Engine</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;510;590&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root {
  --bg-canvas: #08090a; --bg-panel: #0f1011; --bg-surface: #191a1b;
  --text-primary: #f7f8f8; --text-secondary: #d0d6e0; --text-tertiary: #8a8f98; --text-quaternary: #62666d;
  --accent: #7170ff; --accent-hover: #828fff; --accent-bg: #5e6ad2;
  --border-subtle: rgba(255,255,255,0.05); --border-standard: rgba(255,255,255,0.08);
  --surface-translucent: rgba(255,255,255,0.02); --surface-translucent-hover: rgba(255,255,255,0.04);
  --font-sans: 'Inter', system-ui, -apple-system, sans-serif;
  --font-mono: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
}
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; height: 100%; }
body {
  font-family: var(--font-sans);
  font-feature-settings: 'cv01', 'ss03';
  background: var(--bg-canvas);
  color: var(--text-primary);
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.bg-glow {
  position: fixed;
  top: -200px;
  left: 50%;
  transform: translateX(-50%);
  width: 900px;
  height: 500px;
  background: radial-gradient(ellipse at center, rgba(113,112,255,0.12), transparent 60%);
  pointer-events: none;
  z-index: 0;
}
.wrap {
  max-width: 720px;
  margin: 0 auto;
  padding: 80px 32px 40px;
  position: relative;
  z-index: 1;
  flex: 1;
  width: 100%;
}
.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--text-tertiary);
  font-size: 13px;
  font-weight: 510;
  letter-spacing: -0.13px;
  margin-bottom: 32px;
  text-transform: uppercase;
}
.brand .logo { color: var(--accent); font-size: 18px; }
h1 {
  font-size: 48px;
  font-weight: 510;
  line-height: 1.05;
  letter-spacing: -1.056px;
  margin: 0 0 16px;
  color: var(--text-primary);
}
.tagline {
  color: var(--text-tertiary);
  font-size: 18px;
  line-height: 1.5;
  letter-spacing: -0.165px;
  margin: 0 0 40px;
  max-width: 580px;
}
.tagline strong { color: var(--text-secondary); font-weight: 510; }
.form-card {
  background: var(--bg-panel);
  border: 1px solid var(--border-standard);
  border-radius: 12px;
  padding: 24px;
  box-shadow: rgba(0,0,0,0.2) 0px 0px 0px 1px, rgba(0,0,0,0.4) 0px 8px 24px;
}
.form-label {
  display: block;
  font-size: 12px;
  font-weight: 510;
  text-transform: uppercase;
  letter-spacing: 0.4px;
  color: var(--text-tertiary);
  margin-bottom: 8px;
}
textarea {
  width: 100%;
  background: var(--bg-canvas);
  color: var(--text-primary);
  border: 1px solid var(--border-standard);
  padding: 12px 14px;
  border-radius: 8px;
  font: 400 16px var(--font-sans);
  letter-spacing: -0.165px;
  min-height: 84px;
  resize: vertical;
  outline: none;
  transition: border-color 120ms ease;
}
textarea:focus { border-color: var(--accent); }
textarea::placeholder { color: var(--text-quaternary); }
.depth-row {
  display: flex;
  gap: 8px;
  margin: 16px 0 20px;
  flex-wrap: wrap;
}
.depth-pill {
  background: var(--surface-translucent);
  border: 1px solid var(--border-standard);
  color: var(--text-secondary);
  padding: 8px 14px;
  border-radius: 6px;
  cursor: pointer;
  font: 510 13px var(--font-sans);
  transition: all 120ms ease;
  flex: 1;
  min-width: 120px;
  text-align: center;
}
.depth-pill:hover {
  background: var(--surface-translucent-hover);
  color: var(--text-primary);
}
.depth-pill.active {
  border-color: var(--accent);
  background: rgba(113,112,255,0.1);
  color: var(--accent);
}
.depth-pill .duration {
  display: block;
  font-size: 11px;
  font-weight: 400;
  color: var(--text-quaternary);
  margin-top: 2px;
}
.depth-pill.active .duration { color: var(--accent); opacity: 0.8; }
.lang-pill {
  background: var(--surface-translucent);
  border: 1px solid var(--border-standard);
  color: var(--text-secondary);
  padding: 8px 14px;
  border-radius: 6px;
  cursor: pointer;
  font: 510 13px var(--font-sans);
  transition: all 120ms ease;
  flex: 1;
  min-width: 110px;
  text-align: center;
}
.lang-pill:hover {
  background: var(--surface-translucent-hover);
  color: var(--text-primary);
}
.lang-pill.active {
  border-color: var(--accent);
  background: rgba(113,112,255,0.1);
  color: var(--accent);
}
.result-panel {
  background: var(--surface-elevated);
  border: 1px solid var(--border-standard);
  border-radius: 12px;
  margin-top: 24px;
  overflow: hidden;
  box-shadow: 0 8px 30px rgba(0,0,0,0.3);
  animation: slideIn 200ms ease;
}
@keyframes slideIn {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}
.result-toolbar {
  background: var(--surface-translucent);
  border-bottom: 1px solid var(--border-standard);
  padding: 10px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.result-label {
  font: 510 13px var(--font-sans);
  color: var(--text-secondary);
}
.result-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.result-btn {
  background: transparent;
  border: 1px solid var(--border-standard);
  color: var(--text-secondary);
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
  font: 510 12px var(--font-sans);
  transition: all 120ms ease;
}
.result-btn:hover {
  background: var(--surface-translucent-hover);
  color: var(--text-primary);
  border-color: var(--accent);
}
#resultFrame {
  width: 100%;
  height: 75vh;
  min-height: 500px;
  border: 0;
  background: #0c0d10;
  display: block;
}
.cta {
  background: var(--accent-bg);
  color: var(--text-primary);
  border: 1px solid var(--accent-bg);
  padding: 12px 24px;
  border-radius: 8px;
  cursor: pointer;
  font: 510 15px var(--font-sans);
  letter-spacing: -0.165px;
  width: 100%;
  transition: background 120ms ease;
}
.cta:hover { background: var(--accent-hover); border-color: var(--accent-hover); }
.cta:disabled { opacity: 0.5; cursor: not-allowed; }
.status {
  margin-top: 16px;
  color: var(--text-tertiary);
  font: 400 13px var(--font-mono);
  min-height: 20px;
}
.status .step {
  display: inline-block;
  margin-right: 12px;
}
.status .step.done { color: var(--success, #10b981); }
.examples {
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid var(--border-subtle);
}
.examples-title {
  font-size: 12px;
  font-weight: 510;
  text-transform: uppercase;
  letter-spacing: 0.4px;
  color: var(--text-tertiary);
  margin-bottom: 12px;
}
.example-list { display: flex; flex-direction: column; gap: 6px; }
.example-list a {
  color: var(--text-secondary);
  text-decoration: none;
  font-size: 14px;
  padding: 8px 12px;
  border-radius: 6px;
  border: 1px solid transparent;
  cursor: pointer;
  transition: all 120ms ease;
  display: flex;
  align-items: center;
  gap: 8px;
}
.example-list a:hover {
  background: var(--surface-translucent);
  border-color: var(--border-standard);
  color: var(--text-primary);
}
.example-list a::before {
  content: '→';
  color: var(--text-quaternary);
  font-family: var(--font-mono);
}
footer {
  padding: 24px 32px;
  color: var(--text-quaternary);
  font: 400 12px var(--font-mono);
  text-align: center;
  border-top: 1px solid var(--border-subtle);
  position: relative;
  z-index: 1;
}
footer a { color: var(--text-tertiary); text-decoration: none; }
footer a:hover { color: var(--accent); }
@media (max-width: 600px) {
  h1 { font-size: 36px; letter-spacing: -0.704px; }
  .wrap { padding: 48px 20px 32px; }
  .form-card { padding: 18px; }
}
</style></head>
<body>
<div class="bg-glow"></div>
<div class="wrap">
  <div class="brand"><span class="logo">◈</span> Lumina · Visual Research Engine</div>
  <h1>Ask anything.<br>Get a research artifact.</h1>
  <p class="tagline">A <strong>7-agent pipeline</strong> decomposes your question, searches arxiv and the web, validates claims, writes a flowing article with citations, and renders an <strong>interactive concept map</strong> — all in a single shareable HTML page.</p>

  <div class="form-card">
    <label class="form-label" for="q">Your question / Pertanyaan kamu</label>
    <textarea id="q" placeholder="How does CRISPR-Cas9 actually edit DNA?&#10;Kenapa Rust lebih aman dari C++?&#10;Bagaimana cara kerja transformer di LLM?"></textarea>

    <label class="form-label" style="margin-top: 16px;">Depth</label>
    <div class="depth-row">
      <div class="depth-pill active" data-depth="flash">⚡ Flash<span class="duration">~20s · instant</span></div>
      <div class="depth-pill" data-depth="quick">Quick<span class="duration">~90s · with sources</span></div>
      <div class="depth-pill" data-depth="standard">Standard<span class="duration">~3 min · validated</span></div>
      <div class="depth-pill" data-depth="deep">Deep<span class="duration">~6 min · research-grade</span></div>
    </div>

    <label class="form-label" style="margin-top: 16px;">Language / Bahasa</label>
    <div class="depth-row" style="margin-bottom: 20px;">
      <div class="lang-pill active" data-lang="auto">Auto-detect</div>
      <div class="lang-pill" data-lang="en">English</div>
      <div class="lang-pill" data-lang="id">Bahasa Indonesia</div>
    </div>

    <button class="cta" id="go" onclick="research()">Research →</button>
    <div class="status" id="status"></div>
  </div>

  <div class="result-panel" id="resultPanel" style="display:none;">
    <div class="result-toolbar">
      <span class="result-label" id="resultLabel">Result</span>
      <div class="result-actions">
        <button class="result-btn" id="openTabBtn">Open in new tab ↗</button>
        <button class="result-btn" id="downloadBtn">Download .html ↓</button>
        <button class="result-btn" id="closeBtn">✕ Close</button>
      </div>
    </div>
    <iframe id="resultFrame" sandbox="allow-scripts allow-same-origin allow-popups"></iframe>
  </div>

  <div class="examples">
    <div class="examples-title">Example questions / Contoh pertanyaan</div>
    <div class="example-list">
      <a onclick="useExample(this)">Why does dark mode reduce eye strain?</a>
      <a onclick="useExample(this)">Bagaimana cara kerja CRISPR-Cas9 mengedit DNA?</a>
      <a onclick="useExample(this)">Kenapa Rust lebih aman dari C++?</a>
      <a onclick="useExample(this)">What is the difference between supervised and reinforcement learning?</a>
    </div>
  </div>
</div>
<footer>
  Lumina · powered by Xiaomi MiMo · <a href="https://github.com/2222anaktuyulBabi/lumina" target="_blank">github</a>
</footer>
<script>
let depth = 'flash';
let lang = 'auto';
document.querySelectorAll('.depth-pill').forEach(p => {
  p.addEventListener('click', () => {
    document.querySelectorAll('.depth-pill').forEach(x => x.classList.remove('active'));
    p.classList.add('active');
    depth = p.dataset.depth;
  });
});
document.querySelectorAll('.lang-pill').forEach(p => {
  p.addEventListener('click', () => {
    document.querySelectorAll('.lang-pill').forEach(x => x.classList.remove('active'));
    p.classList.add('active');
    lang = p.dataset.lang;
  });
});

function useExample(el) {
  document.getElementById('q').value = el.textContent;
  document.getElementById('q').focus();
}

let timerInt = null;
function startTimer(estSec) {
  let elapsed = 0;
  const status = document.getElementById('status');
  const stages = ['Decomposing question…', 'Searching arxiv + web…', 'Extracting facts…', 'Validating claims…', 'Writing article…', 'Building concept map…'];
  let stageIdx = 0;
  const stagePerSec = Math.max(15, estSec / stages.length);
  if (timerInt) clearInterval(timerInt);
  timerInt = setInterval(() => {
    elapsed++;
    stageIdx = Math.min(stages.length - 1, Math.floor(elapsed / stagePerSec));
    const m = Math.floor(elapsed / 60), s = elapsed % 60;
    const tstr = `${m}:${String(s).padStart(2,'0')}`;
    const dots = '.'.repeat((elapsed % 4) + 1);
    status.innerHTML = `<span class="step active">⠿ ${stages[stageIdx]}${dots}</span> <span style="opacity:0.5">elapsed ${tstr} · est ${Math.round(estSec)}s</span>`;
  }, 1000);
}
function stopTimer() {
  if (timerInt) { clearInterval(timerInt); timerInt = null; }
}

async function research() {
  const q = document.getElementById('q').value.trim();
  if (!q) {
    document.getElementById('q').focus();
    return;
  }
  const btn = document.getElementById('go');
  const status = document.getElementById('status');
  const panel = document.getElementById('resultPanel');
  panel.style.display = 'none';
  btn.disabled = true;
  btn.textContent = 'Researching…';
  const estSec = depth === 'flash' ? 20 : depth === 'quick' ? 90 : depth === 'deep' ? 360 : 200;
  startTimer(estSec);

  try {
    const r = await fetch('/api/research', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify({ question: q, depth, lang })
    });
    stopTimer();
    if (!r.ok) {
      let err = 'HTTP ' + r.status;
      try { const j = await r.json(); err += ' — ' + (j.detail || ''); } catch(e) {}
      status.innerHTML = '<span class="step" style="color:#ef4444">✗ ' + err + '</span>';
      btn.disabled = false;
      btn.textContent = 'Research →';
      return;
    }
    const html = await r.text();

    // Render inline in iframe (works on mobile, no popup block)
    const frame = document.getElementById('resultFrame');
    const blob = new Blob([html], {type: 'text/html'});
    const url = URL.createObjectURL(blob);
    frame.src = url;

    document.getElementById('resultLabel').textContent = 'Result · ' + q.slice(0, 60) + (q.length > 60 ? '…' : '');
    panel.style.display = 'block';
    panel.scrollIntoView({behavior: 'smooth', block: 'start'});

    document.getElementById('openTabBtn').onclick = () => window.open(url, '_blank');
    document.getElementById('downloadBtn').onclick = () => {
      const a = document.createElement('a');
      a.href = url;
      a.download = 'lumina-' + q.slice(0,40).replace(/[^a-z0-9]+/gi, '-').toLowerCase() + '.html';
      document.body.appendChild(a);
      a.click();
      a.remove();
    };
    document.getElementById('closeBtn').onclick = () => {
      panel.style.display = 'none';
      URL.revokeObjectURL(url);
      frame.src = 'about:blank';
    };

    status.innerHTML = '<span class="step done">✓ Done</span>';
  } catch(e) {
    stopTimer();
    status.innerHTML = '<span class="step" style="color:#ef4444">✗ ' + e.message + '</span>';
  } finally {
    btn.disabled = false;
    btn.textContent = 'Research →';
  }
}

document.getElementById('q').addEventListener('keydown', (e) => {
  if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') research();
});
</script>
</body></html>"""


@app.post("/api/research", response_class=HTMLResponse)
async def api_research(req: ResearchRequest):
    """Run the pipeline and return the rendered HTML artifact."""
    result = await pipeline.run(req.question, depth=req.depth, lang=req.lang)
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
