# llm-streaming-starter

> **A production-ready FastAPI starter for streaming LLM responses across providers — DeepSeek · Claude · OpenAI · Gemini.**

Token-by-token SSE streaming, Redis-backed completion cache, vanilla-JS demo UI, Dockerized. Switch providers by changing one environment variable — no code edits.

- **Live demo:** `[DEPLOYED_URL_TBD]`
- **License:** MIT
- **Python:** 3.12+

---

## Why this exists

If you've built an LLM feature, you've probably written the same boilerplate three times: an SSE endpoint, a streaming client, a cache, a provider abstraction. This repo is that boilerplate, extracted from a production system and trimmed to the essentials.

It is deliberately small (under ~800 lines of Python) and deliberately framework-light on the frontend (no React, no build step) so you can read the whole thing in 20 minutes and graft it into your stack.

---

## Architecture

```mermaid
flowchart LR
    subgraph Browser
        UI["Vanilla HTML/CSS/JS"]
    end

    subgraph Server["FastAPI"]
        API["SSE endpoints"]
        LLM["LiteLLM router"]
        CACHE["Redis cache<br/>(24h TTL)"]
    end

    subgraph Providers["LLM providers"]
        DS[DeepSeek]
        CL[Claude]
        OA[OpenAI]
        GM[Gemini]
    end

    REDIS[(Redis)]

    UI -->|POST + SSE| API
    API <--> CACHE
    CACHE <--> REDIS
    API --> LLM
    LLM --> DS
    LLM --> CL
    LLM --> OA
    LLM --> GM
```

LiteLLM is the single integration point — it normalizes the SDKs of every major provider behind one async API. Swapping providers is an env var change.

### Token-by-token streaming

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant F as FastAPI
    participant L as LiteLLM
    participant P as Provider

    U->>F: POST /api/summarize
    F->>L: acompletion(stream=True)
    L->>P: open stream
    loop tokens
        P-->>L: chunk
        L-->>F: delta.content
        F-->>U: data: <token>\n\n
    end
    F-->>U: data: [DONE]\n\n
```

Full sequence diagrams (including the cache-hit path) are in [docs/architecture.md](docs/architecture.md).

---

## Quick start

### 1. Local Python (uvicorn)

```bash
git clone <this-repo> && cd llm-streaming-starter
python3.12 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

cp .env.example .env
# edit .env — set LLM_API_KEY for your chosen provider

# optional: start Redis locally for caching
# docker run -d --name redis -p 6379:6379 redis:7-alpine

uvicorn app.main:app --reload
# → http://localhost:8000/         (demo UI)
# → http://localhost:8000/docs     (OpenAPI)
```

### 2. Docker Compose (app + Redis)

```bash
cp .env.example .env
# set LLM_API_KEY (and LLM_MODEL if you want a non-default provider)

docker compose up --build
# → http://localhost:8000/
```

### 3. Deploy notes

- **Alibaba Cloud (recommended for DeepSeek)** — DeepSeek is hosted in China; co-locating in `cn-hangzhou` or `cn-shanghai` keeps first-token latency under 500ms. Push the Docker image to ACR, deploy via Container Service for Kubernetes (ACK) or Serverless App Engine (SAE), and attach an Alibaba Cloud Redis instance via `REDIS_URL`.
- **AWS** — `us-east-1` is fine for Claude / OpenAI / Gemini. Build with `docker buildx build --platform linux/amd64`, push to ECR, deploy to ECS Fargate or App Runner. Use ElastiCache for Redis. Public ALB → port 8000; SSE is just `text/event-stream` so no special config is needed beyond disabling response buffering (`Cache-Control: no-cache`).
- **Render** — point a Web Service at this repo. Set `LLM_API_KEY` + `LLM_MODEL` in the dashboard. Add a Render Redis add-on and copy its URL into `REDIS_URL`.
- **Fly.io** — `fly launch` reads the `Dockerfile` directly. `fly redis create` for the cache. Pick a region close to your provider region (e.g. `nrt` for DeepSeek, `iad` for OpenAI).

---

## Configuration

All config is via env vars (see [.env.example](.env.example)). The only required one is the API key for whichever provider you pick.

| Var | Default | Notes |
| --- | --- | --- |
| `LLM_MODEL` | `deepseek/deepseek-chat` | `<provider>/<model>` — LiteLLM format. |
| `LLM_API_KEY` | _(empty)_ | Provider key. LiteLLM also falls back to standard env vars (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, …) if this is empty. |
| `LLM_API_BASE` | _(empty)_ | Override endpoint — mainly for Ollama / local proxies. |
| `LLM_TIMEOUT` | `120` | Seconds. |
| `LLM_MAX_TOKENS` | `1024` | Per request. |
| `REDIS_URL` | `redis://localhost:6379/0` | If unreachable, the app runs without cache (logs a warning). |
| `CACHE_TTL_SECONDS` | `86400` | 24h. |
| `CACHE_ENABLED` | `true` | Set to `false` to bypass Redis entirely. |
| `CORS_ORIGINS` | `["http://localhost:8000"]` | JSON array. |

