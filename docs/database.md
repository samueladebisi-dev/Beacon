# Database

```mermaid
erDiagram
  users ||--o{ documents : created
  users ||--o{ conversations : owns
  documents ||--o{ document_versions : has
  document_versions ||--o{ chunks : produces
  documents ||--o{ chunks : "active chunks"
  conversations ||--o{ messages : contains
  eval_runs ||--o{ eval_results : has
```
Also: `audit_logs` (who did what, from where), `processing_logs` (per-document ingestion events), `error_logs` (unhandled errors with request id).

- `documents.content_hash` is unique in practice (duplicate uploads are rejected); the same hash is kept per version.
- Only the current version's chunks have `active = true`; older versions stay for history and are never retrieved.
- `chunks.flagged` marks quarantined suspected prompt injections.
- `messages.sources` and `.trace` store what was shown and how it was found, so any answer can be audited later.
- Migrations: `cd backend && alembic upgrade head` (tested up and down on SQLite; the Postgres path is untested). The app also runs `create_all` on start, which does nothing once Alembic has made the schema.
- SQLite is the development default; Compose uses Postgres 16 (not run here).
