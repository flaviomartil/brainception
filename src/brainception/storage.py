"""SQLite WAL trace store and canonical JSON-LD provenance exporter."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import (
    ActionIntent,
    CalibrationReport,
    DiagnosticReport,
    PolicyDecision,
    ReplayComparison,
    TraceEvent,
)
from .policy import canonical_json


JSONLD_CONTEXT = {
    "@vocab": "https://w3id.org/brainception/v1#",
    "schema": "https://schema.org/",
    "prov": "http://www.w3.org/ns/prov#",
    "episodeId": "schema:identifier",
    "createdAt": "schema:dateCreated",
    "step": "prov:atLocation",
    "tool": "schema:softwareApplication",
    "action": "schema:actionOption",
}


class TraceStore:
    """Persistent SQLite WAL store for episodes, trace events, and meta decisions."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS episodes (
                    episode_id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    description TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS trace_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    episode_id TEXT NOT NULL,
                    step INTEGER NOT NULL,
                    tool TEXT NOT NULL,
                    command TEXT NOT NULL,
                    exit_code INTEGER NOT NULL,
                    state_hash TEXT NOT NULL,
                    schema_ok INTEGER NOT NULL,
                    evidence_coverage REAL NOT NULL,
                    tokens_used INTEGER NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    confidence REAL NOT NULL,
                    outcome_verified INTEGER,
                    timestamp TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY(episode_id) REFERENCES episodes(episode_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS policy_decisions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    episode_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    triggered_rule TEXT NOT NULL,
                    fuzzy_urgency REAL NOT NULL,
                    intent_digest TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(episode_id) REFERENCES episodes(episode_id) ON DELETE CASCADE
                );
                """
            )

    def save_episode(
        self,
        episode_id: str,
        events: list[TraceEvent],
        description: str = "",
        decision: PolicyDecision | None = None,
    ) -> None:
        now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO episodes(episode_id, created_at, description) VALUES (?, ?, ?)",
                (episode_id, now, description),
            )
            conn.execute("DELETE FROM trace_events WHERE episode_id = ?", (episode_id,))
            for ev in events:
                verified_int = None if ev.outcome_verified is None else (1 if ev.outcome_verified else 0)
                conn.execute(
                    """
                    INSERT INTO trace_events(
                        episode_id, step, tool, command, exit_code, state_hash,
                        schema_ok, evidence_coverage, tokens_used, duration_ms,
                        confidence, outcome_verified, timestamp, note
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        episode_id,
                        ev.step,
                        ev.tool,
                        ev.command,
                        ev.exit_code,
                        ev.state_hash,
                        1 if ev.schema_ok else 0,
                        ev.evidence_coverage,
                        ev.tokens_used,
                        ev.duration_ms,
                        ev.confidence,
                        verified_int,
                        ev.timestamp or now,
                        ev.note,
                    ),
                )
            if decision is not None:
                conn.execute(
                    """
                    INSERT INTO policy_decisions(
                        episode_id, action, triggered_rule, fuzzy_urgency,
                        intent_digest, payload_json, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        episode_id,
                        decision.action,
                        decision.triggered_rule,
                        decision.fuzzy_urgency,
                        decision.intent_digest,
                        canonical_json(decision.to_dict()),
                        now,
                    ),
                )

    def load_episode(self, episode_id: str) -> list[TraceEvent]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM trace_events WHERE episode_id = ? ORDER BY step ASC",
                (episode_id,),
            ).fetchall()
        events: list[TraceEvent] = []
        for row in rows:
            verified = None if row["outcome_verified"] is None else bool(row["outcome_verified"])
            events.append(
                TraceEvent(
                    step=int(row["step"]),
                    tool=str(row["tool"]),
                    command=str(row["command"]),
                    exit_code=int(row["exit_code"]),
                    state_hash=str(row["state_hash"]),
                    schema_ok=bool(row["schema_ok"]),
                    evidence_coverage=float(row["evidence_coverage"]),
                    tokens_used=int(row["tokens_used"]),
                    duration_ms=int(row["duration_ms"]),
                    confidence=float(row["confidence"]),
                    outcome_verified=verified,
                    timestamp=str(row["timestamp"]),
                    note=str(row["note"]),
                )
            )
        return events

    def list_episodes(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT e.episode_id, e.created_at, e.description, COUNT(t.id) AS event_count
                FROM episodes e
                LEFT JOIN trace_events t ON e.episode_id = t.episode_id
                GROUP BY e.episode_id
                ORDER BY e.created_at DESC
                """
            ).fetchall()
        return [dict(r) for r in rows]


def to_jsonld(
    episode_id: str,
    events: list[TraceEvent],
    diagnostics: DiagnosticReport | None = None,
    calibration: CalibrationReport | None = None,
    decision: PolicyDecision | None = None,
    comparison: ReplayComparison | None = None,
    intent: ActionIntent | None = None,
) -> dict[str, Any]:
    """Export a canonical JSON-LD metacognitive dossier with SHA-256 provenance."""
    doc: dict[str, Any] = {
        "@context": JSONLD_CONTEXT,
        "@id": f"urn:brainception:episode:{episode_id}",
        "@type": "MetacognitiveDossier",
        "episodeId": episode_id,
        "events": [
            {
                "@type": "TraceEvent",
                "@id": f"urn:brainception:episode:{episode_id}:step:{ev.step}",
                **ev.to_dict(),
            }
            for ev in events
        ],
    }
    if diagnostics is not None:
        doc["diagnostics"] = {"@type": "DiagnosticReport", **diagnostics.to_dict()}
    if calibration is not None:
        doc["calibration"] = {"@type": "CalibrationReport", **calibration.to_dict()}
    if decision is not None:
        doc["policyDecision"] = {"@type": "PolicyDecision", **decision.to_dict()}
    if comparison is not None:
        doc["replayComparison"] = {"@type": "ReplayComparison", **comparison.to_dict()}
    if intent is not None:
        doc["actionIntent"] = {"@type": "ActionIntent", **intent.to_dict()}

    provenance_hash = hashlib.sha256(canonical_json(doc).encode("utf-8")).hexdigest()
    doc["provenanceSha256"] = provenance_hash
    return doc
