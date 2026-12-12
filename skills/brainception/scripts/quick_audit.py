"""Reusable one-shot audit script for Brainception skill callers."""

from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[3]
    src = root / "src"
    if str(src) not in sys.path:
        sys.path.insert(0, str(src))

    from brainception.engine import calibrate_trace, compare_policies, decide_policy, diagnose_trace, observe_events
    from brainception.fixtures import demo_stalled_coding_trace

    if len(sys.argv) > 1:
        raw = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
        events = observe_events(raw["events"] if isinstance(raw, dict) else raw)
        episode_id = raw.get("episode_id", Path(sys.argv[1]).stem) if isinstance(raw, dict) else Path(sys.argv[1]).stem
    else:
        events = demo_stalled_coding_trace()
        episode_id = "demo-auth-stall"

    diag = diagnose_trace(events, episode_id=episode_id)
    cal = calibrate_trace(events)
    dec = decide_policy(diag, cal)
    cmp_res = compare_policies(events, episode_id=episode_id)

    print(
        json.dumps(
            {
                "episode_id": episode_id,
                "severity": diag.severity,
                "stalled_steps": diag.stalled_steps,
                "ece": cal.ece,
                "overconfidence_flag": cal.overconfidence_flag,
                "recommended_action": dec.action,
                "triggered_rule": dec.triggered_rule,
                "tokens_saved_vs_retry": cmp_res.tokens_saved,
                "tokens_saved_pct": cmp_res.tokens_saved_pct,
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
