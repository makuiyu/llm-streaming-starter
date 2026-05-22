# Architecture

## Component overview

```mermaid
flowchart LR
    subgraph Browser
        UI["Vanilla HTML/CSS/JS<br/>(static/index.html)"]
    end

    subgraph Server["FastAPI app"]
        API["SSE endpoints<br/>/api/summarize<br/>/api/generate-marketing<br/>/api/translate"]
        SSE["SSE framing layer<br/>app/api/_sse.py"]
        LLM["LiteLLM wrapper<br/>app/services/llm.py"]
        CACHE["Redis cache<br/>app/services/cache.py"]
    end

    subgraph Providers["LLM providers (selected by env LLM_MODEL)"]
        DS[DeepSeek]
        CL[Anthropic Claude]
        OA[OpenAI]
        GM[Google Gemini]
    end

    REDIS[(Redis<br/>24h TTL)]

    UI -->|fetch POST| API
    API --> SSE
    SSE -->|check key| CACHE
    CACHE <--> REDIS
    SSE -->|miss| LLM
    LLM --> DS
    LLM --> CL
    LLM --> OA
    LLM --> GM
    LLM -->|tokens| SSE
    SSE -->|data: token| UI
```

## Streaming sequence — cache miss

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser (app.js)
    participant F as FastAPI route
    participant C as Redis cache
    participant L as LiteLLM
    participant P as Provider (e.g. DeepSeek)

    U->>F: POST /api/summarize { text, style }
    F->>C: GET sha256(prompt+model)
    C-->>F: nil (miss)
    F->>L: acompletion(stream=True, model=$LLM_MODEL)
    L->>P: HTTPS stream open
    loop while tokens arrive
        P-->>L: chunk
        L-->>F: delta.content
        F-->>U: data: <token>\n\n
    end
    F->>C: SET sha256(prompt+model) → full text, EX 86400
    F-->>U: data: [DONE]\n\n
```

## Streaming sequence — cache hit

```mermaid
sequenceDiagram
    autonumber
    participant U as Browser
    participant F as FastAPI route
    participant C as Redis cache

    U->>F: POST /api/summarize { text, style }
    F->>C: GET sha256(prompt+model)
    C-->>F: cached text
    F-->>U: data: <full text>\n\n
    F-->>U: data: [DONE]\n\n
```

## SSE wire format

Each token (or cached full response) is one event:

```
data: <token>\n\n
```

Stream terminator:

```
data: [DONE]\n\n
```

Multi-line content has embedded `\n` characters escaped as the literal
two characters `\n` to keep one event per token; the client unescapes them.

## Provider routing

`app/services/llm.py` passes `settings.llm_model` directly to
`litellm.acompletion(model=...)`. LiteLLM dispatches based on the
`<provider>/<model>` prefix, so:

| Env value (`LLM_MODEL`)              | Provider  |
| ------------------------------------ | --------- |
| `deepseek/deepseek-chat` (default)   | DeepSeek  |
| `anthropic/claude-haiku-4-5-...`     | Anthropic |
| `openai/gpt-4o-mini`                 | OpenAI    |
| `gemini/gemini-1.5-flash`            | Google    |

Switching providers requires **no code changes** — only `LLM_MODEL` and the
matching API key.

## Cache key design

```
key   = "llm:cache:" + sha256(model + "\x00" + prompt).hexdigest()
value = full assembled completion text
TTL   = 86400 seconds (24h, configurable via CACHE_TTL_SECONDS)
```

The cache stores the **completed** response, not the chunked stream. On a hit
we emit the cached text as a single SSE event. Token-by-token replay would
require storing every chunk timestamp; not worth the complexity for the
typical "show me the answer faster" win.
