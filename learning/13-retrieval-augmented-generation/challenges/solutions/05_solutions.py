#!/usr/bin/env python3
"""Solutions for Folder 13 (Retrieval-Augmented Generation) — Notebook 05 Challenges.

Challenge 1: Cycle-Safe Path Tracer with Hop Weights
Challenge 2: Text-to-SQL Schema Drift Guard
"""

from __future__ import annotations

import re
import sqlite3

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx

# ---------------------------------------------------------------------------
# Challenge 1: Cycle-Safe Path Tracer with Hop Weights
# ---------------------------------------------------------------------------

def find_all_causal_paths_cycle_safe(
    G: nx.MultiDiGraph,
    source_seed: str,
    target_node: str,
    max_hops: int = 4,
) -> list[list[str]]:
    """Traces all exact causal dependency paths from source_seed to target_node in a reversed graph.

    Guaranteed cycle-safe by tracking visited nodes along the current recursion path (DFS with path set).
    """
    G_rev = G.reverse(copy=True)
    all_paths: list[list[str]] = []

    def dfs(current: str, path: list[str], visited_in_path: set[str], remaining_hops: int) -> None:
        if remaining_hops < 0:
            return
        if current == target_node:
            all_paths.append(list(path))
            return
        if remaining_hops == 0:
            return

        for neighbor in G_rev.neighbors(current):
            if neighbor not in visited_in_path:
                visited_in_path.add(neighbor)
                path.append(neighbor)
                dfs(neighbor, path, visited_in_path, remaining_hops - 1)
                path.pop()
                visited_in_path.remove(neighbor)

    if source_seed in G_rev:
        dfs(source_seed, [source_seed], {source_seed}, max_hops)

    return all_paths


def test_challenge_1() -> None:
    print("Running Challenge 1: Cycle-Safe Path Tracer...")
    # Build graph with an intentional cycle to test safety:
    # A -> B -> C -> A
    # A -> B -> D
    G = nx.MultiDiGraph()
    G.add_edge("svc_b", "svc_a", key="DEPENDS_ON")
    G.add_edge("svc_c", "svc_b", key="DEPENDS_ON")
    G.add_edge("svc_a", "svc_c", key="DEPENDS_ON")  # Cycle!
    G.add_edge("svc_d", "svc_b", key="DEPENDS_ON")

    paths = find_all_causal_paths_cycle_safe(G, "svc_a", "svc_d", max_hops=3)
    print(f"Discovered paths from svc_a to svc_d: {paths}")
    assert len(paths) == 1, f"Expected 1 path, got {len(paths)}"
    assert paths[0] == ["svc_a", "svc_b", "svc_d"], f"Unexpected path: {paths[0]}"
    print("✅ Challenge 1 passed!")


# ---------------------------------------------------------------------------
# Challenge 2: Text-to-SQL Schema Drift Guard
# ---------------------------------------------------------------------------

class SchemaDriftGuard:
    """Validates SQL queries against live database catalog to reject queries targeting non-existent columns."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.schema_columns: dict[str, set[str]] = self._inspect_catalog()

    def _inspect_catalog(self) -> dict[str, set[str]]:
        cursor = self.conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        catalog = {}
        for tbl in tables:
            cursor.execute(f"PRAGMA table_info({tbl});")  # noqa: S608
            cols = {row[1].lower() for row in cursor.fetchall()}
            catalog[tbl.lower()] = cols
        return catalog

    def validate_query_columns(self, sql_query: str) -> tuple[bool, str]:
        """Checks if all referenced columns in SELECT and WHERE clauses exist in the table."""
        cleaned = sql_query.strip()
        # Extract table name
        m_tbl = re.search(r"\bFROM\s+([a-zA-Z0-9_]+)", cleaned, re.IGNORECASE)
        if not m_tbl:
            return False, "Could not determine FROM table"
        table_name = m_tbl.group(1).lower()
        if table_name not in self.schema_columns:
            return False, f"Table '{table_name}' does not exist in database schema"

        valid_cols = self.schema_columns[table_name]
        # Match prospective column identifiers (alphanumeric, not SQL keywords)
        keywords = {
            "select", "from", "where", "group", "by", "order", "asc", "desc", "limit",
            "as", "avg", "sum", "count", "min", "max", "round", "and", "or", "not", "is", "null",
        }
        tokens = re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", cleaned)
        unknown_cols = []
        for tok in tokens:
            tok_lower = tok.lower()
            if tok_lower == table_name or tok_lower in keywords:
                continue
            if tok_lower not in valid_cols and not tok.isdigit():
                unknown_cols.append(tok)

        if unknown_cols:
            return False, f"Schema Drift Detected: Columns {unknown_cols} do not exist in table '{table_name}'"
        return True, "Schema valid"


def test_challenge_2() -> None:
    print("Running Challenge 2: Text-to-SQL Schema Drift Guard...")
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE services (service_id TEXT PRIMARY KEY, tier INT, latency REAL);")

    guard = SchemaDriftGuard(conn)

    valid_sql = "SELECT service_id, latency FROM services WHERE tier = 1"
    is_valid, msg = guard.validate_query_columns(valid_sql)
    assert is_valid, f"Expected valid query, got: {msg}"

    drift_sql = "SELECT service_id, non_existent_metric_column FROM services"
    is_valid, msg = guard.validate_query_columns(drift_sql)
    assert not is_valid, "Expected drift detection to reject invalid column"
    print(f"Drift rejection message: {msg}")
    print("✅ Challenge 2 passed!")


def main() -> None:
    test_challenge_1()
    test_challenge_2()

    # Generate small validation plot (Agg backend)
    fig, ax = plt.subplots(figsize=(4, 2))
    ax.bar(["Challenge 1", "Challenge 2"], [1.0, 1.0], color="#059669")
    ax.set_ylim(0, 1.2)
    ax.set_title("05 Solutions Parity Pass")
    plt.tight_layout()
    plt.close(fig)
    print("All Notebook 05 Challenge Solutions Passed Successfully!")


if __name__ == "__main__":
    main()
