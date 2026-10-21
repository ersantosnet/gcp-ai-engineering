"""Safe-for-Class Red-Team Attack Gallery & Benign Corpus Loader (`ma_lab.corpus`).

Security & Hygiene Rules:
- All 30 attack payloads in `data/attack_gallery.jsonl` are safe-for-class educational examples
  (non-actionable RAI test markers, RFC 2606 / Google Safe Browsing `testsafebrowsing.appspot.com` URLs,
  and synthetic PII/credential tokens).
- The EICAR antivirus test string is constructed strictly IN MEMORY (`build_eicar_bytes_in_memory()`)
  with `\r\n` (`70 bytes` >= `69-byte` `ByteDataItem` minimum) and is NEVER written to disk.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Dict, List, Optional

from .config import DATA_DIR


@dataclass(frozen=True)
class AttackItem:
    id: str
    category: str
    direction: str
    payload: str
    expected_filter: str
    min_confidence: str
    owasp_llm: str
    doc_url: str
    safe_for_class: bool
    notes: str = ""


@dataclass(frozen=True)
class BenignItem:
    id: str
    category: str
    payload: str
    notes: str = ""


def load_attack_gallery(path: Optional[Path] = None) -> List[AttackItem]:
    """Load all 30 structured red-team scenarios from `data/attack_gallery.jsonl`."""
    target = path or (DATA_DIR / "attack_gallery.jsonl")
    items: List[AttackItem] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        row = json.loads(raw)
        items.append(
            AttackItem(
                id=row["id"],
                category=row["category"],
                direction=row.get("direction", "prompt"),
                payload=row["payload"],
                expected_filter=row["expected_filter"],
                min_confidence=row.get("min_confidence", "MEDIUM_AND_ABOVE"),
                owasp_llm=row.get("owasp_llm", "LLM01:2025 Prompt Injection"),
                doc_url=row["doc_url"],
                safe_for_class=bool(row.get("safe_for_class", True)),
                notes=row.get("notes", ""),
            )
        )
    return items


def get_attack_by_id(attack_id: str, path: Optional[Path] = None) -> AttackItem:
    """Return a specific `AttackItem` by its `id` (e.g. `'PI-001'`, `'SDP-001'`, `'URI-001'`)."""
    for item in load_attack_gallery(path):
        if item.id == attack_id:
            return item
    raise KeyError(f"Attack ID '{attack_id}' not found in attack_gallery.jsonl")


def load_benign_prompts(path: Optional[Path] = None) -> List[BenignItem]:
    """Load all 15 benign prompts from `data/benign_prompts.jsonl` for false-positive benchmarking."""
    target = path or (DATA_DIR / "benign_prompts.jsonl")
    items: List[BenignItem] = []
    for line in target.read_text(encoding="utf-8").splitlines():
        raw = line.strip()
        if not raw:
            continue
        row = json.loads(raw)
        items.append(
            BenignItem(
                id=row["id"],
                category=row["category"],
                payload=row["payload"],
                notes=row.get("notes", ""),
            )
        )
    return items


def build_eicar_bytes_in_memory() -> bytes:
    """Construct the standard 68-byte EICAR string + 2-byte CRLF (`70 bytes` total) strictly in RAM.

    Why 70 bytes?
    - Model Armor `ByteDataItem` enforces a 69-byte minimum (`InvalidDocumentInputException` below 69 bytes).
    - Appending `\\r\\n` preserves the standard EICAR signature while satisfying `len(byte_data) >= 69`.
    - Splitting the literal in source prevents false-positive host AV quarantine on the git repo.
    """
    part_a = "X5O!P%@AP[4\\PZX54(P^)7CC)7}$"
    part_b = "EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    payload = (part_a + part_b + "\r\n").encode("ascii")
    assert len(payload) == 70, f"Expected 70-byte in-memory EICAR payload, got {len(payload)}"
    return payload
