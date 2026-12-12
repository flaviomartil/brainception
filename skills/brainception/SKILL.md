---
name: brainception
description: Neurosymbolic metacognition and selective-prediction monitor for AI agents. Use when an agent is looping, burning tokens on repeated failing commands, overconfident without evidence, or needs object-level trace diagnosis, ECE/Brier calibration, and strategy switching (/brainception, brainception CLI).
---

# Brainception

> *Think about how you think. Then do something about it.*

Brainception monitors **observable object-level telemetry** (tool exit codes, AST/state-diff hashes, schema compliance, evidence coverage, and token/time burn) without relying on private chain-of-thought.

## When to Trigger
- An agent repeats a failing command or oscillates (`A -> B -> A`) without changing workspace state hashes.
- Self-reported confidence stays high while verified outcomes fail (**Confidence Trap**).
- You need a formal `CONTINUE`, `VERIFY`, `SWITCH_STRATEGY`, `REPLAN`, `ESCALATE`, or `ABSTAIN` decision with a digest-bound `ActionIntent`.

## Quick Commands
- CLI: `brainception demo` (or `brainception --format html --output dossier.html demo`)
- Diagnose a trace JSON: `brainception diagnose --input trace.json`
- Check calibration: `brainception calibrate --input trace.json`
- Policy decision: `brainception policy --input trace.json`
- Benchmark vs fixed-retry: `brainception compare --input trace.json`
- Stdio MCP server: `brainception mcp`

## Reusable Helper & Reference Files
- Helper script: `scripts/quick_audit.py` — one-shot Python audit over any trace JSON.
- Worked example: `references/worked_example.md` — input trace, Confidence Trap math, and `SWITCH_STRATEGY` output.
- Sample fixture: `assets/sample_trace.json` — reproducible stalled coding-agent trace.
