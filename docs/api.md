# API

Interactive docs (generated from the code): `http://localhost:8000/docs`. All routes except `/api/health` and `/api/auth/login`
need `Authorization: Bearer <token>`. Errors share one shape: `{"error": {"code", "message", "request_id"}}`.

| Method and path | Role | Purpose |
|---|---|---|
| `POST /api/auth/login` | public | email + password -> token and user (rate limited) |
| `GET /api/auth/me` | any | current user |
| `POST /api/chat/ask` | any | question (+ `conversation_id`, `mode`) -> answer, sources, confidence, trace |
| `POST /api/chat/stream` | any | same, as server-sent events: `token` events, then one `done` event |
| `GET /api/chat/conversations`, `GET/DELETE /api/chat/conversations/{id}` | any (own; admin sees all) | history |
| `POST /api/chat/messages/{id}/feedback` | any | `{"value": 1 or -1}` |
| `GET /api/documents` | any | list, filter by `q`, `category`, `status` |
| `POST /api/documents` | admin | upload (multipart `file`) -> 202, processed in the background |
| `GET /api/documents/{id}`, `/chunks` | any | text, versions, processing log; chunks with embedding info and quarantine flags |
| `GET /api/documents/search?q=` | any | retrieval debugging: top passages with all scores |
| `PATCH/DELETE /api/documents/{id}` | admin | edit title/category; delete (index rebuilt) |
| `POST /api/documents/{id}/versions`, `/reprocess` | admin | new version; re-chunk and re-index |
| `GET/POST /api/evaluation/runs`, `GET /runs/{id}`, `/runs/{id}/results`, `/compare`, `DELETE /runs/{id}` | read: any, write: admin | benchmark runs |
| `GET /api/admin/health`, `/config`, `/logs/{audit,processing,errors}`, `/users`, `POST /reindex` | admin | operations |
| `GET /api/analytics/overview?days=` | any | dashboard data |

Status codes: 401 not signed in, 403 role, 404, 409 duplicate document, 413 too large, 415 unsupported type, 422 invalid input or unreadable file, 429 rate limited.

Example:
```bash
TOKEN=$(curl -s localhost:8000/api/auth/login -H 'content-type: application/json' \
  -d '{"email":"agent@beacon.demo","password":"beacon-demo-2026"}' | python -c 'import sys,json;print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/api/chat/ask -H "authorization: Bearer $TOKEN" -H 'content-type: application/json' \
  -d '{"question":"How long is a password reset link valid?"}'
```
