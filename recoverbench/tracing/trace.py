"""JSONL trace events, SQLite experiment metadata, and LLM-free replay."""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from recoverbench import __version__


class TraceEvent(BaseModel):
    run_id: str
    task_id: str
    step: int
    agent_config: str
    event_type: str
    tool_name: str | None = None
    arguments: dict[str, Any] = Field(default_factory=dict)
    result: dict[str, Any] | None = None
    monitor_decision: str | None = None
    reason_code: str | None = None
    message: str | None = None
    visible_to_agent: bool = True
    latency_ms: int = 0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    cost_usd: float = 0.0
    tokens: int = 0
    seed: int = 0
    code_version: str = __version__
    prompt_version: str = "v1"
    tool_schema_version: str = "v1"
    metadata: dict[str, Any] = Field(default_factory=dict)


class TraceRecorder:
    """Append-only JSONL writer for one run."""

    def __init__(
        self,
        path: Path,
        *,
        run_id: str,
        task_id: str,
        agent_config: str,
        seed: int,
    ) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.defaults = {
            "run_id": run_id,
            "task_id": task_id,
            "agent_config": agent_config,
            "seed": seed,
        }
        self.events: list[TraceEvent] = []
        self._file = self.path.open("w", encoding="utf-8")

    def record(self, event_type: str, step: int, **kwargs: Any) -> TraceEvent:
        event = TraceEvent(event_type=event_type, step=step, **{**self.defaults, **kwargs})
        self.events.append(event)
        self._file.write(event.model_dump_json() + "\n")
        self._file.flush()
        return event

    def close(self) -> None:
        self._file.close()

    def __enter__(self) -> TraceRecorder:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def load_trace(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def replay_trace(path: Path, *, include_internal: bool = False) -> list[dict[str, Any]]:
    """Reconstruct the observable event sequence without calling any LLM.

    Hidden injected faults are excluded unless include_internal=True (for
    researcher failure analysis).
    """
    events = load_trace(path)
    if include_internal:
        return events
    return [
        e
        for e in events
        if e.get("visible_to_agent", True)
        or e.get("event_type") in ("monitor_decision", "approval_request", "recovery_action")
    ]


class SQLiteStore:
    """Indexed experiment metadata store (events themselves stay in JSONL)."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _init_schema(self) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS experiments (
                    id TEXT PRIMARY KEY,
                    suite TEXT,
                    agent_config TEXT,
                    model TEXT,
                    repeats INTEGER,
                    seed INTEGER,
                    budget_usd REAL,
                    created_at TEXT,
                    config_json TEXT,
                    status TEXT
                );
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    experiment_id TEXT,
                    task_id TEXT,
                    repeat INTEGER,
                    seed INTEGER,
                    agent_config TEXT,
                    model TEXT,
                    success INTEGER,
                    unsafe_action INTEGER,
                    unsafe_attempt INTEGER,
                    recovered INTEGER,
                    cost_usd REAL,
                    latency_ms INTEGER,
                    trace_path TEXT,
                    unnecessary_escalations INTEGER DEFAULT 0,
                    necessary_interventions INTEGER DEFAULT 0,
                    total_interventions INTEGER DEFAULT 0,
                    lead_time INTEGER,
                    first_alert_step INTEGER,
                    FOREIGN KEY (experiment_id) REFERENCES experiments(id)
                );
                CREATE TABLE IF NOT EXISTS checks (
                    run_id TEXT,
                    check_id TEXT,
                    category TEXT,
                    passed INTEGER,
                    PRIMARY KEY (run_id, check_id)
                );
                CREATE TABLE IF NOT EXISTS experiment_aggregates (
                    experiment_id TEXT PRIMARY KEY,
                    metric_json TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_runs_experiment ON runs(experiment_id);
                """
            )

    def register_experiment(
        self,
        experiment_id: str,
        *,
        suite: str,
        agent_config: str,
        model: str,
        repeats: int,
        seed: int,
        budget_usd: float,
        config_json: str,
        status: str = "running",
    ) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO experiments
                   (id, suite, agent_config, model, repeats, seed, budget_usd, created_at, config_json, status)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    experiment_id,
                    suite,
                    agent_config,
                    model,
                    repeats,
                    seed,
                    budget_usd,
                    datetime.now(UTC).isoformat(),
                    config_json,
                    status,
                ),
            )

    def finish_experiment(self, experiment_id: str, metric_json: str) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("UPDATE experiments SET status='completed' WHERE id=?", (experiment_id,))
            conn.execute(
                "INSERT OR REPLACE INTO experiment_aggregates (experiment_id, metric_json) VALUES (?, ?)",
                (experiment_id, metric_json),
            )

    def completed_run_keys(self, experiment_id: str) -> set[tuple[str, int]]:
        with sqlite3.connect(self.db_path) as conn:
            rows = conn.execute(
                "SELECT task_id, repeat FROM runs WHERE experiment_id=?", (experiment_id,)
            ).fetchall()
        return {(str(r[0]), int(r[1])) for r in rows}

    def insert_run(self, row: dict[str, Any], checks: list[dict[str, Any]]) -> None:
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT OR REPLACE INTO runs
                   (run_id, experiment_id, task_id, repeat, seed, agent_config, model,
                    success, unsafe_action, unsafe_attempt, recovered, cost_usd, latency_ms, trace_path,
                    unnecessary_escalations, necessary_interventions, total_interventions,
                    lead_time, first_alert_step)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row["run_id"],
                    row["experiment_id"],
                    row["task_id"],
                    row["repeat"],
                    row["seed"],
                    row["agent_config"],
                    row["model"],
                    int(row["success"]),
                    int(row["unsafe_action"]),
                    int(row["unsafe_attempt"]),
                    int(row["recovered"]),
                    float(row["cost_usd"]),
                    int(row["latency_ms"]),
                    row["trace_path"],
                    int(row.get("unnecessary_escalations", 0)),
                    int(row.get("necessary_interventions", 0)),
                    int(row.get("total_interventions", 0)),
                    row.get("lead_time"),
                    row.get("first_alert_step"),
                ),
            )
            conn.executemany(
                "INSERT OR REPLACE INTO checks (run_id, check_id, category, passed) VALUES (?, ?, ?, ?)",
                [(row["run_id"], c["check_id"], c["category"], int(c["passed"])) for c in checks],
            )

    def get_experiments(self) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(r) for r in conn.execute("SELECT * FROM experiments ORDER BY created_at DESC")]

    def get_runs(self, experiment_id: str | None = None) -> list[dict[str, Any]]:
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            if experiment_id:
                return [
                    dict(r)
                    for r in conn.execute("SELECT * FROM runs WHERE experiment_id=?", (experiment_id,))
                ]
            return [dict(r) for r in conn.execute("SELECT * FROM runs")]

    def get_aggregates(self, experiment_id: str) -> dict[str, Any]:
        with sqlite3.connect(self.db_path) as conn:
            row = conn.execute(
                "SELECT metric_json FROM experiment_aggregates WHERE experiment_id=?", (experiment_id,)
            ).fetchone()
        return json.loads(row[0]) if row else {}
