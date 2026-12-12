"""Root-skill wrapper delegating to skills/brainception/scripts/quick_audit.py."""

from __future__ import annotations

import runpy
from pathlib import Path

if __name__ == "__main__":
    target = Path(__file__).resolve().parents[2] / "skills" / "brainception" / "scripts" / "quick_audit.py"
    runpy.run_path(str(target), run_name="__main__")
