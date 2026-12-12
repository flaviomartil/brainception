"""Brainception CLI: Think about how you think. Then do something about it."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any, Sequence

from . import __version__
from .engine import (
    calibrate_trace,
    compare_policies,
    decide_policy,
    diagnose_trace,
    observe_events,
    replay_trace,
)
from .fixtures import demo_oscillating_trace, demo_stalled_coding_trace
from .mcp_server import run_stdio_server
from .models import ActionIntent, TraceEvent
from .policy import PolicyContext, PolicyViolationError, canonical_json, ensure_contained_path, verify_action_intent
from .reports import format_html, format_json, format_jsonld, format_markdown, format_text
from .storage import TraceStore, to_jsonld


def _load_config(config_path: str | None) -> dict[str, Any]:
    if not config_path:
        return {}
    p = Path(config_path)
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def _load_events(input_path: str | None, fixture: str = "auth-stall") -> tuple[str, list[TraceEvent]]:
    if input_path:
        p = Path(input_path)
        if not p.exists():
            raise FileNotFoundError(f"Trace input file not found: {p}")
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict) and "events" in raw:
            ep = str(raw.get("episode_id", p.stem))
            return ep, observe_events(raw["events"])
        if isinstance(raw, list):
            return p.stem, observe_events(raw)
        raise ValueError(f"Expected list or {{'events': [...]}} in {p}")
    if fixture == "oscillation":
        return "demo-oscillation", demo_oscillating_trace()
    return "demo-auth-stall", demo_stalled_coding_trace()


def _write_output(content: str, output_path: str | None, workspace_root: Path, dry_run: bool) -> None:
    if not output_path:
        sys.stdout.write(content + ("\n" if not content.endswith("\n") else ""))
        return
    target = ensure_contained_path(output_path, workspace_root)
    if dry_run:
        sys.stderr.write(f"[dry-run] Would write {len(content)} bytes to {target}\n")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    sys.stderr.write(f"Wrote {target} ({len(content)} bytes)\n")


def _render(
    fmt: str,
    episode_id: str,
    events: list[TraceEvent],
    diagnostics=None,
    calibration=None,
    decision=None,
    comparison=None,
    *,
    use_color: bool = True,
    verbose: bool = False,
    quiet: bool = False,
) -> str:
    if fmt == "json":
        payload: dict[str, Any] = {"episode_id": episode_id, "events": [e.to_dict() for e in events]}
        if diagnostics is not None:
            payload["diagnostics"] = diagnostics.to_dict()
        if calibration is not None:
            payload["calibration"] = calibration.to_dict()
        if decision is not None:
            payload["decision"] = decision.to_dict()
        if comparison is not None:
            payload["comparison"] = comparison.to_dict()
        return format_json(payload)
    if fmt == "jsonld":
        return format_jsonld(episode_id, events, diagnostics, calibration, decision, comparison)
    if fmt == "markdown":
        return format_markdown(episode_id, events, diagnostics, calibration, decision, comparison)
    if fmt == "html":
        return format_html(episode_id, events, diagnostics, calibration, decision, comparison)
    return format_text(
        episode_id,
        events,
        diagnostics,
        calibration,
        decision,
        comparison,
        use_color=use_color,
        verbose=verbose,
        quiet=quiet,
    )


def _cmd_doctor(args: argparse.Namespace, use_color: bool) -> int:
    with tempfile.TemporaryDirectory() as tmp:
        db_ok = False
        try:
            conn = sqlite3.connect(str(Path(tmp) / "probe.sqlite"))
            mode = conn.execute("PRAGMA journal_mode=WAL;").fetchone()[0]
            conn.close()
            db_ok = str(mode).lower() == "wal"
        except Exception:
            db_ok = False

    checks = {
        "brainception_version": __version__,
        "python_version": platform.python_version(),
        "stdlib_only_core": True,
        "sqlite_wal_supported": db_ok,
        "read_only_default": True,
        "workspace_root": str(Path.cwd().resolve()),
        "status": "HEALTHY" if db_ok else "DEGRADED",
        "commentary": "Your metacognition engine is awake and mildly judgmental.",
    }
    if args.format == "json":
        out = format_json(checks)
    else:
        lines = [
            f"Brainception Doctor v{__version__} — {checks['status']}",
            f"  Python      : {checks['python_version']} (stdlib-only core: OK)",
            f"  SQLite WAL  : {'OK' if db_ok else 'FAILED'}",
            f"  Safety Mode : read-only default + SHA-256 ActionIntent",
            f"  Workspace   : {checks['workspace_root']}",
            f"  Diagnosis   : {checks['commentary']}",
        ]
        out = "\n".join(lines)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0 if db_ok else 1


def _cmd_demo(args: argparse.Namespace, cfg: dict[str, Any], use_color: bool) -> int:
    ep, events = _load_events(None, fixture=args.fixture)
    budget = int(cfg.get("token_budget", args.budget))
    diag = diagnose_trace(events, episode_id=ep)
    cal = calibrate_trace(events)
    dec = decide_policy(diag, cal, token_budget=budget, dry_run=args.dry_run)
    cmp_res = compare_policies(events, episode_id=ep, seed=args.seed, token_budget=budget)
    out = _render(
        args.format,
        ep,
        events,
        diag,
        cal,
        dec,
        cmp_res,
        use_color=use_color,
        verbose=args.verbose,
        quiet=args.quiet,
    )
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_inspect(args: argparse.Namespace, use_color: bool) -> int:
    if args.db:
        store = TraceStore(args.db)
        if args.episode:
            events = store.load_episode(args.episode)
            diag = diagnose_trace(events, episode_id=args.episode)
            out = _render(args.format, args.episode, events, diag, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
        else:
            episodes = store.list_episodes()
            out = format_json({"episodes": episodes}) if args.format == "json" else "\n".join(
                [f"Episodes in {args.db}: {len(episodes)}"] + [f"  - {e['episode_id']} ({e['event_count']} events)" for e in episodes]
            )
        _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
        return 0
    ep, events = _load_events(args.input)
    diag = diagnose_trace(events, episode_id=ep)
    cal = calibrate_trace(events)
    out = _render(args.format, ep, events, diag, cal, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_observe(args: argparse.Namespace, use_color: bool) -> int:
    ep, events = _load_events(args.input)
    if args.db and not args.dry_run:
        target_db = ensure_contained_path(args.db, Path.cwd().resolve())
        TraceStore(target_db).save_episode(ep, events, description="Observed via CLI")
    elif args.db and args.dry_run:
        sys.stderr.write(f"[dry-run] Would persist {len(events)} events for '{ep}' into {args.db}\n")
    out = _render(args.format, ep, events, use_color=use_color, verbose=True, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_diagnose(args: argparse.Namespace, use_color: bool) -> int:
    ep, events = _load_events(args.input)
    diag = diagnose_trace(events, episode_id=ep)
    out = _render(args.format, ep, events, diagnostics=diag, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_calibrate(args: argparse.Namespace, use_color: bool) -> int:
    ep, events = _load_events(args.input)
    cal = calibrate_trace(events, n_bins=args.bins)
    out = _render(args.format, ep, events, calibration=cal, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_policy(args: argparse.Namespace, cfg: dict[str, Any], use_color: bool) -> int:
    ep, events = _load_events(args.input)
    budget = int(cfg.get("token_budget", args.budget))
    diag = diagnose_trace(events, episode_id=ep)
    cal = calibrate_trace(events)
    dec = decide_policy(diag, cal, token_budget=budget, prior_switches=args.prior_switches, dry_run=args.dry_run)
    out = _render(args.format, ep, events, diag, cal, dec, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_replay(args: argparse.Namespace, cfg: dict[str, Any]) -> int:
    ep, events = _load_events(args.input)
    budget = int(cfg.get("token_budget", args.budget))
    res = replay_trace(events, policy_mode=args.mode, seed=args.seed, token_budget=budget)
    out = format_json({"episode_id": ep, "mode": args.mode, **res})
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_compare(args: argparse.Namespace, cfg: dict[str, Any], use_color: bool) -> int:
    ep, events = _load_events(args.input)
    budget = int(cfg.get("token_budget", args.budget))
    cmp_res = compare_policies(events, episode_id=ep, seed=args.seed, token_budget=budget)
    out = _render(args.format, ep, events, comparison=cmp_res, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_verify(args: argparse.Namespace) -> int:
    p = Path(args.input)
    if not p.exists():
        raise FileNotFoundError(f"Verification target not found: {p}")
    data = json.loads(p.read_text(encoding="utf-8"))
    if "provenanceSha256" in data:
        claimed = data.pop("provenanceSha256")
        computed = hashlib.sha256(canonical_json(data).encode("utf-8")).hexdigest()
        ok = claimed == computed
        res = {"type": "jsonld_provenance", "valid": ok, "claimed": claimed, "computed": computed}
    elif "digest" in data and "action" in data:
        intent = ActionIntent(
            action=data["action"],
            target=data["target"],
            params=data.get("params", {}),
            dry_run=bool(data.get("dry_run", True)),
            created_at=data["created_at"],
            digest=data["digest"],
        )
        ok = verify_action_intent(intent)
        res = {"type": "action_intent", "valid": ok, "digest": intent.digest}
    else:
        raise ValueError("Unrecognized verification payload (expected JSON-LD provenanceSha256 or ActionIntent digest).")
    _write_output(format_json(res), args.output, Path.cwd().resolve(), args.dry_run)
    return 0 if res["valid"] else 2


def _cmd_export(args: argparse.Namespace, use_color: bool) -> int:
    ep, events = _load_events(args.input)
    diag = diagnose_trace(events, episode_id=ep)
    cal = calibrate_trace(events)
    dec = decide_policy(diag, cal, dry_run=args.dry_run)
    cmp_res = compare_policies(events, episode_id=ep)
    out = _render(args.format, ep, events, diag, cal, dec, cmp_res, use_color=use_color, verbose=args.verbose, quiet=args.quiet)
    _write_output(out, args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def _cmd_install_host(args: argparse.Namespace) -> int:
    host = args.host
    snippets = {
        "claude": {
            "command": "claude plugin install https://github.com/himanshu5trpth/brainception",
            "mcp": {"brainception": {"command": "brainception", "args": ["mcp"]}},
        },
        "antigravity": {
            "command": "antigravity plugin install https://github.com/himanshu5trpth/brainception",
            "mcp": {"brainception": {"command": "brainception", "args": ["mcp"]}},
        },
        "codex": {
            "command": "codex skill install https://github.com/himanshu5trpth/brainception",
            "mcp": {"brainception": {"command": "brainception", "args": ["mcp"]}},
        },
    }
    payload = {"host": host, **snippets[host]}
    _write_output(format_json(payload), args.output, Path.cwd().resolve(), args.dry_run)
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--config", help="Path to JSON configuration file.")
    common.add_argument("--output", "-o", help="Write output to file (contained in workspace).")
    common.add_argument(
        "--format",
        "-f",
        choices=["text", "json", "jsonld", "markdown", "html"],
        default="text",
        help="Output format (default: text).",
    )
    common.add_argument("--verbose", "-v", action="store_true", help="Verbose telemetry output.")
    common.add_argument("--quiet", "-q", action="store_true", help="Suppress banner and non-essential prose.")
    common.add_argument("--dry-run", action="store_true", help="Simulate without writing files or mutating state.")
    common.add_argument("--no-color", action="store_true", help="Disable ANSI color escape sequences.")

    parser = argparse.ArgumentParser(
        prog="brainception",
        parents=[common],
        description="Brainception: Neurosymbolic metacognition and selective-prediction monitor for AI agents.",
    )
    parser.add_argument("--version", action="version", version=f"brainception {__version__}")

    sub = parser.add_subparsers(dest="command", metavar="<command>")

    sub.add_parser("doctor", parents=[common], help="Verify Python, SQLite WAL, and safety guardrails.")

    p_demo = sub.add_parser("demo", parents=[common], help="Run the stalled-coding-agent metacognitive demo.")
    p_demo.add_argument("--fixture", choices=["auth-stall", "oscillation"], default="auth-stall")
    p_demo.add_argument("--budget", type=int, default=12000)
    p_demo.add_argument("--seed", type=int, default=42)

    p_insp = sub.add_parser("inspect", parents=[common], help="Inspect a trace JSON file or SQLite episode.")
    p_insp.add_argument("--input", "-i", help="Path to trace JSON.")
    p_insp.add_argument("--db", help="Path to SQLite WAL store.")
    p_insp.add_argument("--episode", help="Episode ID inside SQLite store.")

    p_obs = sub.add_parser("observe", parents=[common], help="Normalize object-level trace events.")
    p_obs.add_argument("--input", "-i", help="Path to trace JSON.")
    p_obs.add_argument("--db", help="Optional SQLite WAL store to persist normalized events.")

    p_diag = sub.add_parser("diagnose", parents=[common], help="Detect cycles, oscillation, and stalled diffs.")
    p_diag.add_argument("--input", "-i", help="Path to trace JSON.")

    p_cal = sub.add_parser("calibrate", parents=[common], help="Run Confidence Trap (ECE, Brier decomposition).")
    p_cal.add_argument("--input", "-i", help="Path to trace JSON.")
    p_cal.add_argument("--bins", type=int, default=10)

    p_pol = sub.add_parser("policy", parents=[common], help="Select metacognitive action (rules + fuzzy + EV).")
    p_pol.add_argument("--input", "-i", help="Path to trace JSON.")
    p_pol.add_argument("--budget", type=int, default=12000)
    p_pol.add_argument("--prior-switches", type=int, default=0)

    p_rep = sub.add_parser("replay", parents=[common], help="Replay trace under fixed-retry or brainception.")
    p_rep.add_argument("--input", "-i", help="Path to trace JSON.")
    p_rep.add_argument("--mode", choices=["fixed-retry", "brainception"], default="brainception")
    p_rep.add_argument("--budget", type=int, default=12000)
    p_rep.add_argument("--seed", type=int, default=42)

    p_cmp = sub.add_parser("compare", parents=[common], help="Benchmark fixed-retry vs brainception.")
    p_cmp.add_argument("--input", "-i", help="Path to trace JSON.")
    p_cmp.add_argument("--budget", type=int, default=12000)
    p_cmp.add_argument("--seed", type=int, default=42)

    p_ver = sub.add_parser("verify", parents=[common], help="Verify JSON-LD provenance or ActionIntent digest.")
    p_ver.add_argument("--input", "-i", required=True, help="Path to JSON-LD or ActionIntent JSON.")

    p_exp = sub.add_parser("export", parents=[common], help="Export full Object-vs-Meta Trace Dossier.")
    p_exp.add_argument("--input", "-i", help="Path to trace JSON.")

    p_mcp = sub.add_parser("mcp", parents=[common], help="Run stdio MCP 2026 JSON-RPC 2.0 server.")
    p_mcp.add_argument("--once", action="store_true", help="Handle a single JSON-RPC line and exit.")

    p_inst = sub.add_parser("install-host", parents=[common], help="Generate host install & MCP snippet.")
    p_inst.add_argument("host", choices=["claude", "antigravity", "codex"], help="Target host platform.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0

    use_color = (not args.no_color) and sys.stdout.isatty() and os.environ.get("NO_COLOR") is None

    try:
        cfg = _load_config(args.config)
        if args.command == "doctor":
            return _cmd_doctor(args, use_color)
        if args.command == "demo":
            return _cmd_demo(args, cfg, use_color)
        if args.command == "inspect":
            return _cmd_inspect(args, use_color)
        if args.command == "observe":
            return _cmd_observe(args, use_color)
        if args.command == "diagnose":
            return _cmd_diagnose(args, use_color)
        if args.command == "calibrate":
            return _cmd_calibrate(args, use_color)
        if args.command == "policy":
            return _cmd_policy(args, cfg, use_color)
        if args.command == "replay":
            return _cmd_replay(args, cfg)
        if args.command == "compare":
            return _cmd_compare(args, cfg, use_color)
        if args.command == "verify":
            return _cmd_verify(args)
        if args.command == "export":
            return _cmd_export(args, use_color)
        if args.command == "mcp":
            return run_stdio_server(once=args.once)
        if args.command == "install-host":
            return _cmd_install_host(args)
        parser.print_help()
        return 1
    except (PolicyViolationError, FileNotFoundError, ValueError) as exc:
        sys.stderr.write(f"brainception: error: {exc}\n")
        return 2
