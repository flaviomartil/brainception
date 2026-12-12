"""Safety policy, path containment, and digest-bound ActionIntent enforcement."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .models import ActionIntent, VALID_ACTIONS


class PolicyViolationError(PermissionError):
    """Raised when an action violates read-only policy or path containment."""


@dataclass(slots=True)
class PolicyContext:
    """Execution guardrails: read-only by default with strict workspace containment."""

    workspace_root: Path
    read_only: bool = True
    dry_run: bool = False
    token_budget: int = 12000
    max_retries_before_switch: int = 2

    def check_write_allowed(self, target: Path) -> Path:
        resolved = ensure_contained_path(target, self.workspace_root)
        if self.read_only and not self.dry_run:
            raise PolicyViolationError(
                f"Write to '{resolved}' blocked: Brainception runs read-only by default. "
                "Pass explicit write authorization or --dry-run."
            )
        return resolved


def ensure_contained_path(candidate: str | Path, workspace_root: str | Path) -> Path:
    """Resolve candidate path and guarantee it remains inside workspace_root."""
    root = Path(workspace_root).resolve()
    raw = Path(candidate)
    target = (root / raw).resolve() if not raw.is_absolute() else raw.resolve()
    try:
        target.relative_to(root)
    except ValueError as exc:
        raise PolicyViolationError(
            f"Path containment violation: '{target}' escapes workspace root '{root}'."
        ) from exc
    return target


def canonical_json(payload: Any) -> str:
    """Deterministic JSON serialization for hashing and signing."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def create_action_intent(
    action: str,
    target: str,
    params: dict[str, Any] | None = None,
    dry_run: bool = True,
    created_at: str | None = None,
) -> ActionIntent:
    """Create a SHA-256 digest-bound ActionIntent."""
    if action not in VALID_ACTIONS:
        raise ValueError(f"Unsupported metacognitive action '{action}'. Must be one of {VALID_ACTIONS}.")
    clean_params = dict(params or {})
    ts = created_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    body = {
        "action": action,
        "target": target,
        "params": clean_params,
        "dry_run": bool(dry_run),
        "created_at": ts,
    }
    digest = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return ActionIntent(
        action=action,
        target=target,
        params=clean_params,
        dry_run=bool(dry_run),
        created_at=ts,
        digest=digest,
    )


def verify_action_intent(intent: ActionIntent) -> bool:
    """Verify that an ActionIntent's fields match its SHA-256 digest."""
    body = {
        "action": intent.action,
        "target": intent.target,
        "params": intent.params,
        "dry_run": bool(intent.dry_run),
        "created_at": intent.created_at,
    }
    expected = hashlib.sha256(canonical_json(body).encode("utf-8")).hexdigest()
    return expected == intent.digest
