<div align="center">

# Beacon

### Answers from your docs. Cites the evidence. Knows when to say no.

A documentation-grounded support assistant that helps customer-support teams answer questions from their own help articles, with sentence-level sources and a clear refusal when the documentation is not enough.

[![CI](https://img.shields.io/github/actions/workflow/status/samueladebisi-dev/beacon-support/ci.yml?branch=main&label=CI)](https://github.com/samueladebisi-dev/beacon-support/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-18-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-5.7-3178C6?logo=typescript&logoColor=white)

[Architecture](docs/architecture.md) · [RAG pipeline](docs/rag-pipeline.md) · [Evaluation](docs/evaluation.md) · [API reference](docs/api.md)

<br>

<img src="docs/assets/assistant-answer.png" alt="Beacon answering a question with cited sources and a retrieval trace" width="900">

</div>

---

## What is Beacon?

Beacon is a web application for support agents and the people who manage a company's help centre. An agent asks a question in plain language; Beacon searches the organisation's approved help articles, returns an answer supported by those documents, and shows the sentence behind it.

When the knowledge base does not contain enough evidence, Beacon says so instead of making up a policy, price, or promise. It also helps administrators spot questions the documentation cannot answer, turning them into knowledge-base improvements.

**Who it is for**

- **Support agents** who need reliable answers without manually searching through several help articles.
- **Support and documentation administrators** who manage the knowledge base, inspect retrieval, and evaluate answer quality.
- **Developers and AI engineers** exploring grounded question answering, retrieval evaluation, and practical RAG safeguards.

> **Demo data:** The included company, *Cobalt*, and its 12 help articles are fictional sample data created for this project.

## Screenshots

### A cited answer

Every answer shows the article, the section and the exact sentence it relied on, plus a *How this answer was found* panel with the retrieval trace.

<img src="docs/assets/assistant-answer.png" alt="Assistant showing a cited answer with sources and the retrieval trace" width="900">

### A refusal when the docs cannot answer

If the best match is below the confidence threshold, Beacon refuses and points to the closest articles instead of guessing.

<img src="docs/assets/assistant-refusal.png" alt="Assistant refusing to answer a question the documentation does not cover" width="900">

### Dashboard

Question volume, answer rate, latency, the most cited articles, and the questions the documentation could not answer.

<img src="docs/assets/dashboard.png" alt="Dashboard with question volume, answer rate, latency, most cited articles and unanswered questions" width="900">

### Evaluation

Run the benchmark from the browser, compare retrieval modes, and inspect failure causes and individual failed cases.

<img src="docs/assets/evaluation.png" alt="Evaluation page with accuracy, retrieval metrics, accuracy by question type and failure causes" width="900">

### Knowledge base

Read each article, see how it was chunked and embedded, and manage versions.

<img src="docs/assets/knowledge.png" alt="Knowledge base page with a document open" width="900">

*The dashboard figures use generated demo traffic (marked `is_demo` in the database).*

## How it works

The diagram shows the path from an uploaded help article to a cited answer. The default setup runs locally and uses an extractive answer generator.

```mermaid
flowchart TD
    A[Upload help articles] --> B[Validate, extract and clean]
    B --> C[Heading-aware chunking]
    C --> D[Prompt-injection screening]
    D --> E[(Document and chunk store)]
    E --> F[BM25 index]
    E --> G[Local TF-IDF + SVD embeddings<br/>FAISS index]

    Q[Agent asks a question] --> R[Conversation-aware query rewrite]
    R --> H[BM25 candidates]
    R --> I[Dense candidates]
    H --> J[Reciprocal rank fusion]
    I --> J
    J --> K[Feature reranker]
    K --> L{Confidence gate}
    L -->|Not enough evidence| M[Refusal + closest articles]
    L -->|Enough evidence| N[Extractive generator<br/>Optional LLM provider]
    N --> O[Grounding check + fallback]
    O --> P[Answer + sentence citations + retrieval trace]
```

### Example

**Question**

> How long is the password reset link valid?

**Answer**

> The link is valid for 60 minutes and can be used only once. [1]

**Evidence shown to the agent**

> [1] *Resetting a forgotten password*, Request a reset link: "The link is valid for 60 minutes and can be used only once."

## Why Beacon?

| Capability | What it means in practice |
|---|---|
| **Evidence-backed answers** | Answers include the help article and supporting sentence, so agents can check the source. |
| **Refusal instead of guessing** | A confidence gate and support check return a refusal when the knowledge base does not justify an answer. |
| **Inspectable retrieval** | Agents can open the retrieval trace; administrators can search chunks and preview embedding information. |
| **Knowledge-base management** | Upload, version, reprocess, inspect, and remove documents from one interface. |
| **Evaluation built in** | Run a benchmark, compare retrieval modes, inspect failure categories, and review individual failed cases. |
| **Safety controls** | Upload validation, prompt-injection screening, role-based access, rate limits, and a grounding check for optional LLM answers. |

## Features

### For support agents

- Ask questions in natural language and continue multi-turn conversations.
- Review saved conversation history and delete conversations.
- See source articles and the sentence supporting each answer.
- Inspect confidence, latency, and the retrieval trace behind an answer.
- Give thumbs-up or thumbs-down feedback on answers.
- Receive a clear refusal and the closest matching articles when the system cannot support an answer.

### For administrators

- Upload PDF, DOCX, TXT, and Markdown knowledge articles.
- Validate file type and content, enforce an upload-size limit, and detect duplicate documents.
- Manage document versions, reprocess documents, and inspect processing status and logs.
- Inspect chunks, preview embedding details, and test what the assistant would retrieve for a search query.
- View dashboard metrics, frequently cited articles, and questions the documentation could not answer.
- Run and compare benchmark evaluations.
- Review application health, configuration status, audit events, processing logs, and error logs.

### Under the hood

- **Hybrid retrieval:** BM25 and dense retrieval using FAISS, combined with reciprocal rank fusion and a feature-based reranker.
- **Retrieval experiments:** four modes: `bm25`, `dense`, `hybrid`, and `hybrid_rerank`.
- **Conversation-aware search:** rule-based query rewriting helps short follow-up questions keep their context.
- **Extractive generation by default:** the local default selects sentences from retrieved documents rather than composing new facts.
- **Optional LLM providers:** Anthropic and OpenAI-compatible endpoints can be configured for answer phrasing, with grounding checks and extractive fallback.
- **Prompt-injection screening:** suspicious document chunks are quarantined during ingestion and excluded from retrieval.
- **Application security:** bcrypt password hashing, expiring JWTs, admin/agent roles, request validation, rate limiting, and audit logging.

## Quick start

Run Beacon locally with the default extractive generator. The local setup uses SQLite; no external LLM API key is required.

### Requirements

- Python **3.12 or later**
- Node.js **20 or later**
- `npm` and `make`
- A Linux, macOS, or WSL terminal (the Makefile uses a POSIX-style virtual-environment path)

### 1. Clone the repository

```bash
git clone https://github.com/samueladebisi-dev/beacon-support.git
cd beacon-support
```

### 2. Set a local admin password and JWT secret

```bash
export BEACON_ADMIN_PASSWORD='change-this-to-a-strong-local-password'
export BEACON_JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
```

The seed command creates the development admin and agent accounts with the password you set above. The JWT secret keeps sessions stable across local restarts; in production it must be set explicitly.

### 3. Install dependencies and seed the sample knowledge base

```bash
make setup
make seed
```

This installs the Python and frontend dependencies, creates the database, seeds the demo users, and ingests the 12 Cobalt help articles.

### 4. Start the application

Open two terminal windows in the repository directory.

**Terminal 1: API**

```bash
make run
```

**Terminal 2: web application**

```bash
make web
```

Open the application at **http://localhost:5173**. The interactive API documentation is at **http://localhost:8000/docs**.

### Sign in

| Account | Email | Access |
|---|---|---|
| Administrator | `admin@beacon.demo` | Knowledge-base management, evaluations, dashboard, and admin tools |
| Support agent | `agent@beacon.demo` | Ask questions, view documents, and review conversations |

Use the password you set in `BEACON_ADMIN_PASSWORD`. These are development accounts, not production identities.

> The Evaluation page and the dashboard's benchmark card stay empty until you click **Run benchmark** once.

## Configuration

Beacon reads settings from environment variables with the `BEACON_` prefix. The local default uses SQLite and the extractive generator, so an LLM key is optional.

| Variable | Purpose | Default / guidance |
|---|---|---|
| `BEACON_ENV` | Runtime environment | `development`; use `production` for deployment settings. |
| `BEACON_JWT_SECRET` | Signs authentication tokens | Generated automatically in development if omitted; **required in production**. |
| `BEACON_ADMIN_PASSWORD` | Password used when seeding development accounts | Set your own strong value before running `make seed`. |
| `BEACON_DATABASE_URL` | SQL database connection | SQLite database under `backend/data/` by default. |
| `BEACON_LLM_PROVIDER` | Answer generator | `extractive` by default; `anthropic` and `openai` are optional providers. |
| `BEACON_LLM_API_KEY` | Optional provider credential | Required only when using a hosted LLM provider. Keep it out of source control. |
| `BEACON_LLM_MODEL` | Model name for the selected provider | Set to a model supported by the provider you configure. |
| `BEACON_LLM_BASE_URL` | Optional OpenAI-compatible API base URL | Set only when using a compatible endpoint that needs a custom URL. |
| `BEACON_CORS_ORIGINS` | Allowed browser origins | Defaults to the local frontend origins. |

The Docker Compose setup also reads `POSTGRES_PASSWORD` from the sample environment file. Docker Compose and PostgreSQL are included but have not yet been verified end to end. See [`.env.example`](.env.example) and [Deployment](docs/deployment.md) before configuring a deployment.

**Security note:** Never commit `.env`, API keys, database passwords, or JWT secrets. When no JWT secret is supplied in development, an ephemeral one is generated and tokens stop working after a restart.

## Evaluation and measured results

Beacon includes a **106-question benchmark** built around the 12 fictional Cobalt help articles, with a 31-question development split and a 75-question held-out test split. The default configuration is fully local: TF-IDF + SVD embeddings and the extractive generator. The refusal threshold was chosen on the development split only.

| Test-split metric | Result |
|---|---:|
| Correct article appears in the top 5 | **97.1%** |
| Mean reciprocal rank (MRR) | **0.946** |
| Normalized discounted cumulative gain (nDCG) | **0.925** |
| Answer accuracy across the 75 test questions | **56.0%** |
| Accuracy on direct factual questions (40 questions, all splits) | **87.5%** |
| Faithfulness with the extractive generator | **100%** |
| Refusal F1 | **0.42** |

These numbers need context:

- **Retrieval is stronger than answer composition.** Beacon usually finds the relevant article, but the extractive generator struggles with paraphrased, multi-step, and multi-document questions because it selects sentences rather than reasoning across them.
- **100% faithfulness is not proof of correctness.** The default generator quotes source text, so it cannot invent wording or numbers. That does not mean every selected sentence fully answers the question.
- **Refusal calibration needs work.** Refusal F1 is 0.42: the run wrongly refused 8 answerable questions and answered 3 unsupported ones.
- **The benchmark is small and written by the project author.** It is useful for reproducible development comparisons, not evidence of production-level performance. With only 12 articles, all four retrieval modes score within noise of each other.

Run the evaluation locally:

```bash
make eval
```

See [the evaluation report](docs/evaluation.md) for the full methodology, per-mode results, and failure analysis.

## Technology stack

| Area | Technologies |
|---|---|
| Frontend | React 18, TypeScript, Vite, React Router |
| Styling and UI | Tailwind CSS, lucide-react |
| Charts | Recharts |
| Backend | Python 3.12+, FastAPI, Uvicorn, Pydantic v2 |
| Persistence | SQLAlchemy 2, Alembic, SQLite by default; PostgreSQL configuration included |
| Retrieval | BM25 (`rank-bm25`), FAISS, scikit-learn TF-IDF + Truncated SVD |
| Generation | Extractive generator by default; optional Anthropic and OpenAI-compatible providers via HTTPX |
| Document processing | pypdf, python-docx |
| Authentication | bcrypt, PyJWT |
| Testing | pytest, Vitest, React Testing Library |
| Developer tooling | Make, Dockerfile, Docker Compose, GitHub Actions |

The default dense-retrieval representation is a local TF-IDF + truncated-SVD (LSA) model indexed with FAISS. It is **not** a hosted vector database or a neural embedding service. An optional sentence-transformers path exists in the code but is not part of the default installation and has not been verified.

## Project structure

```text
beacon-support/
├── backend/
│   ├── app/
│   │   ├── api/           # FastAPI routes: auth, chat, documents, admin, evaluation
│   │   ├── services/      # Ingestion, retrieval, chunking, grounding, evaluation
│   │   ├── providers/     # Extractive, Anthropic, and OpenAI-compatible generators
│   │   └── ...            # Configuration, models, security, database, logging
│   ├── alembic/           # Database migrations
│   ├── scripts/           # Seed, benchmark, and evaluation commands
│   └── tests/             # Backend tests
├── frontend/
│   └── src/
│       ├── components/    # Shared UI and answer components
│       └── pages/         # Dashboard, Assistant, Knowledge, Evaluation, Admin
├── datasets/
│   ├── kb/                # 12 fictional Cobalt help articles
│   └── benchmark/         # 106-question benchmark dataset
├── benchmarks/            # Stored evaluation output
├── docs/                  # Architecture, API, evaluation, deployment, limitations
├── .github/workflows/     # GitHub Actions CI workflow
├── Dockerfile
├── docker-compose.yml
├── Makefile
└── README.md
```

## Documentation

| Guide | Description |
|---|---|
| [Architecture](docs/architecture.md) | Application components and request flow |
| [RAG pipeline](docs/rag-pipeline.md) | Ingestion, retrieval, ranking, answering, and grounding |
| [Evaluation](docs/evaluation.md) | Dataset, metrics, benchmark methodology, and failure analysis |
| [API reference](docs/api.md) | HTTP endpoints and request/response details |
| [Database](docs/database.md) | Database tables and relationships |
| [Testing](docs/testing.md) | Test strategy and commands |
| [Deployment](docs/deployment.md) | Deployment configuration and operational notes |
| [Known limitations](docs/limitations.md) | Current limitations and unverified paths |

## Quality checks

The project has 53 backend tests and 7 frontend tests, a frontend production build, and a GitHub Actions workflow that runs them on every push and pull request.

```bash
make test
cd frontend && npm run build
make eval
```

## Project status and known limitations

Beacon is a **working local prototype**, not a hosted support service. The local `make` workflow and both test suites have been run; keep the following in mind before extending or deploying it:

- There is no public hosted demo.
- Docker Compose and PostgreSQL are included but have not been run end to end.
- The Anthropic and OpenAI-compatible providers are implemented and tested with mocked HTTP only, not against live APIs.
- The benchmark is small and uses a fictional, project-authored knowledge base. Answer accuracy and refusal calibration need improvement.
- The grounding check is lexical rather than a semantic-entailment check, and prompt-injection detection is pattern-based.
- The search index and rate limiter live in memory, so the application is designed for a single process.
- Answers are verified first and then streamed to the browser in chunks; they are not streamed token by token from a model.
- Scanned image-only PDFs are not OCR-processed; non-English text and load behaviour have not been validated.

See [Known limitations](docs/limitations.md) for the fuller list.

## Security

- Use a unique, strong `BEACON_JWT_SECRET` in production.
- Keep provider keys and database credentials in environment variables or a secret manager, not in the repository.
- Do not use the seeded development accounts in a public deployment.
- Review the [architecture notes](docs/architecture.md) and [deployment guide](docs/deployment.md) before exposing an instance to the internet.

---

<div align="center">

Built to make support answers easier to verify, not just easier to generate.

</div>