### Supported providers (out of the box)

| `LLM_MODEL` value                       | Provider  | Notes                              |
| --------------------------------------- | --------- | ---------------------------------- |
| `deepseek/deepseek-chat` (default)      | DeepSeek  | Cheap; Asia-hosted.                |
| `anthropic/claude-haiku-4-5-20251001`   | Anthropic | Low latency; recommended fallback. |
| `openai/gpt-4o-mini`                    | OpenAI    | Balanced.                          |
| `gemini/gemini-1.5-flash`               | Google    | Cheap; fast in US/EU.              |

LiteLLM supports 100+ models — anything in its catalog works without code changes.

---

## Cost comparison

Rough public per-1M-token pricing as of early 2026 — **always verify with the provider before relying on this**.

| Model                       | Input ($/1M)  | Output ($/1M) | Median first-token from US/EU | Notes                       |
| --------------------------- | ------------- | ------------- | ----------------------------- | --------------------------- |
| `deepseek-chat`             | ~$0.27        | ~$1.10        | 2–4s                          | Cheapest; Asia-hosted.      |
| `gemini-1.5-flash`          | ~$0.075       | ~$0.30        | <1s                           | Lowest cost in US/EU.       |
| `gpt-4o-mini`               | ~$0.15        | ~$0.60        | <1s                           | Balanced quality/cost.      |
| `claude-haiku-4-5`          | ~$1.00        | ~$5.00        | <1s                           | Best low-latency tradeoff.  |

_Numbers are approximate — pricing pages change weekly._

---

## Why default to DeepSeek?

DeepSeek is the lowest-cost serious model on the market right now, by a wide margin. For batch / background workloads or cost-sensitive SaaS, it's the obvious default.

The catch: **DeepSeek's API is hosted in China**. From US or EU clients you'll typically see 2–4s first-token latency on the cold path — fine for "generate a report" style flows where the user is happy to watch tokens stream in, but noticeable for interactive chat.

**If first-token latency matters more than per-token cost**, switch to `anthropic/claude-haiku-4-5-20251001` — it's still cheap, has globally distributed inference, and routinely streams the first token in under 500ms.

```bash
# In .env:
LLM_MODEL=anthropic/claude-haiku-4-5-20251001
LLM_API_KEY=sk-ant-...
```

That's the whole change.

---

## Use cases

- **AI SaaS backends** — drop in the SSE endpoints, swap the prompts, ship.
- **Internal AI tools** — summarize tickets, generate release notes, translate docs.
- **Multi-LLM eval / A-B testing** — flip `LLM_MODEL` per deployment, compare cost / quality / latency.
- **Cost optimization** — start on DeepSeek, fall back to Claude per request type by setting `LLM_MODEL` in a sidecar router.

---

## Testing

```bash
pytest
```

Tests use `pytest-asyncio` and mock `litellm.acompletion` — no real API keys required. The mock asserts that the `model` kwarg actually reflects `LLM_MODEL`, so the "no code change to switch providers" guarantee is regression-tested.

---

## Project layout

```
llm-streaming-starter/
├── app/
│   ├── api/
│   │   ├── _sse.py            # shared SSE framing + cache-aware streaming
│   │   ├── summarize.py       # POST /api/summarize
│   │   ├── generate.py        # POST /api/generate-marketing
│   │   └── translate.py       # POST /api/translate
│   ├── services/
│   │   ├── llm.py             # LiteLLM async wrapper
│   │   └── cache.py           # Redis cache, 24h TTL
│   ├── config.py              # pydantic-settings
│   ├── models.py              # Pydantic v2 request/response
│   └── main.py                # FastAPI app + static mount
├── static/                    # vanilla HTML/CSS/JS — no build step
├── docs/architecture.md       # Mermaid sequence diagrams
├── tests/                     # pytest, mocked LiteLLM
├── Dockerfile
├── docker-compose.yml
└── pyproject.toml
```

---

## Where this came from

This repo was extracted from a private race-aggregation platform's AI recommendation backend — currently using LiteLLM + Celery + Claude Haiku to generate batch insights for ~300 endurance events (marathon / trail / triathlon). The original system uses PostgreSQL for cached AI insights and Celery for off-request batch generation; this starter swaps Postgres for Redis (simpler), drops Celery (most starter use cases don't need it), and keeps the LiteLLM + streaming surface that turned out to be the most reusable part.

---

## License

MIT — see [LICENSE](LICENSE).
