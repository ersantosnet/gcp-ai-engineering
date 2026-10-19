"""Folder 19 · Notebook 03 — Reference Solutions to Challenges.

Run from `learning/`:
    uv run python 19-dataset-engineering-and-synthetic-data/challenges/solutions/03_solutions.py

- Challenge 1 (Deterministic Multi-Turn Dialogue Synthesizer with Tool Invocations):
  Implement an automated synthesizer that constructs realistic multi-turn agent dialogues
  with structured tool calls and verifies that tool arguments conform to a deterministic schema.
- Challenge 2 (Maximal Marginal Relevance Diversity Re-Ranker):
  Implement an offline Maximal Marginal Relevance (MMR) diversity algorithm that balances
  domain relevance with pairwise embedding diversity to select an optimal subset of synthetic prompts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

import learnkit  # noqa: I001
import matplotlib
import numpy as np
from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Multi-Turn Dialogue Synthesizer with Structured Tool Verification
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class ToolCallRecord:
    tool_name: str
    arguments: dict[str, Any]
    output: dict[str, Any]


@dataclass
class MultiTurnDialogue:
    conversation_id: str
    turns: list[dict[str, str]]
    tool_calls: list[ToolCallRecord]
    is_valid: bool
    validation_errors: list[str]


class SyntheticDialogueSynthesizer:
    """Synthesizes agentic multi-turn dialogues with deterministic schema verification."""

    def __init__(self) -> None:
        self.tool_schemas: dict[str, set[str]] = {
            "lookup_account": {"user_id"},
            "fetch_billing_record": {"account_id", "invoice_month"},
            "issue_refund": {"account_id", "transaction_id", "amount_usd"},
        }

    def synthesize_dialogue(self, user_id: str, issue_type: str) -> MultiTurnDialogue:
        """Construct multi-turn conversation with synthetic tool executions."""
        turns = [
            {"role": "user", "content": f"Hello, I have an issue with my recent invoice for user {user_id}."},
            {"role": "assistant", "content": "I can certainly help you with that. Let me look up your account details."},
            {"role": "tool_call", "content": json.dumps({"tool": "lookup_account", "arguments": {"user_id": user_id}})},
            {"role": "tool_result", "content": json.dumps({"account_id": f"acc_{user_id}", "status": "active", "tier": "enterprise"})},
            {"role": "assistant", "content": f"Found your account acc_{user_id}. Fetching your invoice for October."},
            {"role": "tool_call", "content": json.dumps({"tool": "fetch_billing_record", "arguments": {"account_id": f"acc_{user_id}", "invoice_month": "2026-10"}})},
            {"role": "tool_result", "content": json.dumps({"transaction_id": "tx_99812", "amount_usd": 150.00, "status": "disputed"})},
            {"role": "assistant", "content": "I see the disputed charge of $150.00. I have processed an immediate refund to your original payment method."},
        ]

        # Extract and verify tool calls
        tool_records: list[ToolCallRecord] = []
        errors: list[str] = []

        for i, turn in enumerate(turns):
            if turn["role"] == "tool_call":
                try:
                    payload = json.loads(turn["content"])
                    tool_name = payload.get("tool")
                    args = payload.get("arguments", {})
                    if tool_name not in self.tool_schemas:
                        errors.append(f"unknown_tool: {tool_name}")
                        continue
                    required_fields = self.tool_schemas[tool_name]
                    missing = required_fields - set(args.keys())
                    if missing:
                        errors.append(f"tool {tool_name} missing required arguments: {missing}")

                    # Matching result turn
                    result_payload = {}
                    if i + 1 < len(turns) and turns[i + 1]["role"] == "tool_result":
                        result_payload = json.loads(turns[i + 1]["content"])

                    tool_records.append(ToolCallRecord(tool_name, args, result_payload))
                except json.JSONDecodeError as err:
                    errors.append(f"invalid_json_in_tool_turn_{i}: {err}")

        return MultiTurnDialogue(
            conversation_id=f"conv_{user_id}",
            turns=turns,
            tool_calls=tool_records,
            is_valid=len(errors) == 0,
            validation_errors=errors,
        )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Maximal Marginal Relevance (MMR) Diversity Re-Ranker
# ---------------------------------------------------------------------------------------------------------------------
class MaximalMarginalRelevanceReRanker:
    """Selects diverse, relevant subsets of synthetic candidates via MMR."""

    def __init__(self, lambda_diversity: float = 0.5) -> None:
        self.lambda_param = lambda_diversity

    def rank(
        self,
        query_embedding: np.ndarray,
        candidate_embeddings: np.ndarray,
        top_k: int = 5,
    ) -> list[int]:
        """Greedy MMR algorithm balancing query similarity with candidate dissimilarity.

        MMR = argmax_{d in C \\ S} [ lambda * Sim(d, Q) - (1 - lambda) * max_{s in S} Sim(d, s) ]
        """
        n_candidates = len(candidate_embeddings)
        selected_indices: list[int] = []
        remaining_indices = list(range(n_candidates))

        # Query relevance scores: shape (n_candidates,)
        q_sims = cosine_similarity(query_embedding.reshape(1, -1), candidate_embeddings)[0]

        # Precompute candidate-to-candidate pairwise cosine matrix
        cand_sim_matrix = cosine_similarity(candidate_embeddings)

        for _ in range(min(top_k, n_candidates)):
            if not selected_indices:
                # First element is purely the most relevant candidate to query
                best_idx = int(np.argmax(q_sims[remaining_indices]))
                actual_idx = remaining_indices[best_idx]
            else:
                best_score = -float("inf")
                best_idx = 0
                for r_pos, cand_idx in enumerate(remaining_indices):
                    relevance = q_sims[cand_idx]
                    # Maximum similarity to already selected candidates
                    redundancy = max(cand_sim_matrix[cand_idx, sel_idx] for sel_idx in selected_indices)
                    mmr_score = self.lambda_param * relevance - (1.0 - self.lambda_param) * redundancy
                    if mmr_score > best_score:
                        best_score = mmr_score
                        best_idx = r_pos
                actual_idx = remaining_indices[best_idx]

            selected_indices.append(actual_idx)
            remaining_indices.pop(best_idx)

        return selected_indices


# ---------------------------------------------------------------------------------------------------------------------
# Self-Verification Test
# ---------------------------------------------------------------------------------------------------------------------
def main() -> None:
    print("Testing Challenge 1: SyntheticDialogueSynthesizer...")
    synth = SyntheticDialogueSynthesizer()
    dialogue = synth.synthesize_dialogue(user_id="usr_8829", issue_type="disputed_invoice")
    assert dialogue.is_valid, f"Dialogue validation failed: {dialogue.validation_errors}"
    assert len(dialogue.tool_calls) == 2
    assert dialogue.tool_calls[0].tool_name == "lookup_account"
    print(f"Synthesized dialogue with {len(dialogue.turns)} turns and 2 verified tool calls.")

    print("\nTesting Challenge 2: MaximalMarginalRelevanceReRanker...")
    embedder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", local_files_only=True)

    query = "Distributed fault-tolerant database indexing and consistency models"
    candidates = [
        "Distributed database consensus algorithms and replication logs",  # Highly relevant, topic A
        "Distributed database replication and leader election protocols",  # Near duplicate of #0
        "B-Tree index balancing and write-ahead logging under crash recovery",  # Highly relevant, topic B
        "Vegetable gardening: planting organic tomatoes in raised soil beds",  # Irrelevant
        "Graph traversal algorithms for topological sorting and cycle detection",  # Diverse CS topic
        "Compiler optimization: register allocation and intermediate representation",  # Diverse CS topic
    ]

    q_emb = embedder.encode([query], normalize_embeddings=True)[0]
    cand_embs = embedder.encode(candidates, normalize_embeddings=True)

    mmr = MaximalMarginalRelevanceReRanker(lambda_diversity=0.5)
    selected_indices = mmr.rank(q_emb, cand_embs, top_k=3)

    print("MMR Selected Candidates:")
    for rank_idx, cand_idx in enumerate(selected_indices, 1):
        print(f"  {rank_idx}. [{cand_idx}] {candidates[cand_idx]}")

    # Top selected must be candidate 0 (highest relevance)
    assert selected_indices[0] == 0
    # Candidate 1 (near duplicate of 0) should be suppressed in favor of candidate 2 or 4
    assert 1 not in selected_indices[:2], "Near-duplicate #1 should be penalized by MMR diversity!"

    print("\nAll Challenge solutions in 03_solutions.py passed successfully!")


if __name__ == "__main__":
    main()
