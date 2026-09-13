# Testing

- Backend: `cd backend && python -m pytest -q` -> 53 tests: API (auth, roles, validation, error shape, conversations, feedback, SSE, upload rejection,
  duplicate, versioning, deletion, prompt-injection quarantine, audit logs, rate limit, hidden 500s, a full evaluation run), units (chunking, extraction,
  guard, grounding, extractive generator, metrics), LLM providers over `httpx.MockTransport` (success, 401/429/500, malformed body, SSE, missing key),
  provider-failure fallback, ungrounded-answer replacement, and benchmark integrity (every expected fact is in its source article).
- Frontend: `cd frontend && npm test` -> 7 component tests (answer card, trace panel, feedback, refusal, login errors, role-based navigation, streaming chat, failure keeps the question).
- Real LLM providers and the sentence-transformers embedder were **not** exercised against real services/models.
- Docker/Compose and Postgres were **not** run. No load test was run.
- CI (`.github/workflows/ci.yml`) runs both suites and the frontend build.
