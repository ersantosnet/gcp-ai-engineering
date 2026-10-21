#!/usr/bin/env python3
"""Module 00 — Step 4: Clean Up Workshop Templates and Reset Floor Settings."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ma_lab.config import get_config
from ma_lab.templates import cleanup_workshop_templates


def main() -> int:
    cfg = get_config()
    deleted = cleanup_workshop_templates(cfg)
    for path in deleted:
        print(f"  [DELETED] {path}")
    print(f"[PASS] Cleaned up {len(deleted)} workshop templates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
