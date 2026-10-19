#!/usr/bin/env python3
"""Solutions for Folder 13 (Retrieval-Augmented Generation) — Notebook 06 Challenges.

Challenge 1: Adaptive Confidence Calibrator
Challenge 2: Multi-Step Sub-Query Decomposer
"""

from __future__ import annotations

import re
import sqlite3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

# ---------------------------------------------------------------------------
# Challenge 1: Adaptive Confidence Calibrator
# ---------------------------------------------------------------------------

class AdaptiveConfidenceCalibrator:
    """Computes dynamic acceptance threshold for retrieved evidence chunks based on query ambiguity."""

    def __init__(self, base_threshold: float = 0.55, min_threshold: float = 0.35, max_threshold: float = 0.85):
        self.base_threshold = base_threshold
        self.min_threshold = min_threshold
        self.max_threshold = max_threshold

    def compute_threshold(self, query: str) -> float:
        """Scales threshold based on exact tokens, token length, and ambiguity markers.

        - Exact tokens (error codes, CLI flags) demand high precision (higher threshold).
        - Short / exploratory queries allow lower thresholds to explore candidates.
        """
        words = re.findall(r"\b\w+\b", query)
        token_count = len(words)

        has_exact_identifier = bool(re.search(r"\b(ERR_[A-Z0-9_]+|--[a-z0-9-]+)\b", query))
        has_ambiguity_marker = bool(re.search(r"\b(maybe|what about|general|overview|explain)\b", query, re.IGNORECASE))

        threshold = self.base_threshold

        if has_exact_identifier:
            threshold += 0.20  # Demand high exact-match evidence
        elif has_ambiguity_marker:
            threshold -= 0.15  # Loosen threshold to allow exploratory context

        # Fine adjustment based on query length: very short queries need slight relaxation
        if token_count <= 3:
            threshold -= 0.05
        elif token_count >= 12:
            threshold += 0.05

        return float(min(max(threshold, self.min_threshold), self.max_threshold))


def test_challenge_1() -> None:
    print("Running Challenge 1: Adaptive Confidence Calibrator...")
    calibrator = AdaptiveConfidenceCalibrator()

    th_exact = calibrator.compute_threshold("What causes ERR_AUTH_EXPIRED_042 in production?")
    th_vague = calibrator.compute_threshold("General overview and maybe some architecture details")

    print(f"Exact identifier query threshold: {th_exact:.2f}")
    print(f"Ambiguous exploratory query threshold: {th_vague:.2f}")

    assert th_exact > th_vague, f"Expected exact threshold ({th_exact}) > ambiguous threshold ({th_vague})"
    assert th_exact >= 0.75, "Exact identifier threshold should be >= 0.75"
    assert th_vague <= 0.45, "Ambiguous query threshold should be <= 0.45"
    print("✅ Challenge 1 passed!")


# ---------------------------------------------------------------------------
# Challenge 2: Multi-Step Sub-Query Decomposer
# ---------------------------------------------------------------------------

class MultiStepSubQueryDecomposer:
    """Decomposes compound questions into sequential SQL metric lookups and document retrieval."""

    def __init__(self, db_conn: sqlite3.Connection, doc_catalog: dict[str, dict]):
        self.db_conn = db_conn
        self.doc_catalog = doc_catalog

    def resolve_compound_query(self, query: str) -> dict:
        """Resolves: 'Find the owner of the service with the highest p99 latency'."""
        # Step 1: Detect metric extreme in query
        if "highest p99" in query.lower() or "max p99" in query.lower():
            sql = "SELECT service_id, p99_latency_ms FROM service_metrics ORDER BY p99_latency_ms DESC LIMIT 1"
            cursor = self.db_conn.cursor()
            cursor.execute(sql)
            row = cursor.fetchone()
            if not row:
                return {"error": "No records found in database"}
            worst_service, max_latency = row[0], row[1]
        else:
            return {"error": "Unsupported compound pattern"}

        # Step 2: Document lookup for the identified entity
        doc_info = self.doc_catalog.get(worst_service, {})
        owner = doc_info.get("owner", "unknown-team")
        doc_summary = doc_info.get("doc", "No doc available")

        return {
            "query": query,
            "step1_sql": sql,
            "step1_result": {"service": worst_service, "p99_latency_ms": max_latency},
            "step2_entity": worst_service,
            "owner": owner,
            "doc": doc_summary,
            "final_answer": f"Service '{worst_service}' has the highest p99 latency ({max_latency} ms), owned by {owner}.",
        }


def test_challenge_2() -> None:
    print("Running Challenge 2: Multi-Step Sub-Query Decomposer...")
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE service_metrics (service_id TEXT PRIMARY KEY, p99_latency_ms REAL);")
    cur.executemany("INSERT INTO service_metrics VALUES (?, ?)", [
        ("auth-token-service", 14.2),
        ("customer-profile-service", 28.5),
        ("rag-assistant-service", 420.0),
        ("billing-api", 110.0),
    ])
    conn.commit()

    docs = {
        "rag-assistant-service": {"owner": "ai-team", "doc": "Enterprise Q&A assistant service."},
        "billing-api": {"owner": "fin-team", "doc": "Billing processor."},
    }

    decomposer = MultiStepSubQueryDecomposer(conn, docs)
    result = decomposer.resolve_compound_query("Find the owner of the service with the highest p99 latency")
    print(f"Decomposition result: {result['final_answer']}")

    assert result["step1_result"]["service"] == "rag-assistant-service"
    assert result["owner"] == "ai-team"
    print("✅ Challenge 2 passed!")


def main() -> None:
    test_challenge_1()
    test_challenge_2()

    fig, ax = plt.subplots(figsize=(4, 2))
    ax.bar(["Challenge 1", "Challenge 2"], [1.0, 1.0], color="#2563eb")
    ax.set_ylim(0, 1.2)
    ax.set_title("06 Solutions Parity Pass")
    plt.tight_layout()
    plt.close(fig)
    print("All Notebook 06 Challenge Solutions Passed Successfully!")


if __name__ == "__main__":
    main()
