#!/usr/bin/env python3
"""Lesson 02.4 — Malicious URIs (`256-URL Limit`), Multi-Format Documents (`69B–4MB`), Images (`us`/`eu`), & Antivirus (`EICAR`) — Student Exercise Stub (`exercise.py`).

Goal:
  Implement `scan_uri_document_image_and_eicar()` to verify phishing URI detection, the 257th-URL boundary, PDF indirect injection, `us` multi-region image redaction, and in-memory 70-byte EICAR virus detection.
"""

from __future__ import annotations

from pathlib import Path
import sys
from typing import Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def scan_uri_document_image_and_eicar() -> Dict[str, object]:
    """TODO: Implement `scan_uri_document_image_and_eicar` following the lesson README instructions.

    Compare your implementation against `solution.py` when finished.
    """
    raise NotImplementedError("TODO: Implement scan_uri_document_image_and_eicar() in 02_04_malicious_uris_documents_images_and_antivirus/exercise.py")


if __name__ == "__main__":
    print(scan_uri_document_image_and_eicar())
