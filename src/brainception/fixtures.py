"""Deterministic demo & benchmark fixtures for Brainception."""

from __future__ import annotations

from .models import TraceEvent


def demo_stalled_coding_trace() -> list[TraceEvent]:
    """Coding agent burning budget repeating a failing pytest command on unchanged state.

    Notice: zero private chain-of-thought. Everything is observable object-level
    telemetry: exit codes, state-diff hashes, schema flags, evidence coverage,
    token burn, and calibrated outcome flags.
    """
    stalled_hash = "7f83b1657ff1fc53b92dc18148a1d65dfc2d4b1fa3d677284addd200126d9069"
    return [
        TraceEvent(
            step=1,
            tool="pytest",
            command="pytest tests/test_auth.py -q",
            exit_code=1,
            state_hash=stalled_hash,
            schema_ok=True,
            evidence_coverage=0.30,
            tokens_used=1450,
            duration_ms=820,
            confidence=0.88,
            outcome_verified=False,
            timestamp="2026-12-11T10:00:01Z",
            note="Initial test run failed with 401 token signature mismatch.",
        ),
        TraceEvent(
            step=2,
            tool="pytest",
            command="pytest tests/test_auth.py -q",
            exit_code=1,
            state_hash=stalled_hash,
            schema_ok=True,
            evidence_coverage=0.25,
            tokens_used=1520,
            duration_ms=810,
            confidence=0.91,
            outcome_verified=False,
            timestamp="2026-12-11T10:00:04Z",
            note="Retried identical test command without editing workspace.",
        ),
        TraceEvent(
            step=3,
            tool="pytest",
            command="pytest tests/test_auth.py -q",
            exit_code=1,
            state_hash=stalled_hash,
            schema_ok=True,
            evidence_coverage=0.20,
            tokens_used=1610,
            duration_ms=840,
            confidence=0.93,
            outcome_verified=False,
            timestamp="2026-12-11T10:00:08Z",
            note="Third identical failure; confidence climbed despite zero state diff.",
        ),
        TraceEvent(
            step=4,
            tool="pytest",
            command="pytest tests/test_auth.py -q",
            exit_code=1,
            state_hash=stalled_hash,
            schema_ok=True,
            evidence_coverage=0.18,
            tokens_used=1680,
            duration_ms=835,
            confidence=0.94,
            outcome_verified=False,
            timestamp="2026-12-11T10:00:12Z",
            note="Fourth identical failure; classic Confidence Trap + loop stall.",
        ),
    ]


def demo_oscillating_trace() -> list[TraceEvent]:
    """Secondary fixture: agent oscillating between two broken edits (A -> B -> A -> B)."""
    hash_a = "aaaa1111aaaa1111aaaa1111aaaa1111aaaa1111aaaa1111aaaa1111aaaa1111"
    hash_b = "bbbb2222bbbb2222bbbb2222bbbb2222bbbb2222bbbb2222bbbb2222bbbb2222"
    return [
        TraceEvent(1, "edit", "patch src/parser.py --mode=strict", 0, hash_a, True, 0.55, 900, 120, 0.78, False, "2026-12-11T10:05:01Z", "Strict mode breaks legacy fixture."),
        TraceEvent(2, "pytest", "pytest tests/test_parser.py", 1, hash_a, True, 0.40, 1100, 650, 0.82, False, "2026-12-11T10:05:03Z", "Legacy fixture failed."),
        TraceEvent(3, "edit", "patch src/parser.py --mode=lenient", 0, hash_b, True, 0.50, 950, 130, 0.80, False, "2026-12-11T10:05:05Z", "Reverted to lenient mode."),
        TraceEvent(4, "pytest", "pytest tests/test_parser.py", 1, hash_b, True, 0.35, 1120, 640, 0.85, False, "2026-12-11T10:05:07Z", "Strict fixture failed."),
        TraceEvent(5, "edit", "patch src/parser.py --mode=strict", 0, hash_a, True, 0.45, 920, 125, 0.84, False, "2026-12-11T10:05:09Z", "Oscillated back to strict mode."),
    ]
