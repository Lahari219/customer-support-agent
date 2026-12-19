# Customer Support Agent — Backend

FastAPI + LangGraph autonomous AI customer support backend evolved from **Cartify**'s Voice + Emotion AI architecture, integrated with:

- **Groq LLM** (`langchain-groq`, default `openai/gpt-oss-120b`; or `openai/gpt-oss-20b` for ultra-low latency — replaces deprecated `llama-3.3-70b-versatile`) for fast responses
- **SerpAPI** (`serpapi`) for live carrier alerts, product troubleshooting, and web search
- **ElevenLabs API ("Labs API")** (`elevenlabs`) for Speech-to-Text (`scribe_v2`) and Text-to-Speech (`eleven_multilingual_v2`)
- **Vectorize Hindsight** (`hindsight-client`) for persistent customer memory (`aretain`, `arecall`, `areflect`) with automatic local JSON fallback
- **SQLAlchemy + SQLite** (zero setup; swap `DATABASE_URL` to PostgreSQL/Supabase in production)

## Quick Start

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with GROQ_API_KEY, SERPAPI_KEY, ELEVENLABS_API_KEY, and HINDSIGHT_BASE_URL
uvicorn app.main:app --reload --port 8000
```

Interactive OpenAPI docs: `http://localhost:8000/docs`

> **Zero-Key Demo Mode:** Even before adding API keys or starting Hindsight, every endpoint runs cleanly using deterministic fallbacks and local JSON memory persistence under `./data/hindsight_fallback.json`.

## Docker Compose (with local Hindsight server)

```bash
cp .env.example .env
docker compose up --build
```

## Run Smoke Tests

```bash
pytest -v
```
