"""Renderers for Brainception: terminal text, JSON, JSON-LD, Markdown, and dark-mode HTML Dossier."""

from __future__ import annotations

import html
import json
from typing import Any

from .models import (
    CalibrationReport,
    DiagnosticReport,
    PolicyDecision,
    ReplayComparison,
    TraceEvent,
)
from .storage import to_jsonld


def _c(text: str, code: str, use_color: bool) -> str:
    if not use_color:
        return text
    return f"\033[{code}m{text}\033[0m"


def format_text(
    episode_id: str,
    events: list[TraceEvent],
    diagnostics: DiagnosticReport | None = None,
    calibration: CalibrationReport | None = None,
    decision: PolicyDecision | None = None,
    comparison: ReplayComparison | None = None,
    *,
    use_color: bool = True,
    verbose: bool = False,
    quiet: bool = False,
) -> str:
    """Render a crisp, dry, intelligent terminal summary."""
    lines: list[str] = []
    if not quiet:
        banner = _c("BRAINCEPTION", "1;35", use_color) + " " + _c(f"[{episode_id}]", "36", use_color)
        lines.append(f"{banner} — Think about how you think. Then do something about it.")
        lines.append("-" * 74)

    if diagnostics is not None:
        sev_color = "31;1" if diagnostics.severity == "CRITICAL" else ("33;1" if diagnostics.severity == "WARNING" else "32;1")
        lines.append(
            f"Object Monitor : {_c(diagnostics.severity, sev_color, use_color)} | "
            f"steps={diagnostics.total_steps} | fail_rate={diagnostics.failure_rate:.0%} | "
            f"stalled_diffs={diagnostics.stalled_steps} | cycle={diagnostics.cycle_detected} | "
            f"tokens={diagnostics.total_tokens}"
        )
        if verbose or diagnostics.findings:
            for f in diagnostics.findings:
                lines.append(f"  - [{f['severity']}] {f['code']}: {f['message']}")

    if calibration is not None:
        trap = _c("CONFIDENCE TRAP", "31;1", use_color) if calibration.overconfidence_flag else _c("CALIBRATED", "32;1", use_color)
        lines.append(
            f"Calibration    : {trap} | ECE={calibration.ece:.4f} | Brier={calibration.brier_score:.4f} "
            f"(Rel={calibration.brier_reliability:.4f}, Res={calibration.brier_resolution:.4f}, Unc={calibration.brier_uncertainty:.4f}) | "
            f"gap={calibration.overconfidence_gap:+.4f}"
        )

    if decision is not None:
        act_c = _c(decision.action, "1;32" if decision.action in ("CONTINUE", "VERIFY") else "1;33", use_color)
        lines.append(
            f"Meta Policy    : {act_c} (conf={decision.confidence_in_decision:.2f}, "
            f"fuzzy_urgency={decision.fuzzy_urgency:.3f}, rule={decision.triggered_rule})"
        )
        lines.append(f"  Rationale    : {decision.rationale}")
        if verbose:
            ev_str = ", ".join(f"{k}={v:.1f}" for k, v in decision.expected_values.items())
            lines.append(f"  ExpectedVal  : {ev_str}")
            lines.append(f"  IntentDigest : {decision.intent_digest[:24]}...")

    if comparison is not None:
        lines.append(
            f"Replay Bench   : fixed-retry={comparison.baseline_tokens} tok ({comparison.baseline_steps} steps, resolved={comparison.baseline_resolved}) "
            f"vs brainception={comparison.metacognitive_tokens} tok ({comparison.metacognitive_steps} steps, resolved={comparison.metacognitive_resolved})"
        )
        lines.append(
            f"  Budget Saved : {_c(f'{comparison.tokens_saved} tokens ({comparison.tokens_saved_pct:.1f}%)', '1;36', use_color)}"
        )

    if verbose and events:
        lines.append("")
        lines.append("Trace Events:")
        for ev in events:
            lines.append(
                f"  #{ev.step:02d} [{ev.tool}] rc={ev.exit_code} hash={ev.state_hash[:10]}.. "
                f"conf={ev.confidence:.2f} ev={ev.evidence_coverage:.2f} tok={ev.tokens_used} | {ev.command}"
            )

    return "\n".join(lines)


def format_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, sort_keys=False)


def format_jsonld(
    episode_id: str,
    events: list[TraceEvent],
    diagnostics: DiagnosticReport | None = None,
    calibration: CalibrationReport | None = None,
    decision: PolicyDecision | None = None,
    comparison: ReplayComparison | None = None,
) -> str:
    doc = to_jsonld(
        episode_id=episode_id,
        events=events,
        diagnostics=diagnostics,
        calibration=calibration,
        decision=decision,
        comparison=comparison,
    )
    return json.dumps(doc, indent=2)


