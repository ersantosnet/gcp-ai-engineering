#!/usr/bin/env python3
"""Master Runner (`scripts/run_all_live.py`) — Executes `00_setup`, all 24 `demo.py` & `solution.py` scripts, and Capstone `grade.py`."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

WS_ROOT = Path(__file__).resolve().parent.parent
PY_BIN = str(WS_ROOT / ".venv" / "bin" / "python")


def main() -> int:
    scripts = (
        [
            WS_ROOT / "00_setup" / "setup_project.py",
            WS_ROOT / "00_setup" / "create_workshop_templates.py",
            WS_ROOT / "00_setup" / "verify_environment.py",
        ]
        + sorted(WS_ROOT.glob("0[1-6]_*/*/demo.py"))
        + sorted(WS_ROOT.glob("0[1-6]_*/*/solution.py"))
        + [
            WS_ROOT
            / "06_observability_governance_and_capstone"
            / "06_04_capstone_red_team_blue_team_ctf"
            / "grade.py"
        ]
    )
    print(f"=== 🛡️ Running {len(scripts)} Model Armor Workshop Scripts ===")
    for idx, script in enumerate(scripts, 1):
        rel = script.relative_to(WS_ROOT)
        res = subprocess.run([PY_BIN, str(script)], cwd=script.parent, capture_output=True, text=True)
        if res.returncode != 0:
            print(f"  [{idx:02d}/{len(scripts)}] ❌ FAIL: {rel}\n{res.stderr}\n{res.stdout}", file=sys.stderr)
            return 1
        print(f"  [{idx:02d}/{len(scripts)}] ✅ PASS: {rel}")
    print(f"\n[PASS] All {len(scripts)} scripts completed with 0 errors!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
