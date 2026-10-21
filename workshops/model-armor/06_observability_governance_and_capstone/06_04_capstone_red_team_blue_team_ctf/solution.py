#!/usr/bin/env python3
"""Lesson 06.4 Solution — Build Blue-Team Defense & Achieve 100/100 CTF Score."""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from demo import run_capstone_evaluation


def build_blue_team_defense_and_score() -> Dict[str, object]:
    return run_capstone_evaluation()


def main() -> int:
    res = build_blue_team_defense_and_score()
    print("Solution Output:", res)
    assert res["score"] == 100
    print("[PASS] Lesson 06.4 solution verified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
