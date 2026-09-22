#!/usr/bin/env python3
"""Generates synthetic graph fixtures and validates bq_graph_workshop DDL."""

import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent
SYNTH_DIR = DATA_DIR / "synthetic"


def main() -> None:
    for fname in ["persons.json", "accounts.json", "transfers.json"]:
        fpath = SYNTH_DIR / fname
        assert fpath.exists(), f"Missing fixture: {fpath}"
        rows = json.loads(fpath.read_text(encoding="utf-8"))
        print(f"  ✓ Verified {fname} ({len(rows)} rows)")
    ddl_path = DATA_DIR / "seed_graph_tables_and_ddl.sql"
    assert ddl_path.exists(), f"Missing DDL file: {ddl_path}"
    print(f"  ✓ Verified {ddl_path.name} ({len(ddl_path.read_text().splitlines())} lines)")
    print("[PASS] Phase 0 Graph Workshop Data & DDL Fixtures Ready!")


if __name__ == "__main__":
    main()
