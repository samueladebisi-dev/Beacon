# Deployment

**Compose** (one app container + Postgres): `cp .env.example .env`, set `POSTGRES_PASSWORD`, `BEACON_JWT_SECRET`, `BEACON_ADMIN_PASSWORD`; `docker compose up --build`.
The container runs `alembic upgrade head`, seeds the sample articles and the two demo users, then serves API + web on port 8000.
Not built or run where this project was written.

Production checklist
- `BEACON_ENV=production` makes a missing `BEACON_JWT_SECRET` a startup error. Use long random secrets; change or delete the demo users.
- Put it behind HTTPS (a reverse proxy); set `BEACON_CORS_ORIGINS` to your origin.
- The rate limiter and the search index live in process memory: run **one** worker/replica, or move the limiter to Redis and rebuild the index per replica.
- Back up the database; the `data/` volume only holds a rebuildable index cache.
- LLM phrasing is optional: `BEACON_LLM_PROVIDER`, `BEACON_LLM_API_KEY`, `BEACON_LLM_MODEL` (and `BEACON_LLM_BASE_URL` for compatible servers).
- Logs are JSON lines on stdout with a request id.
