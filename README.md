# Beacon Support

A support-ticket assistant that answers customer questions **only from a company's help articles**, shows which article
(and which sentence) it used, and **refuses** when the documentation does not cover the question. It ships with a
106-question benchmark and a real evaluation pipeline, so every quality claim is a measured number, not an opinion.

The sample company ("Cobalt") and its 12 help articles are fictional, written for this project.

## Measured results (test split, 75 held-out questions, default fully-local configuration)

| What | Result |
|---|---|
| Right article in the top 5 results | **97.1%** (MRR 0.946, nDCG 0.925) |
| Answer accuracy, whole test split | **56.0%** (hybrid + rerank) |
| Accuracy on direct factual questions (all 40) | **87.5%** |
| Faithfulness / hallucinated numbers | 100% / 0% (the default generator only quotes the docs, so this is by construction) |
| Refusal F1 | 0.42 (4 correct refusals, 8 wrong refusals, 3 unsupported questions answered) |

Retrieval (finding the article) is strong. **Answer accuracy is the weak part**, mainly paraphrased (25%), multi-step (30%)
and multi-document (30%) questions: the default generator picks sentences, it does not reason across them. Full tables,
method and failure analysis: [docs/evaluation.md](docs/evaluation.md). Reproduce with `make eval`.
Nothing here was tuned on the test split.

## What is in it

- **Ingestion**: PDF, DOCX, TXT, Markdown; magic-byte validation, size limit, duplicate detection, cleaning,
  heading-aware chunking, prompt-injection screening (suspicious chunks are quarantined), versioning, reprocessing.
- **Retrieval**: BM25 + dense vectors (FAISS), fused with reciprocal rank fusion, then a feature reranker; conversation-aware
  query rewriting; four modes for ablation (`bm25`, `dense`, `hybrid`, `hybrid_rerank`).
- **Answering**: confidence gate that refuses weak matches, extractive generator by default (cannot invent text),
  optional Anthropic / OpenAI-compatible providers with a grounding check and automatic fallback; citations with the
  supporting sentence; SSE streaming.
- **App**: React + TypeScript + Tailwind: Dashboard, Assistant, Knowledge, Evaluation, Admin, Login. JWT auth, admin/agent roles,
  rate limiting, audit/processing/error logs, request IDs, structured JSON logs.
- **Quality**: 53 backend tests, 7 frontend tests, a dataset-integrity test (every expected fact is a literal substring of its source
  article), Alembic migration, Dockerfile + Compose, CI workflow.

## Run it

Requirements: Python 3.12+, Node 20+.

```bash
make setup            # venv, Python deps, npm install
make seed             # creates tables, the demo users, and ingests the 12 articles
make run              # API on http://localhost:8000   (docs at /docs)
make web              # in a second terminal: web app on http://localhost:5173
```

Demo accounts (development data; set `BEACON_ADMIN_PASSWORD` to choose your own password):

| Email | Role | Default password |
|---|---|---|
| admin@beacon.demo | admin: uploads documents, runs evaluations, sees logs | `beacon-demo-2026` |
| agent@beacon.demo | agent: asks questions, reads documents | `beacon-demo-2026` |

Optional: `cd backend && python -m scripts.seed_demo_traffic` adds 60 back-dated demo conversations (flagged `is_demo`,
real pipeline answers, synthetic timestamps and ratings) so the dashboard has data. `--clear` removes them.

Single image: `cp .env.example .env`, fill it in, `docker compose up --build`, open http://localhost:8000.
(The Docker files were written but **not built or run** in the environment this was made in: no Docker daemon was available.)

Use an LLM for phrasing: set `BEACON_LLM_PROVIDER=anthropic|openai`, `BEACON_LLM_API_KEY`, `BEACON_LLM_MODEL`. Not run against
the real services here; the HTTP handling is tested with mock transports. Benchmark numbers above are for the default generator only.

## Docs

[Architecture](docs/architecture.md) · [RAG pipeline](docs/rag-pipeline.md) · [Evaluation](docs/evaluation.md) ·
[API](docs/api.md) · [Database](docs/database.md) · [Testing](docs/testing.md) · [Deployment](docs/deployment.md) ·
[Known limitations](docs/limitations.md)

## Layout

```
backend/app/{api,services,providers}   FastAPI routes, pipeline stages, generators
backend/{tests,scripts,alembic}        tests, seed / eval / benchmark scripts, migration
frontend/src                           React app and its tests
datasets/kb  datasets/benchmark        12 help articles, 106-case benchmark
benchmarks/results-v1.json             raw output of the last real evaluation
```
