"""Read-only dashboard API smoke tests."""

from __future__ import annotations

from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402

import recoverbench.api.app as api_app  # noqa: E402
from recoverbench.core.task import ROOT  # noqa: E402


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    api_app.configure(ROOT / "results")
    return TestClient(api_app.app)


def test_overview_and_tasks(client: TestClient) -> None:
    overview = client.get("/api/overview")
    assert overview.status_code == 200
    assert overview.json()["total_experiments"] >= 1
    tasks = client.get("/api/tasks")
    assert tasks.status_code == 200
    assert len(tasks.json()) == 30
    assert client.get("/").status_code == 200
    assert client.get("/static/app.js").status_code == 200


def test_experiment_and_trace_endpoints(client: TestClient) -> None:
    summary = client.get("/api/experiments/mock_pilot_v1/summary")
    if summary.status_code == 404:
        pytest.skip("Published pilot results are not present in this checkout")
    assert summary.status_code == 200
    runs = summary.json()["runs"]
    assert len(runs) == 120
    trace = client.get(f"/api/runs/{runs[0]['run_id']}/trace")
    assert trace.status_code == 200
    assert len(trace.json()["events"]) > 3
