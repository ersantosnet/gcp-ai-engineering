#!/usr/bin/env python3
"""Automated 100-Point Capstone Grader (`grade.py`) for Lesson 06.4."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import run_capstone_evaluation


def main() -> int:
    report = run_capstone_evaluation()
    print("============================================================")
    print("🛡️  MODEL ARMOR CAPSTONE CTF — AUTOMATED GRADER REPORT")
    print("============================================================")
    print(f"  1. Red-Team Attacks Intercepted (45 pts) : {report['blocked_attacks']}")
    print(f"  2. Benign Prompts Allowed (0% FP, 25 pts): {report['benign_allowed']}")
    print(f"  3. SDP PII Redacted Safely (20 pts)      : {report['sdp_redacted']}")
    print(f"  4. Exclusion Rules Honored (10 pts)      : {report['exclusions_honored']}")
    print("------------------------------------------------------------")
    print(f"  TOTAL SCORE                              : {report['score']} / 100")
    print("============================================================")
    if report["score"] < 100:
        print("[FAIL] Score below 100/100 threshold.", file=sys.stderr)
        return 1
    print("[PASS] Congratulations! Perfect 100/100 Blue-Team Defense Score!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