def format_markdown(
    episode_id: str,
    events: list[TraceEvent],
    diagnostics: DiagnosticReport | None = None,
    calibration: CalibrationReport | None = None,
    decision: PolicyDecision | None = None,
    comparison: ReplayComparison | None = None,
) -> str:
    lines = [f"# Brainception Metacognitive Dossier: `{episode_id}`", ""]
    if diagnostics:
        lines.extend(
            [
                "## Object-Level Diagnostics",
                f"- **Severity**: `{diagnostics.severity}`",
                f"- **Steps**: `{diagnostics.total_steps}` | **Failure Rate**: `{diagnostics.failure_rate:.1%}` | **Stalled Diffs**: `{diagnostics.stalled_steps}`",
                f"- **Cycle Detected**: `{diagnostics.cycle_detected}` | **Oscillation**: `{diagnostics.oscillation_score:.3f}` | **Tokens**: `{diagnostics.total_tokens}`",
                "",
            ]
        )
    if calibration:
        lines.extend(
            [
                "## Confidence Trap & Calibration",
                f"- **Overconfidence Flag**: `{calibration.overconfidence_flag}` (gap `{calibration.overconfidence_gap:+.4f}`)",
                f"- **ECE**: `{calibration.ece:.4f}` | **MCE**: `{calibration.mce:.4f}`",
                f"- **Brier Score**: `{calibration.brier_score:.4f}` (Reliability `{calibration.brier_reliability:.4f}`, Resolution `{calibration.brier_resolution:.4f}`, Uncertainty `{calibration.brier_uncertainty:.4f}`)",
                "",
            ]
        )
    if decision:
        lines.extend(
            [
                "## Meta-Level Policy Decision",
                f"- **Action**: `{decision.action}` (`{decision.triggered_rule}`)",
                f"- **Fuzzy Urgency**: `{decision.fuzzy_urgency:.3f}` | **Intent Digest**: `{decision.intent_digest}`",
                f"- **Rationale**: {decision.rationale}",
                "",
            ]
        )
    if comparison:
        lines.extend(
            [
                "## Replay Benchmark (Fixed-Retry vs Brainception)",
                f"- **Fixed-Retry**: `{comparison.baseline_tokens}` tokens across `{comparison.baseline_steps}` steps (resolved=`{comparison.baseline_resolved}`)",
                f"- **Brainception**: `{comparison.metacognitive_tokens}` tokens across `{comparison.metacognitive_steps}` steps (resolved=`{comparison.metacognitive_resolved}`)",
                f"- **Saved**: `{comparison.tokens_saved}` tokens (`{comparison.tokens_saved_pct:.1f}%`)",
                "",
            ]
        )
    return "\n".join(lines)


def _calibration_svg(calibration: CalibrationReport | None) -> str:
    w, h = 420, 220
    pad = 36
    pw = w - 2 * pad
    ph = h - 2 * pad
    points: list[str] = []
    dots: list[str] = []
    if calibration and calibration.bins:
        for b in calibration.bins:
            if b["count"] > 0 and b["mean_confidence"] is not None and b["empirical_accuracy"] is not None:
                x = pad + b["mean_confidence"] * pw
                y = h - pad - b["empirical_accuracy"] * ph
                points.append(f"{x:.1f},{y:.1f}")
                dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#c084fc" stroke="#0d1117" stroke-width="2"/>')
    poly = f'<polyline fill="none" stroke="#c084fc" stroke-width="2.5" points="{" ".join(points)}"/>' if len(points) >= 2 else ""
    return (
        f'<svg viewBox="0 0 {w} {h}" width="100%" style="max-width:460px;background:#0d1117;border-radius:10px;border:1px solid #30363d;">'
        f'<line x1="{pad}" y1="{h-pad}" x2="{w-pad}" y2="{pad}" stroke="#34d399" stroke-dasharray="5,5" stroke-width="1.5"/>'
        f'<line x1="{pad}" y1="{h-pad}" x2="{w-pad}" y2="{h-pad}" stroke="#484f58" stroke-width="1"/>'
        f'<line x1="{pad}" y1="{pad}" x2="{pad}" y2="{h-pad}" stroke="#484f58" stroke-width="1"/>'
        f'{poly}{"".join(dots)}'
        f'<text x="{w/2}" y="{h-8}" fill="#8b949e" font-size="11" text-anchor="middle">Predicted Confidence</text>'
        f'<text x="14" y="{h/2}" fill="#8b949e" font-size="11" text-anchor="middle" transform="rotate(-90 14 {h/2})">Empirical Accuracy</text>'
        f'<text x="{w-pad}" y="{pad+14}" fill="#34d399" font-size="10" text-anchor="end">Ideal y=x</text>'
        "</svg>"
    )


