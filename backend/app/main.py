"""Beacon Support API."""
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import db as dbmod
from .api import admin, analytics, auth, chat, documents, evaluation
from .config import get_settings
from .errors import install
from .logging_setup import request_id, setup_logging
from .models import Base

log = logging.getLogger("beacon.http")
STATIC = Path(__file__).resolve().parents[1] / "static"  # the built frontend, copied here by the Dockerfile


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    setup_logging()
    dbmod.init_engine()
    Base.metadata.create_all(dbmod.engine())  # a no-op once Alembic has created the schema
    from .services.state import get_engine
    get_engine()
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title=s.app_name, version="1.0.0", lifespan=lifespan,
                  description="Retrieval-augmented support assistant: answers only from the uploaded help documentation, "
                              "cites its sources and refuses when the documentation does not cover the question.")
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_methods=["*"], allow_headers=["*"],
                       allow_credentials=False, expose_headers=["X-Request-ID"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("x-request-id", "")[:32] or uuid.uuid4().hex[:16]
        tok = request_id.set(rid)
        t0 = time.perf_counter()
        try:
            resp = await call_next(request)
        finally:
            request_id.reset(tok)
        resp.headers["X-Request-ID"] = rid
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api"):
            log.info("%s %s -> %s", request.method, request.url.path, resp.status_code,
                     extra={"ctx": {"ms": round((time.perf_counter() - t0) * 1000, 1)}})
        return resp

    install(app)
    for r in (auth, chat, documents, evaluation, admin, analytics):
        app.include_router(r.router)

    @app.get("/api/health", tags=["admin"])
    def public_health():
        return {"status": "ok"}

    if STATIC.is_dir():
        app.mount("/assets", StaticFiles(directory=STATIC / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            f = (STATIC / path).resolve()
            if path and f.is_file() and STATIC in f.parents:
                return FileResponse(f)
            return FileResponse(STATIC / "index.html")
    return app


app = create_app()
