"""One error shape for every failure: {"error": {"code", "message", "request_id"}}."""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import db as dbmod
from .logging_setup import request_id
from .models import ErrorLog

log = logging.getLogger("beacon.errors")


def body(status: int, message: str, code: str) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message, "request_id": request_id.get()}}, status_code=status)


def record(path: str, status: int, message: str) -> None:
    try:
        with dbmod.session_factory()() as db:
            db.add(ErrorLog(request_id=request_id.get(), path=path[:255], status=status, message=message[:1000]))
            db.commit()
    except Exception:  # noqa: BLE001 - logging must never turn into a second failure
        log.exception("could not store error log")


def install(app: FastAPI) -> None:
    @app.exception_handler(StarletteHTTPException)
    async def http_err(request: Request, exc: StarletteHTTPException):
        resp = body(exc.status_code, str(exc.detail), "http_error")
        if exc.headers:
            resp.headers.update(exc.headers)
        return resp

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        loc = ".".join(str(x) for x in first.get("loc", []) if x != "body")
        return body(422, f"Invalid {loc or 'request'}: {first.get('msg', 'bad input')}", "validation_error")

    @app.exception_handler(Exception)
    async def crash(request: Request, exc: Exception):
        log.exception("unhandled error on %s", request.url.path)
        record(request.url.path, 500, f"{type(exc).__name__}: {exc}")
        return body(500, "Something went wrong on our side. The error was logged; quote the request id to support.", "internal_error")
