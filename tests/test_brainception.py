"""Comprehensive stdlib unit tests for Brainception."""

from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from brainception.cli import main as cli_main
from brainception.engine import (
    calibrate_trace,
    compare_policies,
    compute_state_hash,
    decide_policy,
    diagnose_trace,
    observe_events,
    replay_trace,
)
from brainception.fixtures import demo_oscillating_trace, demo_stalled_coding_trace
from brainception.mcp_server import handle_rpc_message
from brainception.models import TraceEvent
from brainception.policy import (
    PolicyContext,
    PolicyViolationError,
    canonical_json,
    create_action_intent,
    ensure_contained_path,
    verify_action_intent,
)
from brainception.reports import format_html
from brainception.storage import TraceStore, to_jsonld


class TestEngineAndCalibration(unittest.TestCase):
    def test_ast_state_hash_ignores_whitespace_and_comments(self) -> None:
        code_a = "def add(x, y):\n    # comment\n    return x + y\n"
        code_b = "def add(x,y):\n  return x+y\n"
        code_c = "def add(x, y):\n    return x * y\n"
        self.assertEqual(compute_state_hash(code_a), compute_state_hash(code_b))
        self.assertNotEqual(compute_state_hash(code_a), compute_state_hash(code_c))

    def test_diagnose_stalled_coding_trace(self) -> None:
        events = demo_stalled_coding_trace()
        diag = diagnose_trace(events, episode_id="test-stall")
        self.assertEqual(diag.total_steps, 4)
        self.assertEqual(diag.stalled_steps, 3)
        self.assertTrue(diag.cycle_detected)
        self.assertEqual(diag.severity, "CRITICAL")
        self.assertGreater(diag.total_tokens, 5000)

    def test_diagnose_oscillating_trace(self) -> None:
        events = demo_oscillating_trace()
        diag = diagnose_trace(events, episode_id="test-osc")
        self.assertGreater(diag.oscillation_score, 0.3)

    def test_murphy_brier_decomposition_identity(self) -> None:
        events = [
            TraceEvent(1, "t", "cmd", 0, "h1", True, 0.9, 100, 10, 0.85, True),
            TraceEvent(2, "t", "cmd", 1, "h2", True, 0.2, 100, 10, 0.90, False),
            TraceEvent(3, "t", "cmd", 0, "h3", True, 0.8, 100, 10, 0.30, True),
            TraceEvent(4, "t", "cmd", 1, "h4", True, 0.3, 100, 10, 0.25, False),
        ]
        cal = calibrate_trace(events, n_bins=10)
        reconstructed = cal.brier_reliability - cal.brier_resolution + cal.brier_uncertainty
        self.assertAlmostEqual(cal.brier_score, reconstructed, places=3)
        self.assertGreater(cal.ece, 0.0)

    def test_confidence_trap_triggers_on_demo(self) -> None:
        events = demo_stalled_coding_trace()
        cal = calibrate_trace(events)
        self.assertTrue(cal.overconfidence_flag)
        self.assertGreater(cal.overconfidence_gap, 0.8)

    def test_decide_policy_selects_switch_strategy_on_stall(self) -> None:
        events = demo_stalled_coding_trace()
        diag = diagnose_trace(events)
        cal = calibrate_trace(events)
        dec = decide_policy(diag, cal, token_budget=12000)
        self.assertEqual(dec.action, "SWITCH_STRATEGY")
        self.assertEqual(dec.triggered_rule, "RULE_2A_STALL_OR_CYCLE_SWITCH")
        self.assertGreater(dec.fuzzy_urgency, 0.5)
        self.assertEqual(len(dec.intent_digest), 64)

    def test_decide_policy_abstains_on_budget_exhaustion(self) -> None:
        events = demo_stalled_coding_trace()
        diag = diagnose_trace(events)
        cal = calibrate_trace(events)
        dec = decide_policy(diag, cal, token_budget=1000)
        self.assertEqual(dec.action, "ABSTAIN")
        self.assertEqual(dec.triggered_rule, "RULE_1_BUDGET_EXHAUSTED")

    def test_compare_policies_saves_tokens_and_resolves(self) -> None:
        events = demo_stalled_coding_trace()
        cmp_res = compare_policies(events, seed=42, token_budget=12000)
        self.assertFalse(cmp_res.baseline_resolved)
        self.assertTrue(cmp_res.metacognitive_resolved)
        self.assertGreater(cmp_res.tokens_saved, 0)
        self.assertGreater(cmp_res.tokens_saved_pct, 30.0)


