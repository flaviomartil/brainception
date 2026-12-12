"""Stdio MCP 2026 JSON-RPC 2.0 server for Brainception."""

from __future__ import annotations

import json
import sys
from typing import Any

from .engine import (
    calibrate_trace,
    compare_policies,
    decide_policy,
    diagnose_trace,
    observe_events,
)
from .fixtures import demo_stalled_coding_trace


SERVER_INFO = {
    "name": "brainception",
    "version": "1.0.0",
}

PROTOCOL_VERSION = "2025-11-25"

TOOLS = [
    {
        "name": "brainception_observe",
        "description": "Normalize observable object-level agent trace events (exit codes, state hashes, token burn) without private CoT.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "events": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["events"],
        },
    },
    {
        "name": "brainception_diagnose",
        "description": "Detect action cycles, A->B->A oscillations, stalled state-diff hashes, and schema/evidence gaps.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "episode_id": {"type": "string", "default": "mcp-episode"},
                "events": {"type": "array", "items": {"type": "object"}},
            },
            "required": ["events"],
        },
    },
    {
        "name": "brainception_calibrate",
        "description": "Run Confidence Trap detector: ECE, MCE, Murphy Brier decomposition, and overconfidence flags.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "events": {"type": "array", "items": {"type": "object"}},
                "n_bins": {"type": "integer", "default": 10},
            },
            "required": ["events"],
        },
    },
    {
        "name": "brainception_policy",
        "description": "Select CONTINUE, VERIFY, SWITCH_STRATEGY, REPLAN, ESCALATE, or ABSTAIN via rules + Mamdani fuzzy logic + EV.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "episode_id": {"type": "string", "default": "mcp-episode"},
                "events": {"type": "array", "items": {"type": "object"}},
                "token_budget": {"type": "integer", "default": 12000},
                "prior_switches": {"type": "integer", "default": 0},
            },
            "required": ["events"],
        },
    },
    {
        "name": "brainception_compare",
        "description": "Benchmark naive fixed-retry baseline vs Brainception metacognitive control on a trace.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "events": {"type": "array", "items": {"type": "object"}},
                "seed": {"type": "integer", "default": 42},
                "token_budget": {"type": "integer", "default": 12000},
            },
        },
    },
    {
        "name": "brainception_demo",
        "description": "Run the built-in stalled-coding-agent demo and return diagnostics, calibration, policy decision, and replay savings.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "seed": {"type": "integer", "default": 42},
            },
        },
    },
]


def _call_tool(name: str, args: dict[str, Any]) -> dict[str, Any]:
    raw_events = args.get("events")
    events = observe_events(raw_events) if raw_events is not None else demo_stalled_coding_trace()

    if name == "brainception_observe":
        return {"events": [e.to_dict() for e in events]}
    if name == "brainception_diagnose":
        ep = str(args.get("episode_id", "mcp-episode"))
        return diagnose_trace(events, episode_id=ep).to_dict()
    if name == "brainception_calibrate":
        n_bins = int(args.get("n_bins", 10))
        return calibrate_trace(events, n_bins=n_bins).to_dict()
    if name == "brainception_policy":
        ep = str(args.get("episode_id", "mcp-episode"))
        budget = int(args.get("token_budget", 12000))
        switches = int(args.get("prior_switches", 0))
        diag = diagnose_trace(events, episode_id=ep)
        cal = calibrate_trace(events)
        return decide_policy(diag, cal, token_budget=budget, prior_switches=switches).to_dict()
    if name == "brainception_compare":
        seed = int(args.get("seed", 42))
        budget = int(args.get("token_budget", 12000))
        return compare_policies(events, seed=seed, token_budget=budget).to_dict()
    if name == "brainception_demo":
        seed = int(args.get("seed", 42))
        demo_ev = demo_stalled_coding_trace()
        diag = diagnose_trace(demo_ev, episode_id="demo-auth-stall")
        cal = calibrate_trace(demo_ev)
        dec = decide_policy(diag, cal)
        cmp_res = compare_policies(demo_ev, seed=seed)
        return {
            "diagnostics": diag.to_dict(),
            "calibration": cal.to_dict(),
            "decision": dec.to_dict(),
            "comparison": cmp_res.to_dict(),
        }
    raise KeyError(f"Unknown tool: {name}")


def handle_rpc_message(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process a single JSON-RPC 2.0 request and return a response dict (or None for notifications)."""
    method = msg.get("method", "")
    req_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        result = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": SERVER_INFO,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments") or {}
        try:
            payload = _call_tool(tool_name, tool_args)
            result = {
                "content": [{"type": "text", "text": json.dumps(payload, indent=2)}],
                "isError": False,
            }
        except Exception as exc:
            result = {
                "content": [{"type": "text", "text": f"Error: {exc}"}],
                "isError": True,
            }
    elif method == "resources/list":
        result = {
            "resources": [
                {
                    "uri": "brainception://fixtures/demo-auth-stall",
                    "name": "Demo Stalled Coding Agent Trace",
                    "mimeType": "application/json",
                }
            ]
        }
    elif method == "resources/read":
        uri = params.get("uri", "")
        if uri == "brainception://fixtures/demo-auth-stall":
            data = [e.to_dict() for e in demo_stalled_coding_trace()]
            result = {
                "contents": [
                    {
                        "uri": uri,
                        "mimeType": "application/json",
                        "text": json.dumps(data, indent=2),
                    }
                ]
            }
        else:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32602, "message": f"Unknown resource URI: {uri}"},
            }
    else:
        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    if req_id is None:
        return None
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def run_stdio_server(once: bool = False) -> int:
    """Run line-delimited JSON-RPC 2.0 MCP server on stdin/stdout."""
    for raw_line in sys.stdin:
        line = raw_line.strip()
        if not line:
            continue
        if line.lower().startswith("content-length:"):
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as exc:
            err = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": f"Parse error: {exc}"},
            }
            sys.stdout.write(json.dumps(err) + "\n")
            sys.stdout.flush()
            continue

        resp = handle_rpc_message(msg)
        if resp is not None:
            sys.stdout.write(json.dumps(resp) + "\n")
            sys.stdout.flush()
        if once:
            break
    return 0
