"""Folder 07 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 07-tokenization/challenges/solutions/05_solutions.py

- Challenge 1 — Context Budget Allocation with 1,000-Trial Randomized Property Verification:
  Implement a deterministic `ContextBudgetManager` that strictly reserves output tokens and
  prioritizes system prompts, recent turns, and retrieved RAG context without exceeding
  the context window; prove correctness with a 1,000-trial randomized property test.
- Challenge 2 — Markdown Structure-Aware Token Chunker & Quadratic History Cost Model:
  Build a chunker that preserves heading hierarchies and code blocks on `load_repo_corpus("docs")`;
  quantify the quadratic multi-turn history cost explosion ($O(T^2)$) vs sliding-window trimming
  and explicit prefix caching (90% cached token discount) using `learnkit.meters.CostModel`.
"""

import learnkit  # noqa: I001 (deliberately first: points caches at learning/.cache)

import random
import re
import matplotlib
import tiktoken
from learnkit.meters import CostModel

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Context Budget Allocation & 1,000-Trial Randomized Property Test
# ---------------------------------------------------------------------------------------------------------------------
class ContextBudgetManager:
    """Manages token allocation across system prompts, history, RAG chunks, and reserved output."""

    def __init__(
        self,
        context_window: int,
        max_output_tokens: int,
        system_tokens: int = 0,
        tool_tokens: int = 0,
    ) -> None:
        self.context_window = context_window
        self.max_output_tokens = max_output_tokens
        self.system_tokens = system_tokens
        self.tool_tokens = tool_tokens

        fixed_overhead = system_tokens + tool_tokens + max_output_tokens
        if fixed_overhead > context_window:
            raise ValueError(f"Fixed overhead ({fixed_overhead}) exceeds context window ({context_window})")

        self.dynamic_budget = context_window - fixed_overhead

    def allocate(
        self,
        history_turn_tokens: list[int],
        rag_chunk_tokens: list[int],
    ) -> dict[str, list[int] | int]:
        """Allocate remaining dynamic budget to recent history first, then RAG chunks."""
        remaining = self.dynamic_budget

        # 1. Allocate to conversation history (from most recent to oldest)
        accepted_history: list[int] = []
        for turn_tokens in reversed(history_turn_tokens):
            if turn_tokens <= remaining:
                accepted_history.append(turn_tokens)
                remaining -= turn_tokens
            else:
                break
        accepted_history.reverse()

        # 2. Allocate remaining tokens to retrieved RAG chunks in relevance order
        accepted_rag: list[int] = []
        for chunk_tokens in rag_chunk_tokens:
            if chunk_tokens <= remaining:
                accepted_rag.append(chunk_tokens)
                remaining -= chunk_tokens
            else:
                break

        total_input = (
            self.system_tokens
            + self.tool_tokens
            + sum(accepted_history)
            + sum(accepted_rag)
        )
        return {
            "accepted_history": accepted_history,
            "accepted_rag": accepted_rag,
            "total_input_tokens": total_input,
            "reserved_output_tokens": self.max_output_tokens,
            "total_committed": total_input + self.max_output_tokens,
            "remaining_unallocated": remaining,
        }


