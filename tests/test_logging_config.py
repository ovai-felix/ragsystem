"""Tests for Phase 6: structured logging, request ID middleware, ChromaDB wait."""

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from starlette.testclient import TestClient

from rag.logging_config import (
    LoggingMiddleware,
    RequestIDFilter,
    RequestIDMiddleware,
    request_id_var,
    setup_logging,
)


# --- setup_logging ---


class TestSetupLogging:
    def test_json_format(self):
        setup_logging(json_format=True, level=logging.DEBUG)
        root = logging.getLogger()
        assert root.level == logging.DEBUG
        assert len(root.handlers) == 1
        # Formatter should be JsonFormatter
        fmt = root.handlers[0].formatter
        assert "JsonFormatter" in type(fmt).__name__

    def test_plain_format(self):
        setup_logging(json_format=False, level=logging.INFO)
        root = logging.getLogger()
        assert root.level == logging.INFO
        assert len(root.handlers) == 1
        fmt = root.handlers[0].formatter
        assert isinstance(fmt, logging.Formatter)

    def test_clears_existing_handlers(self):
        root = logging.getLogger()
        root.addHandler(logging.StreamHandler())
        root.addHandler(logging.StreamHandler())
        assert len(root.handlers) >= 2
        setup_logging(json_format=False)
        assert len(root.handlers) == 1


# --- RequestIDFilter ---


class TestRequestIDFilter:
    def test_injects_request_id(self):
        filt = RequestIDFilter()
        record = logging.LogRecord("test", logging.INFO, "", 0, "msg", (), None)
        request_id_var.set("abc123")
        filt.filter(record)
        assert record.request_id == "abc123"

    def test_default_empty(self):
        # Run in a fresh context where request_id_var has not been set
        import contextvars

        filt = RequestIDFilter()
        record = logging.LogRecord("test", logging.INFO, "", 0, "msg", (), None)

        def _check():
            request_id_var.set("")  # explicitly reset
            filt.filter(record)
            return record.request_id

        ctx = contextvars.copy_context()
        result = ctx.run(_check)
        assert result == ""


# --- RequestIDMiddleware ---


class TestRequestIDMiddleware:
    def test_adds_request_id_header(self):
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/test")
        def test_route():
            return {"ok": True}

        app.add_middleware(RequestIDMiddleware)
        client = TestClient(app)
        resp = client.get("/test")
        assert "X-Request-ID" in resp.headers
        assert len(resp.headers["X-Request-ID"]) > 0

    def test_uses_provided_request_id(self):
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/test")
        def test_route():
            return {"ok": True}

        app.add_middleware(RequestIDMiddleware)
        client = TestClient(app)
        resp = client.get("/test", headers={"X-Request-ID": "custom-id-123"})
        assert resp.headers["X-Request-ID"] == "custom-id-123"


# --- LoggingMiddleware ---


class TestLoggingMiddleware:
    def test_logs_request(self, caplog):
        from fastapi import FastAPI

        app = FastAPI()

        @app.get("/hello")
        def hello():
            return {"msg": "hi"}

        app.add_middleware(LoggingMiddleware)
        client = TestClient(app)

        with caplog.at_level(logging.INFO, logger="rag.access"):
            client.get("/hello")

        assert any("GET" in r.message and "/hello" in r.message for r in caplog.records)


# --- ChromaDB wait logic ---


class TestWaitForChromaDB:
    def test_success_on_first_try(self):
        mock_store = MagicMock()
        mock_store.health_check.return_value = True

        with patch("rag.server.VectorStore", return_value=mock_store):
            from rag.server import _wait_for_chromadb
            asyncio.get_event_loop().run_until_complete(
                _wait_for_chromadb(max_wait=4, interval=2)
            )

        mock_store.health_check.assert_called_once()

    def test_retries_then_succeeds(self):
        mock_store = MagicMock()
        mock_store.health_check.side_effect = [False, False, True]

        with patch("rag.server.VectorStore", return_value=mock_store), \
             patch("asyncio.sleep", new_callable=AsyncMock):
            from rag.server import _wait_for_chromadb
            asyncio.get_event_loop().run_until_complete(
                _wait_for_chromadb(max_wait=10, interval=2)
            )

        assert mock_store.health_check.call_count == 3

    def test_raises_after_timeout(self):
        mock_store = MagicMock()
        mock_store.health_check.return_value = False

        with patch("rag.server.VectorStore", return_value=mock_store), \
             patch("asyncio.sleep", new_callable=AsyncMock):
            from rag.server import _wait_for_chromadb
            with pytest.raises(RuntimeError, match="ChromaDB not available"):
                asyncio.get_event_loop().run_until_complete(
                    _wait_for_chromadb(max_wait=4, interval=2)
                )
