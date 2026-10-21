#!/usr/bin/env python3
"""Deterministic release readiness verifier for `release-readiness-gate` skill."""

from __future__ import annotations

import json
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parents[2]


def run_release_checks() -> dict:
    checks = {
        "plugin_manifest_exists": (PACK_ROOT / "plugin.json").exists(),
        "rules_within_24kb": all(p.stat().st_size < 24_000 for p in (PACK_ROOT / "rules").glob("*.md")),
        "hooks_manifest_exists": (PACK_ROOT / "hooks.json").exists(),
        "three_skills_present": len(list((PACK_ROOT / "skills").glob("*/SKILL.md"))) >= 3,
    }
    return {
        "skill": "release-readiness-gate",
        "passed": all(checks.values()),
        "checks": checks,
    }


def main() -> None:
    print(json.dumps(run_release_checks(), indent=2))


if __name__ == "__main__":
    main()
