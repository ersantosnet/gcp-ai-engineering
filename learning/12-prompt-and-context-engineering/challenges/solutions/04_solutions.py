"""Folder 12 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 12-prompt-and-context-engineering/challenges/solutions/04_solutions.py

- Challenge 1: Dynamic Context Compactor producing structured state summaries of older turns.
- Challenge 2: Cache-Aligned Prompt Layout to maximize prefix stability for Gemini Context Caching.
"""

import learnkit  # noqa: I001

from dataclasses import dataclass
import matplotlib

matplotlib.use("Agg")
learnkit.setup()


# =====================================================================
# Challenge 1: Dynamic Context Compactor
# =====================================================================
@dataclass
class Turn:
    role: str
    content: str


def summarize_and_compact_history(turns: list[Turn], keep_recent: int = 3) -> tuple[str, list[Turn]]:
    """Compacts turns older than `keep_recent` into a single structured summary block."""
    if len(turns) <= keep_recent:
        return "", turns

    older_turns = turns[:-keep_recent]
    recent_turns = turns[-keep_recent:]

    # Extract user goals and system findings from older turns
    actions = []
    for t in older_turns:
        if t.role == "tool":
            actions.append(f"Observation: {t.content[:40]}...")
        elif t.role == "assistant":
            actions.append(f"Action: {t.content[:40]}...")

    compact_summary = "### CONVERSATION_STATE_SUMMARY\n- History: " + "; ".join(actions)
    return compact_summary, recent_turns


# =====================================================================
# Challenge 2: Gemini Cache-Aligned Layout
# =====================================================================
@dataclass
class LayoutBlock:
    name: str
    content: str
    is_static_prefix: bool  # True for system instructions and tool declarations


def assemble_cache_aligned_prompt(blocks: list[LayoutBlock]) -> str:
    """Assembles prompt ensuring all static, immutable blocks appear strictly at the top.

    This ensures that prefix hashes match across turns, enabling 90% input token cost
    discounts via Gemini Context Caching.
    """
    static_blocks = [b for b in blocks if b.is_static_prefix]
    dynamic_blocks = [b for b in blocks if not b.is_static_prefix]

    assembled = []
    # 1. Pinned static prefix first
    assembled.append("<!-- CACHED_PREFIX_BEGIN -->")
    for b in static_blocks:
        assembled.append(f"### {b.name.upper()}\n{b.content.strip()}")
    assembled.append("<!-- CACHED_PREFIX_END -->")

    # 2. Dynamic content appended strictly at the tail
    for b in dynamic_blocks:
        assembled.append(f"### {b.name.upper()}\n{b.content.strip()}")

    return "\n\n".join(assembled)


def main() -> None:
    print("Testing Challenge 1: Dynamic Context Compactor...")
    sample_turns = [
        Turn(role="user", content="Investigate database connection timeout."),
        Turn(role="assistant", content="Running query_connection_pool tool."),
        Turn(role="tool", content="CRITICAL: Pool exhausted by client 10.0.1.4"),
        Turn(role="assistant", content="Checking client 10.0.1.4 traffic logs."),
        Turn(role="tool", content="Found batch exporter running unindexed query."),
        Turn(role="assistant", content="Recommending killing batch export process."),
    ]

    summary, recent = summarize_and_compact_history(sample_turns, keep_recent=2)
    print("Generated Summary:\n", summary)
    print("Recent turns kept:", len(recent))

    learnkit.check(len(recent) == 2, "Must retain exactly 2 recent turns")
    learnkit.check("### CONVERSATION_STATE_SUMMARY" in summary, "Summary must be present")
    learnkit.check("Pool exhausted" in summary, "Summary must capture key diagnostic findings")

    print("\nTesting Challenge 2: Gemini Cache-Aligned Layout...")
    blocks = [
        LayoutBlock(name="recent_user_query", content="Kill the batch process.", is_static_prefix=False),
        LayoutBlock(name="system_instructions", content="You are an SRE agent.", is_static_prefix=True),
        LayoutBlock(name="tool_declarations", content="Tools: [kill_process, query_logs]", is_static_prefix=True),
        LayoutBlock(name="conversation_summary", content="Previous actions summarized.", is_static_prefix=False),
    ]

    aligned_prompt = assemble_cache_aligned_prompt(blocks)
    print("Cache-aligned prompt preview:\n", aligned_prompt[:300])

    # Assert static blocks appear before CACHED_PREFIX_END and dynamic blocks after
    prefix_end_idx = aligned_prompt.find("<!-- CACHED_PREFIX_END -->")
    learnkit.check(aligned_prompt.find("SYSTEM_INSTRUCTIONS") < prefix_end_idx, "System instructions must be in cached prefix")
    learnkit.check(aligned_prompt.find("TOOL_DECLARATIONS") < prefix_end_idx, "Tool declarations must be in cached prefix")
    learnkit.check(aligned_prompt.find("RECENT_USER_QUERY") > prefix_end_idx, "Dynamic user query must appear after cached prefix")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