class TestPolicyStorageAndMCP(unittest.TestCase):
    def test_path_containment_and_read_only_default(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ctx = PolicyContext(workspace_root=root, read_only=True, dry_run=False)
            with self.assertRaises(PolicyViolationError):
                ensure_contained_path("../outside.txt", root)
            with self.assertRaises(PolicyViolationError):
                ctx.check_write_allowed(root / "inside.txt")

    def test_action_intent_digest_verification(self) -> None:
        intent = create_action_intent("SWITCH_STRATEGY", "tests/conftest.py", {"step": 4}, dry_run=True)
        self.assertTrue(verify_action_intent(intent))
        intent.action = "CONTINUE"
        self.assertFalse(verify_action_intent(intent))

    def test_sqlite_wal_and_jsonld_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "traces.sqlite"
            store = TraceStore(db_path)
            events = demo_stalled_coding_trace()
            diag = diagnose_trace(events, episode_id="ep-wal")
            cal = calibrate_trace(events)
            dec = decide_policy(diag, cal)
            store.save_episode("ep-wal", events, description="WAL test", decision=dec)

            loaded = store.load_episode("ep-wal")
            self.assertEqual(len(loaded), 4)
            self.assertEqual(loaded[0].command, events[0].command)

            doc = to_jsonld("ep-wal", loaded, diag, cal, dec)
            claimed = doc.pop("provenanceSha256")
            computed = hashlib.sha256(canonical_json(doc).encode("utf-8")).hexdigest()
            self.assertEqual(claimed, computed)

    def test_html_dossier_contains_tabs_and_svg(self) -> None:
        events = demo_stalled_coding_trace()
        diag = diagnose_trace(events)
        cal = calibrate_trace(events)
        dec = decide_policy(diag, cal)
        cmp_res = compare_policies(events)
        html_out = format_html("demo-html", events, diag, cal, dec, cmp_res)
        self.assertIn("Object-vs-Meta Trace Dossier", html_out)
        self.assertIn("<svg", html_out)
        self.assertIn("SWITCH_STRATEGY", html_out)

    def test_mcp_initialize_tools_list_and_demo(self) -> None:
        init_resp = handle_rpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(init_resp["result"]["serverInfo"]["name"], "brainception")

        list_resp = handle_rpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        tool_names = [t["name"] for t in list_resp["result"]["tools"]]
        self.assertIn("brainception_demo", tool_names)
        self.assertIn("brainception_policy", tool_names)

        call_resp = handle_rpc_message(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "brainception_demo", "arguments": {}}}
        )
        self.assertFalse(call_resp["result"]["isError"])
        payload = json.loads(call_resp["result"]["content"][0]["text"])
        self.assertEqual(payload["decision"]["action"], "SWITCH_STRATEGY")

    def test_cli_smoke_commands(self) -> None:
        self.assertEqual(cli_main(["--no-color", "doctor"]), 0)
        self.assertEqual(cli_main(["--no-color", "--dry-run", "demo"]), 0)
        self.assertEqual(cli_main(["install-host", "antigravity"]), 0)
        self.assertEqual(cli_main(["observe", "--dry-run"]), 0)
        self.assertEqual(cli_main(["compare", "--format", "json"]), 0)


if __name__ == "__main__":
    unittest.main()
