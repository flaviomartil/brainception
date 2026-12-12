"""Typed data contracts for Brainception object-level and meta-level telemetry."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional


VALID_ACTIONS = (
    "CONTINUE",
    "VERIFY",
    "SWITCH_STRATEGY",
    "REPLAN",
    "ESCALATE",
    "ABSTAIN",
)


@dataclass(slots=True)
class TraceEvent:
    """Single observable object-level agent step (zero private CoT required)."""

    step: int
    tool: str
    command: str
    exit_code: int
    state_hash: str
    schema_ok: bool = True
    evidence_coverage: float = 0.0
    tokens_used: int = 0
    duration_ms: int = 0
    confidence: float = 0.5
    outcome_verified: Optional[bool] = None
    timestamp: str = ""
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TraceEvent":
        return cls(
            step=int(data.get("step", 0)),
            tool=str(data.get("tool", "unknown")),
            command=str(data.get("command", "")),
            exit_code=int(data.get("exit_code", 0)),
            state_hash=str(data.get("state_hash", "")),
            schema_ok=bool(data.get("schema_ok", True)),
            evidence_coverage=float(data.get("evidence_coverage", 0.0)),
            tokens_used=int(data.get("tokens_used", 0)),
            duration_ms=int(data.get("duration_ms", 0)),
            confidence=float(data.get("confidence", 0.5)),
            outcome_verified=data.get("outcome_verified"),
            timestamp=str(data.get("timestamp", "")),
            note=str(data.get("note", "")),
        )


@dataclass(slots=True)
class DiagnosticReport:
    """Object-level trace diagnostics: cycles, oscillations, stalls, and burn."""

    episode_id: str
    total_steps: int
    failure_rate: float
    stalled_steps: int
    stall_ratio: float
    cycle_detected: bool
    cycle_pattern: list[str]
    oscillation_score: float
    mean_evidence_coverage: float
    schema_compliance_rate: float
    total_tokens: int
    total_duration_ms: int
    severity: str
    findings: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class CalibrationReport:
    """Selective-prediction calibration metrics (ECE, MCE, Brier decomposition)."""

    n_samples: int
    ece: float
    mce: float
    brier_score: float
    brier_reliability: float
    brier_resolution: float
    brier_uncertainty: float
    mean_confidence: float
    empirical_accuracy: float
    overconfidence_gap: float
    overconfidence_flag: bool
    bins: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ActionIntent:
    """Digest-bound action intent for read-only-first safety enforcement."""

    action: str
    target: str
    params: dict[str, Any]
    dry_run: bool
    created_at: str
    digest: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PolicyDecision:
    """Metacognitive policy decision combining rules, Mamdani fuzzy logic, and EV."""

    action: str
    confidence_in_decision: float
    triggered_rule: str
    fuzzy_stall_membership: dict[str, float]
    fuzzy_uncertainty_membership: dict[str, float]
    fuzzy_urgency: float
    expected_values: dict[str, float]
    rationale: str
    intent_digest: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class ReplayComparison:
    """Benchmark comparing naive fixed-retry baseline vs Brainception control."""

    episode_id: str
    seed: int
    baseline_policy: str
    metacognitive_policy: str
    baseline_steps: int
    metacognitive_steps: int
    baseline_tokens: int
    metacognitive_tokens: int
    tokens_saved: int
    tokens_saved_pct: float
    baseline_resolved: bool
    metacognitive_resolved: bool
    step_events: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