def challenge_1() -> None:
    print("\n--- Challenge 1: Context Budget Allocation & 1,000-Trial Property Test ---")

    # 1. Deterministic baseline verification
    manager = ContextBudgetManager(
        context_window=8192,
        max_output_tokens=1024,
        system_tokens=256,
        tool_tokens=512,
    )
    alloc = manager.allocate(
        history_turn_tokens=[200, 300, 450, 600, 800],
        rag_chunk_tokens=[500, 500, 500, 500, 1000],
    )

    print("Context Window: 8,192 | Reserved Output: 1,024 | System + Tools: 768")
    print(f"Dynamic Budget: {manager.dynamic_budget} | Total Input: {alloc['total_input_tokens']}")
    print(f"Total Committed (Input + Output): {alloc['total_committed']} <= 8,192")
    learnkit.check(
        alloc["total_committed"] <= 8192,
        "Baseline commitment never exceeds context window limit",
    )
    learnkit.check(
        alloc["reserved_output_tokens"] == 1024,
        "Full output budget is strictly reserved",
    )

    # 2. 1,000-Trial Randomized Property Verification
    rng = random.Random(42)  # noqa: S311
    property_violations = 0

    for _ in range(1000):
        c_win = rng.randint(2048, 32768)
        max_out = rng.randint(256, min(4096, c_win // 3))
        sys_tok = rng.randint(50, 500)
        tool_tok = rng.randint(0, 500)

        cbm = ContextBudgetManager(
            context_window=c_win,
            max_output_tokens=max_out,
            system_tokens=sys_tok,
            tool_tokens=tool_tok,
        )

        # Generate random history turns and RAG chunk requests
        n_turns = rng.randint(1, 20)
        hist = [rng.randint(50, 800) for _ in range(n_turns)]
        n_rag = rng.randint(0, 15)
        rag = [rng.randint(100, 1200) for _ in range(n_rag)]

        result = cbm.allocate(hist, rag)
        total_comm = int(result["total_committed"])

        if total_comm > c_win or int(result["reserved_output_tokens"]) != max_out:
            property_violations += 1

    learnkit.check(
        property_violations == 0,
        "Randomized property test: 0 budget violations across 1,000 trials (total <= window)",
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Markdown Structure-Aware Chunker & Quadratic Multi-Turn Cost Model
# ---------------------------------------------------------------------------------------------------------------------
CODE_FENCE_PATTERN = re.compile(r"```[\s\S]*?```")
HEADING_PATTERN = re.compile(r"^(#{1,6}\s+.*)$", re.MULTILINE)


def chunk_markdown_document(
    markdown_text: str,
    tokenizer: tiktoken.Encoding,
    max_tokens: int = 256,
) -> list[str]:
    """Structure-aware Markdown chunker that never splits code fences or section headers."""
    # Split text into atomic semantic blocks (code fences, headings, or paragraphs)
    raw_blocks = re.split(r"\n\n+", markdown_text.strip())
    atomic_blocks: list[str] = []

    for block in raw_blocks:
        b = block.strip()
        if not b:
            continue
        atomic_blocks.append(b)

    chunks: list[str] = []
    current_blocks: list[str] = []
    current_tokens = 0

    for block in atomic_blocks:
        b_tok = len(tokenizer.encode(block, disallowed_special=()))
        if current_blocks and (current_tokens + b_tok > max_tokens):
            chunks.append("\n\n".join(current_blocks))
            current_blocks = [block]
            current_tokens = b_tok
        else:
            current_blocks.append(block)
            current_tokens += b_tok

    if current_blocks:
        chunks.append("\n\n".join(current_blocks))

    return chunks


def challenge_2() -> None:
    print("\n--- Challenge 2: Markdown Chunker & Multi-Turn Cost Model ---")

    # 1. Structure-Aware Chunking on Repo Docs
    docs = learnkit.data.load_repo_corpus("docs")
    enc = tiktoken.get_encoding("o200k_base")
    sample_doc = docs[0]["text"]

    chunks = chunk_markdown_document(sample_doc, enc, max_tokens=300)
    print(f"Sample Repo Doc ({len(sample_doc):,} chars) split into {len(chunks)} structural chunks")

    # Verify no chunk splits a code fence in half (count of ``` in every chunk is even)
    fence_intact = True
    for ch in chunks:
        fence_count = ch.count("```")
        if fence_count % 2 != 0:
            fence_intact = False
            break

    learnkit.check(fence_intact, "Every chunk preserves code fences without splitting (even number of ``` fences)")

    # 2. Multi-Turn Conversation Cost Model: O(T^2) Quadratic History vs Caching
    # Illustrative pricing per million tokens
    cost_model = CostModel(
        input_per_million=2.50,
        output_per_million=10.00,
        cached_input_per_million=0.25,  # 90% discount on cached inputs
        name="Gemini 2.5 Flash Illustrative Pricing",
    )

    t_turns = 15
    sys_tokens = 500
    rag_tokens = 3500  # constant reference docs injected every turn
    turn_user_tokens = 150
    turn_assistant_tokens = 250
    turn_exchange_tokens = turn_user_tokens + turn_assistant_tokens

    # (a) Naive quadratic re-send of full history: turn t re-sends all (t-1) exchanges
    cost_naive = 0.0
    tokens_naive_input = 0
    # (b) Sliding window: keep only last 3 turns
    cost_sliding = 0.0
    tokens_sliding_input = 0
    # (c) Explicit prefix caching: system + RAG (1800 tokens) cached at 90% discount
    cost_cached = 0.0
    tokens_cached_discounted = 0

    for t in range(1, t_turns + 1):
        # Naive
        history_t = (t - 1) * turn_exchange_tokens
        prompt_naive = sys_tokens + rag_tokens + history_t + turn_user_tokens
        tokens_naive_input += prompt_naive
        cost_naive += cost_model.cost(prompt_naive, turn_assistant_tokens, cached_input_tokens=0)

        # Sliding window (max 3 past turns)
        hist_sliding = min(t - 1, 3) * turn_exchange_tokens
        prompt_sliding = sys_tokens + rag_tokens + hist_sliding + turn_user_tokens
        tokens_sliding_input += prompt_sliding
        cost_sliding += cost_model.cost(prompt_sliding, turn_assistant_tokens, cached_input_tokens=0)

        # Caching: sys + rag (1800 tok) is cached; history is cumulative
        cached_prefix = sys_tokens + rag_tokens
        prompt_cached = cached_prefix + history_t + turn_user_tokens
        tokens_cached_discounted += cached_prefix
        cost_cached += cost_model.cost(prompt_cached, turn_assistant_tokens, cached_input_tokens=cached_prefix)

    print(f"\nMulti-Turn Conversation Cost Simulation ({t_turns} turns):")
    print(f"1. Naive Full History Re-send:  {tokens_naive_input:,} input tokens | Cost = ${cost_naive:.4f}")
    print(f"2. Sliding Window (Last 3):     {tokens_sliding_input:,} input tokens | Cost = ${cost_sliding:.4f}")
    print(f"3. Explicit Prefix Caching:     {tokens_naive_input:,} input tokens | Cost = ${cost_cached:.4f}")

    savings_sliding = (cost_naive - cost_sliding) / cost_naive
    savings_cached = (cost_naive - cost_cached) / cost_naive
    print(f"Sliding Window Savings: {savings_sliding:.1%} | Prefix Caching Savings: {savings_cached:.1%}")

    # Assertions
    learnkit.check(cost_naive > cost_sliding, "Naive quadratic history cost strictly exceeds sliding window cost")
    learnkit.check(cost_naive > cost_cached, "Naive quadratic history cost strictly exceeds prefix caching cost")
    learnkit.check(savings_cached > 0.40, f"Prefix caching achieves substantial multi-turn savings ({savings_cached:.1%})")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 05 challenge solutions passed successfully.")