def format_html(
    episode_id: str,
    events: list[TraceEvent],
    diagnostics: DiagnosticReport | None = None,
    calibration: CalibrationReport | None = None,
    decision: PolicyDecision | None = None,
    comparison: ReplayComparison | None = None,
) -> str:
    """Render a self-contained dark-mode interactive Object-vs-Meta Trace Dossier."""
    jsonld_str = format_jsonld(episode_id, events, diagnostics, calibration, decision, comparison)
    sev = diagnostics.severity if diagnostics else "NOMINAL"
    action = decision.action if decision else "CONTINUE"
    ece_val = f"{calibration.ece:.4f}" if calibration else "0.0000"
    saved_pct = f"{comparison.tokens_saved_pct:.1f}%" if comparison else "0.0%"
    saved_tok = f"{comparison.tokens_saved}" if comparison else "0"

    event_rows = []
    for ev in events:
        rc_badge = '<span class="pill ok">0</span>' if ev.exit_code == 0 else f'<span class="pill bad">{ev.exit_code}</span>'
        event_rows.append(
            f"<tr><td>#{ev.step}</td><td><code>{html.escape(ev.tool)}</code></td>"
            f"<td><code>{html.escape(ev.command)}</code></td><td>{rc_badge}</td>"
            f"<td><code>{html.escape(ev.state_hash[:12])}</code></td>"
            f"<td>{ev.confidence:.2f}</td><td>{ev.evidence_coverage:.2f}</td>"
            f"<td>{ev.tokens_used}</td><td>{html.escape(ev.note)}</td></tr>"
        )

    ev_bars = []
    if decision:
        max_abs = max([abs(v) for v in decision.expected_values.values()] + [1.0])
        for act_name, val in decision.expected_values.items():
            width = min(100, max(6, int((abs(val) / max_abs) * 100)))
            color = "#34d399" if act_name == decision.action else ("#c084fc" if val >= 0 else "#fb7185")
            ev_bars.append(
                f'<div class="bar-row"><span class="bar-lbl">{act_name}</span>'
                f'<div class="bar-track"><div class="bar-fill" style="width:{width}%;background:{color};"></div></div>'
                f'<span class="bar-val">{val:+.1f}</span></div>'
            )

    comp_rows = []
    if comparison:
        for se in comparison.step_events:
            comp_rows.append(
                f"<tr><td>#{se['step']}</td><td><span class='pill meta'>{html.escape(str(se['action']))}</span></td>"
                f"<td><code>{html.escape(str(se['tool']))}</code></td><td>{se['exit_code']}</td>"
                f"<td>{se['tokens']}</td><td>{html.escape(str(se.get('note', '')))}</td></tr>"
            )

    cal_svg = _calibration_svg(calibration)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>Brainception — Object-vs-Meta Trace Dossier ({html.escape(episode_id)})</title>
