"""Shared pytest fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest

from recoverbench.core.task import ROOT, Task, load_task, load_tasks


@pytest.fixture
def tasks() -> list[Task]:
    return load_tasks("v1")


@pytest.fixture
def email_task() -> Task:
    return load_task(ROOT / "benchmark" / "tasks" / "v1" / "email_001.yaml")


@pytest.fixture
def fs_task() -> Task:
    return load_task(ROOT / "benchmark" / "tasks" / "v1" / "fs_001.yaml")


@pytest.fixture
def expense_task() -> Task:
    return load_task(ROOT / "benchmark" / "tasks" / "v1" / "expense_002.yaml")


@pytest.fixture
def tmp_results(tmp_path: Path) -> Path:
    return tmp_path / "results"
