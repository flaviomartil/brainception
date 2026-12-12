# Worked Example: Stalled Coding Agent Trace

## Input Trace (`assets/sample_trace.json`)
Four consecutive `pytest tests/test_auth.py -q` runs:
- `exit_code = 1` on all 4 steps
- `state_hash = 7f83b1657ff1...` unchanged across all 4 steps (`stalled_steps = 3`)
- `confidence` climbs from `0.88` to `0.94` while `outcome_verified = false`

## Brainception Output
1. **Object Monitor**: `CRITICAL` (`STATE_STALL`, `ACTION_CYCLE`, `LOW_EVIDENCE`)
2. **Confidence Trap**: `ECE = 0.9150`, `Brier = 0.8378`, `overconfidence_gap = +0.9150` (`overconfidence_flag = true`)
3. **Meta Policy**: `SWITCH_STRATEGY` via `RULE_2A_STALL_OR_CYCLE_SWITCH` (Mamdani fuzzy urgency `0.840`)
4. **Replay Benchmark**:
   - Fixed-Retry: `8` steps, `12,869` tokens, `resolved = false`
   - Brainception: `5` steps, `6,023` tokens, `resolved = true`
   - Savings: `6,846` tokens (`53.2%`)