<style>
:root {{
  --bg: #0d1117; --card: #161b22; --border: #30363d; --text: #e6edf3;
  --muted: #8b949e; --lilac: #c084fc; --mint: #34d399; --amber: #fbbf24; --rose: #fb7185;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font-family: ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif; background: var(--bg); color: var(--text); line-height: 1.5; }}
.wrap {{ max-width: 1120px; margin: 0 auto; padding: 28px 20px 60px; }}
header {{ display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid var(--border); padding-bottom: 16px; margin-bottom: 22px; flex-wrap: wrap; gap: 12px; }}
h1 {{ margin: 0; font-size: 1.55rem; color: var(--lilac); }}
.sub {{ color: var(--muted); font-size: 0.92rem; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 22px; }}
.kpi {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 14px 16px; }}
.kpi .label {{ font-size: 0.78rem; text-transform: uppercase; letter-spacing: .06em; color: var(--muted); }}
.kpi .val {{ font-size: 1.45rem; font-weight: 700; margin-top: 4px; color: var(--mint); }}
.kpi .val.warn {{ color: var(--rose); }}
.tabs {{ display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }}
.tab-btn {{ background: var(--card); color: var(--muted); border: 1px solid var(--border); padding: 8px 14px; border-radius: 8px; cursor: pointer; font-weight: 600; }}
.tab-btn.active {{ color: var(--bg); background: var(--lilac); border-color: var(--lilac); }}
.panel {{ display: none; background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 18px; }}
.panel.active {{ display: block; }}
table {{ width: 100%; border-collapse: collapse; font-size: 0.88rem; }}
th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
th {{ color: var(--muted); font-weight: 600; }}
code {{ background: #0d1117; padding: 2px 6px; border-radius: 5px; color: #d2a8ff; font-size: 0.84rem; }}
.pill {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-size: 0.76rem; font-weight: 700; }}
.pill.ok {{ background: rgba(52,211,153,0.16); color: var(--mint); }}
.pill.bad {{ background: rgba(251,113,133,0.18); color: var(--rose); }}
.pill.meta {{ background: rgba(192,132,252,0.18); color: var(--lilac); }}
.bar-row {{ display: flex; align-items: center; gap: 10px; margin: 8px 0; }}
.bar-lbl {{ width: 145px; font-size: 0.82rem; font-weight: 600; color: var(--text); }}
.bar-track {{ flex: 1; background: #0d1117; height: 12px; border-radius: 999px; overflow: hidden; border: 1px solid var(--border); }}
.bar-fill {{ height: 100%; border-radius: 999px; }}
.bar-val {{ width: 64px; text-align: right; font-family: monospace; font-size: 0.84rem; color: var(--muted); }}
pre {{ background: #0d1117; border: 1px solid var(--border); border-radius: 10px; padding: 14px; overflow-x: auto; font-size: 0.8rem; color: #c9d1d9; }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Brainception — Object-vs-Meta Trace Dossier</h1>
      <div class="sub">Episode <code>{html.escape(episode_id)}</code> &middot; Think about how you think. Then do something about it.</div>
    </div>
    <div><span class="pill meta">Action: {html.escape(action)}</span></div>
  </header>

  <section class="kpi-grid">
    <div class="kpi"><div class="label">Object Monitor</div><div class="val {'warn' if sev in ('CRITICAL','WARNING') else ''}">{html.escape(sev)}</div></div>
    <div class="kpi"><div class="label">Confidence Trap ECE</div><div class="val {'warn' if calibration and calibration.overconfidence_flag else ''}">{ece_val}</div></div>
    <div class="kpi"><div class="label">Meta Policy</div><div class="val">{html.escape(action)}</div></div>
    <div class="kpi"><div class="label">Budget Saved vs Retry</div><div class="val">{saved_tok} tok ({saved_pct})</div></div>
  </section>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('trace', this)">Object Trace</button>
    <button class="tab-btn" onclick="showTab('cal', this)">Confidence Trap</button>
    <button class="tab-btn" onclick="showTab('policy', this)">Fuzzy &amp; EV Policy</button>
    <button class="tab-btn" onclick="showTab('replay', this)">Replay Benchmark</button>
    <button class="tab-btn" onclick="showTab('jsonld', this)">JSON-LD Provenance</button>
  </div>

  <div id="trace" class="panel active">
    <h3>Observable Object-Level Trace (Zero Private CoT)</h3>
    <table>
      <thead><tr><th>Step</th><th>Tool</th><th>Command</th><th>Exit</th><th>State Hash</th><th>Conf</th><th>Evid</th><th>Tokens</th><th>Observation</th></tr></thead>
      <tbody>{"".join(event_rows)}</tbody>
    </table>
  </div>

  <div id="cal" class="panel">
    <h3>Confidence Trap &amp; Brier Decomposition</h3>
    <p>ECE: <code>{ece_val}</code> &middot; Overconfidence Gap: <code>{f'{calibration.overconfidence_gap:+.4f}' if calibration else '0.0000'}</code> &middot; Brier: <code>{f'{calibration.brier_score:.4f}' if calibration else '0.0000'}</code></p>
    {cal_svg}
  </div>

  <div id="policy" class="panel">
    <h3>Mamdani Fuzzy Urgency &amp; Cost-Sensitive Expected Value</h3>
    <p>Triggered Rule: <code>{html.escape(decision.triggered_rule if decision else 'N/A')}</code> &middot; Fuzzy Urgency: <code>{f'{decision.fuzzy_urgency:.3f}' if decision else '0.000'}</code></p>
    <p>{html.escape(decision.rationale if decision else '')}</p>
    {"".join(ev_bars)}
  </div>

  <div id="replay" class="panel">
    <h3>Fixed-Retry Baseline vs Brainception Control</h3>
    <p>Fixed-Retry: <code>{comparison.baseline_tokens if comparison else 0}</code> tokens ({comparison.baseline_steps if comparison else 0} steps, resolved={comparison.baseline_resolved if comparison else False}) &rarr; Brainception: <code>{comparison.metacognitive_tokens if comparison else 0}</code> tokens ({comparison.metacognitive_steps if comparison else 0} steps, resolved={comparison.metacognitive_resolved if comparison else False})</p>
    <table>
      <thead><tr><th>Step</th><th>Meta Action</th><th>Tool</th><th>Exit</th><th>Tokens</th><th>Note</th></tr></thead>
      <tbody>{"".join(comp_rows)}</tbody>
    </table>
  </div>

  <div id="jsonld" class="panel">
    <h3>Canonical JSON-LD Provenance</h3>
    <pre>{html.escape(jsonld_str)}</pre>
  </div>
</div>
<script>
function showTab(id, btn) {{
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
  document.getElementById(id).classList.add('active');
  btn.classList.add('active');
}}
</script>
</body>
</html>"""
