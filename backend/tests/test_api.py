"""Smoke-test the HTTP routes (skipped when FastAPI/httpx are not installed)."""
from __future__ import annotations

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")


def test_root_and_cancel_unknown_run(workspace):
    from fastapi.testclient import TestClient

    from app.main import create_app

    client = TestClient(create_app())
    assert client.get("/").status_code == 200
    assert client.post("/api/runs/run_missing/cancel").status_code == 404
    assert client.post("/api/labs/lab_missing/cancel").status_code == 404
