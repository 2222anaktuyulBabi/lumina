# 🌟 Lumina

**Visual Research Engine — turn any question into a self-contained interactive HTML artifact.**

![Lumina](https://img.shields.io/badge/AI-MiMo%20v2.5-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Pipeline](https://img.shields.io/badge/agents-7-orange)

## What is Lumina?

You ask a question. Lumina returns a **standalone HTML file** containing:

- A long-form narrative article with inline citations
- An interactive D3 force-graph concept map (drag, zoom, click → highlight related)
- Mermaid diagrams auto-generated from the synthesis
- An embedded Q&A chat that knows the article context
- A reliability matrix flagging contradicted claims

It's Wikipedia, custom-written for your exact question, in 60 seconds.

## 🧠 Why It Burns Tokens

Lumina runs a **7-agent reasoning pipeline** for every question:

1. **Decomposer** — splits the question into 5-10 sub-questions
2. **Researcher × N** (parallel) — searches arXiv + web per sub-question
3. **Extractor** — pulls facts, claims, citations from sources
4. **Validator** — cross-references claims, flags contradictions
5. **Narrator** — writes the long-form article with citations
6. **Visualizer** — generates concept-map JSON + Mermaid diagram specs
7. **Compiler** — renders the standalone HTML artifact

A typical run with 8 sub-questions and 5 sources each consumes 80-200K tokens.
Daily usage by a research team easily hits 5-20M tokens.

## 🏗️ Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                          Lumina Core                         │
└──────────────────────────────────────────────────────────────┘
                                │
        ┌───────────────────────┼───────────────────────┐
        │                       │                       │
   ┌────▼─────┐           ┌─────▼──────┐         ┌──────▼──────┐
   │ Decomposer│           │ Researcher │         │  Extractor  │
   │ (Agent 1) │           │ × N        │         │ (Agent 3)   │
   └────┬──────┘           └─────┬──────┘         └──────┬──────┘
        │                        │                       │
        └────────────────────────┼───────────────────────┘
                                 │
                  ┌──────────────▼──────────────┐
                  │    Source Fetchers          │
                  │  arXiv · DuckDuckGo HTML    │
                  └──────────────┬──────────────┘
                                 │
        ┌────────────────────────┼────────────────────────┐
        │                        │                        │
   ┌────▼────────┐         ┌─────▼──────┐          ┌──────▼──────┐
   │ Validator   │         │ Narrator   │          │ Visualizer  │
   │ (Agent 4)   │         │ (Agent 5)  │          │ (Agent 6)   │
   └─────────────┘         └────────────┘          └─────────────┘
                                 │
                          ┌──────▼──────┐
                          │  Compiler   │
                          │ (Agent 7)   │
                          │ → HTML out  │
                          └─────────────┘
```

## 🚀 Quick Start

### Install

```bash
pip install -r requirements.txt
cp .env.example .env  # add your MiMo API key
```

### CLI

```bash
# One-shot
lumina ask "How does CRISPR-Cas9 actually edit DNA?" -o output/crispr.html

# Open in browser
xdg-open output/crispr.html
```

### Server (interactive UI)

```bash
uvicorn lumina.server:app --reload --port 8000
# Visit http://localhost:8000
```

### API

```bash
curl -X POST http://localhost:8000/api/research \
  -H "Content-Type: application/json" \
  -d '{"question": "What is the state of fusion energy in 2026?", "depth": "deep"}'
```

## 📡 API

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/research` | Run the 7-agent pipeline, return HTML artifact |
| POST | `/api/chat` | Q&A against an existing artifact context |
| GET  | `/api/jobs/{id}` | Poll job status (deep mode) |
| GET  | `/api/stats` | Token usage, runs, cost |

## ⚙️ Config

```env
MIMO_API_KEY=xmm_...
MIMO_BASE_URL=https://api.xiaomimimo.com/v1
MIMO_MODEL=mimo-v2.5-pro
DEPTH=standard       # quick | standard | deep
MAX_SOURCES_PER_SUBQ=5
DAILY_TOKEN_BUDGET=5000000
```

## 🎨 Output Anatomy

Every artifact is a single self-contained HTML file with:

- **Header**: question, timestamp, sources count, reliability score
- **Article body**: long-form narrative, ~1500-3500 words, inline `[N]` citations
- **Concept Map**: D3 force-directed graph, ~15-40 nodes
- **Diagrams**: 1-3 Mermaid diagrams (sequence, flowchart, or graph)
- **Citations Panel**: numbered references with URLs and reliability tags
- **Q&A Chat**: embedded widget posting to `/api/chat` (works only when server is up)

## 📦 Project Layout

```
lumina/
├── lumina/
│   ├── agents/         # 7 agent modules
│   ├── sources/        # arxiv + ddg fetchers
│   ├── renderer/       # HTML compiler + templates
│   ├── client.py       # MiMo OpenAI-compat client
│   ├── pipeline.py     # orchestrator
│   ├── cli.py          # CLI entrypoint
│   └── server.py       # FastAPI app
├── examples/           # sample artifact HTML files
├── tests/
└── README.md
```

## 🛡️ License

MIT
