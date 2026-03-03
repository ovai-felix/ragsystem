"""Structured JSON logging and request middleware for the RAG system."""

import logging
import time
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

request_id_var: ContextVar[str] = ContextVar("request_id", default="")


agent_id_var: ContextVar[str] = ContextVar("agent_id", default="")


class RequestIDFilter(logging.Filter):
    """Inject request_id and agent fields into log records from context var."""

    def filter(self, record):
        record.request_id = request_id_var.get("")
        record.agent_id = agent_id_var.get("")
        return True


def setup_logging(json_format: bool = True, level: int = logging.INFO) -> None:
    """Configure root logger with optional JSON formatting."""
    root = logging.getLogger()
    root.setLevel(level)

    # Clear existing handlers
    root.handlers.clear()

    handler = logging.StreamHandler()
    handler.addFilter(RequestIDFilter())

    if json_format:
        from pythonjsonlogger.json import JsonFormatter

        formatter = JsonFormatter(
            fmt="%(asctime)s %(levelname)s %(name)s %(message)s %(request_id)s",
            rename_fields={"asctime": "timestamp", "levelname": "level", "name": "logger"},
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"
        )

    handler.setFormatter(formatter)
    root.addHandler(handler)


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Generate a unique request ID for each request and add it to the response."""

    async def dispatch(self, request: Request, call_next):
        rid = request.headers.get("X-Request-ID", uuid.uuid4().hex[:16])
        request_id_var.set(rid)
        response = await call_next(request)
        response.headers["X-Request-ID"] = rid
        return response


class LoggingMiddleware(BaseHTTPMiddleware):
    """Log each request with method, path, status, latency, and user."""

    def __init__(self, app, logger_name: str = "rag.access"):
        super().__init__(app)
        self.logger = logging.getLogger(logger_name)

    async def dispatch(self, request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        latency_ms = (time.perf_counter() - start) * 1000

        # Extract user from auth header if present
        user = None
        auth = request.headers.get("authorization", "")
        if auth.startswith("Bearer "):
            try:
                from jose import jwt
                from rag.config import settings

                payload = jwt.decode(
                    auth[7:], settings.jwt_secret_key,
                    algorithms=[settings.jwt_algorithm],
                )
                user = payload.get("sub")
            except Exception:
                pass

        self.logger.info(
            "%s %s %d %.1fms",
            request.method,
            request.url.path,
            response.status_code,
            latency_ms,
            extra={
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "latency_ms": round(latency_ms, 1),
                "user": user,
            },
        )
        return response
