<p align="center">
  <img src="assets/logo.png" alt="Brainception mascot" width="220" />
</p>

<h1 align="center">Brainception</h1>

<p align="center">
  <em>Think about how you think. Then do something about it.</em>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-34d399.svg" alt="MIT License" /></a>
  <a href="https://github.com/himanshu5trpth/brainception/releases"><img src="https://img.shields.io/badge/Version-v1.0.0-c084fc.svg" alt="Version v1.0.0" /></a>
  <a href="#platform-packages"><img src="https://img.shields.io/badge/Platforms-Claude%20%7C%20Antigravity%20%7C%20Codex-60a5fa.svg" alt="Supported Platforms" /></a>
  <a href=".github/workflows/ci.yml"><img src="https://github.com/himanshu5trpth/brainception/actions/workflows/ci.yml/badge.svg" alt="CI Status" /></a>
</p>

Brainception is a neurosymbolic metacognition and selective-prediction monitor for AI agents. It watches **observable object-level telemetry** (tool exit codes, AST/state-diff hashes, schema compliance, evidence coverage, and token burn) with zero dependence on private chain-of-thought. When an agent loops on a failing test or reports high confidence without evidence, Brainception catches the **Confidence Trap** and selects `CONTINUE`, `VERIFY`, `SWITCH_STRATEGY`, `REPLAN`, `ESCALATE`, or `ABSTAIN`.

## Why it matters and who benefits

Coding and research agents often waste thousands of tokens repeating the same broken command while claiming high confidence. Blind retry counters cannot tell the difference between steady progress and a stalled state hash.

- **Software engineers & agent builders**: Cut wasted token burn by halting zero-diff retry loops and triggering `SWITCH_STRATEGY` to inspect root causes.
- **ML & neurosymbolic researchers**: Compute Expected Calibration Error (ECE), Murphy Brier score decomposition (reliability, resolution, uncertainty), and Mamdani fuzzy control metrics in pure Python stdlib.
- **Students & everyday CLI users**: Inspect any agent trace in a terminal, Markdown, JSON-LD, or a self-contained dark-mode HTML **Object-vs-Meta Trace Dossier**.

## How it works

![Brainception Quick Overview](assets/overview.png)

1. **Observe (`observe`)**: Normalizes tool calls, exit codes, AST/state-diff hashes, schema flags, and token burn.
2. **Diagnose (`diagnose`)**: Detects repeating action cycles, `A -> B -> A` oscillations, and unchanged state hashes.
3. **Calibrate (`calibrate`)**: Runs the **Confidence Trap** detector (ECE, MCE, Brier decomposition, and overconfidence gap).
4. **Decide (`policy`)**: Combines priority-ordered symbolic safety gates, Mamdani fuzzy stall/uncertainty membership, and cost-sensitive expected value to issue a SHA-256 digest-bound `ActionIntent`.

## See it run

![Brainception terminal and HTML Dossier demo](assets/demo.gif)

Full captured terminal output: [assets/demo-transcript.txt](assets/demo-transcript.txt)

## Platform packages

| Platform | Discovery Manifest | Entrypoint |
| :--- | :--- | :--- |
| **Claude** | `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `/brainception` or `brainception mcp` |
| **Antigravity** | `plugin.json`, `.agents/plugins/marketplace.json`, `skills/brainception/SKILL.md` | `/brainception` or `brainception mcp` |
| **ChatGPT / Codex** | `plugin.json`, `skills/brainception/SKILL.md` | `brainception mcp` or CLI |
| **CLI & Direct Download** | `pyproject.toml`, `brainception/SKILL.md`, `bin/brainception`, `brainception.cmd` | `brainception --help` |

## Install

### Claude
```bash
claude plugin marketplace add https://github.com/himanshu5trpth/brainception
claude plugin install brainception
```

### Antigravity
```bash
antigravity plugin install https://github.com/himanshu5trpth/brainception
```

### ChatGPT / Codex
```bash
codex skill install https://github.com/himanshu5trpth/brainception
```

### Local pip install
```bash
git clone https://github.com/himanshu5trpth/brainception.git
cd brainception
pip install -e .
```

### Direct ZIP download
Download the repository ZIP from GitHub, extract it, and run `./bin/brainception --help` (POSIX) or `brainception.cmd --help` (Windows).

## Quick start

```bash
# Check environment, SQLite WAL support, and read-only safety defaults
brainception doctor

# Run the built-in stalled coding-agent demo
brainception demo

# Export the dark-mode interactive Object-vs-Meta Trace Dossier
brainception demo --format html --output dossier.html

# Compare naive fixed-retry vs Brainception metacognitive control
brainception compare --format json
```

## Detailed workflow

![Brainception Full Component Architecture](assets/architecture.png)

1. **Object-Level Telemetry (`src/brainception/engine.py`)**: `observe_events()` normalizes raw trace records and `compute_state_hash()` hashes Python snippets via AST canonicalization (ignoring comments and whitespace) with whitespace-normalized fallback for non-Python text.
2. **Diagnostics & Confidence Trap (`engine.py`)**: `diagnose_trace()` flags state stalls, action cycles, and `A -> B -> A` oscillations. `calibrate_trace()` computes ECE, MCE, and exact Murphy Brier decomposition (`Reliability - Resolution + Uncertainty`).
3. **Safety Gates, Fuzzy Logic & Expected Value (`engine.py`, `policy.py`)**: `decide_policy()` checks budget and cycle safety rules first, computes Mamdani fuzzy urgency over stall ratio and uncertainty, evaluates expected utility across all six actions, and binds the chosen action to a SHA-256 `ActionIntent`. Brainception runs read-only by default and enforces workspace path containment.
4. **Persistence, Reporting & MCP (`storage.py`, `reports.py`, `mcp_server.py`)**: Episodes and decisions are stored in SQLite WAL, exported as canonical JSON-LD with SHA-256 provenance, rendered as terminal text, Markdown, or interactive HTML, and served over stdio MCP 2026 JSON-RPC 2.0.

## Commands and options

Global options: `--help`, `--version`, `--config <path>`, `--output <path>`, `--format {text,json,jsonld,markdown,html}`, `--verbose`, `--quiet`, `--dry-run`, `--no-color`.

| Subcommand | Purpose |
| :--- | :--- |
| `doctor` | Verify Python 3.11+, SQLite WAL, and read-only safety defaults |
| `demo` | Run stalled-coding-agent fixture and compare vs fixed-retry |
| `inspect` | Inspect a trace JSON file or SQLite WAL episode |
| `observe` | Normalize object-level trace events (optionally persist to SQLite) |
| `diagnose` | Detect cycles, oscillation, stalled diffs, and schema/evidence gaps |
| `calibrate` | Run Confidence Trap (ECE, MCE, Brier decomposition) |
| `policy` | Select `CONTINUE`, `VERIFY`, `SWITCH_STRATEGY`, `REPLAN`, `ESCALATE`, or `ABSTAIN` |
| `replay` | Replay trace under `fixed-retry` or `brainception` policy |
| `compare` | Benchmark `fixed-retry` vs `brainception` token and step savings |
| `verify` | Verify JSON-LD `provenanceSha256` or `ActionIntent` SHA-256 digest |
| `export` | Export full dossier in text, JSON, JSON-LD, Markdown, or HTML |
| `mcp` | Start stdio MCP 2026 JSON-RPC 2.0 server |
| `install-host` | Print MCP/plugin config for `claude`, `antigravity`, or `codex` |

## Testing

```bash
python -m unittest discover -s tests -v
```

## License

MIT License (c) 2026 Himanshu Tripathi. See [LICENSE](LICENSE).
