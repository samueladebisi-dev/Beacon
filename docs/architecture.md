# Architecture

```mermaid
flowchart LR
  U[Browser: React app] -->|JWT, JSON / SSE| API[FastAPI]
  API --> AUTH[Auth + roles + rate limit]
  API --> ING[Ingestion service]
  API --> ASK[Assistant]
  ING -->|validate, extract, clean, chunk, screen| DB[(SQL database)]
  ING -->|rebuild| IDX[Search index: BM25 + FAISS]
  ASK --> IDX
  ASK --> GEN{Generator}
  GEN --> EXT[Extractive default]
  GEN --> LLM[Anthropic / OpenAI-compatible]
  ASK --> DB
  API --> EVAL[Evaluation runner] --> ASK
  EVAL --> DB
```

One process serves the API and (in the Docker image) the built web app. Documents, versions, chunks, conversations,
evaluation runs and logs live in SQL (SQLite for development, Postgres in Compose). The search index is rebuilt from the
active chunks in the database whenever a document changes and is cached in memory and under `data/`.

## Answer flow

```mermaid
sequenceDiagram
  participant C as Client
  participant A as Assistant
  participant R as Retrieval
  participant G as Generator
  C->>A: question + history
  A->>R: reformulate, BM25 + dense, fuse, rerank
  R-->>A: passages with scores
  alt best rerank score below threshold
    A-->>C: refusal, no sources
  else
    A->>G: top passages (as data)
    G-->>A: answer with [n] citations
    A->>A: grounding check (numbers, term support)
    alt LLM answer ungrounded or provider down
      A->>G: extractive fallback
    end
    A-->>C: answer, sources + supporting sentences, trace
  end
```

## Security

- Passwords hashed with bcrypt; JWT (HS256) with expiry; the secret is mandatory in production and ephemeral in development.
- Roles: `admin` (upload, edit, delete, evaluation, admin pages) and `agent` (ask, read). Enforced per route on the server.
- Login returns one message for unknown user and wrong password and compares against a dummy hash for unknown users.
- Uploads: extension allow-list, size cap, content sniffing (a `.pdf` that is not a PDF is rejected), duplicate rejection.
- Documents are untrusted: instruction-like passages are quarantined at ingestion, retrieved text is sent to an LLM inside
  delimiters declared as data, delimiter look-alikes are stripped, and an LLM answer is checked against the passages.
- Rate limits per client on login and chat. Errors never include stack traces; each carries a request id.
- Secrets only from environment variables; `.env` is git-ignored; the config endpoint reports whether a key is set, never its value.
