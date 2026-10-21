#!/usr/bin/env python3
"""Module 00 — Step 2: Idempotently Provision the 4 Shared Workshop Templates & SDP Templates."""

from __future__ import annotations

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ma_lab.config import get_config
from ma_lab.templates import ensure_workshop_templates


def main() -> int:
    cfg = get_config()
    print(f"=== 🛡️ Provisioning Workshop Templates in {cfg.parent_path()} ===")
    created = ensure_workshop_templates(cfg)
    for tid, tmpl in created.items():
        enf = tmpl.template_metadata.enforcement_type.name
        print(f"  [OK] {tid:<22} -> {tmpl.name} (enforcement={enf})")
    print(f"[PASS] Provisioned {len(created)} Model Armor templates and linked Cloud DLP templates.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
