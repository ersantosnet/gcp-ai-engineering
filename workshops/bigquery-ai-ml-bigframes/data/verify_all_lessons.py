#!/usr/bin/env python3
"""Automated End-to-End Verification Runner for `workshops/bigquery-ai-ml-bigframes/`.

Thin wrapper delegating to the unified repository verification runner (`tools/verify_workshop.py`).
"""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.verify_workshop import verify_single_workshop


def main() -> int:
    ok = verify_single_workshop("bigquery-ai-ml-bigframes")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
