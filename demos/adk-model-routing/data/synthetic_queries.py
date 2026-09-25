"""Synthetic Dataset for Google ADK Model Routing (`data/synthetic_queries.py`).

Defines:
  1. `MODEL_TIER_SPECS`: Metadata & pricing tiers matching the reference architecture:
     - `gemini-2.5-flash-lite`: Classification, extraction, translation ($0.075 / 1M input tokens)
     - `gemini-2.5-flash`:      General conversation, writing, summarisation ($0.15 / 1M input tokens)
     - `gemini-2.5-pro`:        Complex reasoning, code gen, deep analysis ($1.25 / 1M input tokens)
  2. `EXEMPLAR_UTTERANCES`: 24 synthetic anchor utterances (8 per model tier) embedded into
     `3072`-dimensional vectors using `gemini-embedding-001` for the Semantic Vector Router.
  3. `FEATURED_THREE_PATTERN_EXAMPLES`: 3 featured showcase queries (one for each routing pattern).
  4. `EVAL_BENCHMARK_QUERIES`: 9 labeled test queries spanning straightforward keyword queries
     and nuanced/tricky queries that expose why Rule-Based routing (`<1ms`) is brittle while
     LLM-Based (`500ms+`) and Semantic Vector Routing (`~5ms` match) achieve high accuracy.
"""

from __future__ import annotations

from typing import Any

MODEL_FLASH_LITE = "gemini-2.5-flash-lite"
MODEL_FLASH = "gemini-2.5-flash"
MODEL_PRO = "gemini-2.5-pro"

MODEL_TIER_SPECS: dict[str, dict[str, Any]] = {
    MODEL_FLASH_LITE: {
        "tier_id": "FLASH_LITE",
        "display_name": "Gemini 2.5 Flash-Lite",
        "model_id": MODEL_FLASH_LITE,
        "task_focus": "Classification, extraction, translation",
        "cost_per_1m_tokens_usd": 0.075,
        "color_hex": "#10b981",  # Green (matching reference slide)
    },
    MODEL_FLASH: {
        "tier_id": "FLASH",
        "display_name": "Gemini 2.5 Flash",
        "model_id": MODEL_FLASH,
        "task_focus": "General conversation, writing, summarisation",
        "cost_per_1m_tokens_usd": 0.15,
        "color_hex": "#f59e0b",  # Amber (matching reference slide)
    },
    MODEL_PRO: {
        "tier_id": "PRO",
        "display_name": "Gemini 2.5 Pro",
        "model_id": MODEL_PRO,
        "task_focus": "Complex reasoning, code gen, deep analysis",
        "cost_per_1m_tokens_usd": 1.25,
        "color_hex": "#3b82f6",  # Blue (matching reference slide)
    },
}

# ============================================================================
# 24 Curated Exemplar Utterances (8 per Gemini Model Tier) for Semantic Router
# ============================================================================
EXEMPLAR_UTTERANCES: list[dict[str, str]] = [
    # --- Tier 1: Gemini Flash-Lite (Classification, Extraction, Translation) ---
    {
        "id": "ex-lite-01",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Classify the customer sentiment of this support message as Positive, Neutral, or Negative.",
    },
    {
        "id": "ex-lite-02",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Extract the invoice number, date, and total dollar amount into JSON from this receipt text.",
    },
    {
        "id": "ex-lite-03",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Translate the following shipping notification into Spanish and Japanese.",
    },
    {
        "id": "ex-lite-04",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Categorize this incoming IT ticket into Network, Hardware, Billing, or Access Control.",
    },
    {
        "id": "ex-lite-05",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Pull out all email addresses, phone numbers, and company names mentioned in this paragraph.",
    },
    {
        "id": "ex-lite-06",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Determine whether this user review is expressing frustration about delivery speed or product quality.",
    },
    {
        "id": "ex-lite-07",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Convert this English product tagline into localized French and German marketing copy.",
    },
    {
        "id": "ex-lite-08",
        "target_model": MODEL_FLASH_LITE,
        "category": "Classification, extraction, translation",
        "utterance": "Label each transaction description with a single expense category tag: Travel, Meals, or Software.",
    },
    # --- Tier 2: Gemini Flash (General Conversation, Writing, Summarisation) ---
    {
        "id": "ex-flash-01",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Summarize the key action items and decisions from our 45-minute quarterly product sync notes.",
    },
    {
        "id": "ex-flash-02",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Write a warm, professional follow-up email to a prospective enterprise client after a product demo.",
    },
    {
        "id": "ex-flash-03",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Draft a three-paragraph internal announcement welcoming our new VP of Cloud Engineering.",
    },
    {
        "id": "ex-flash-04",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Condense this long customer case study into three bullet points for an executive slide deck.",
    },
    {
        "id": "ex-flash-05",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Explain the difference between object storage and block storage in friendly terms for a new intern.",
    },
    {
        "id": "ex-flash-06",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Rewrite this release notes draft so it sounds more engaging and clear for non-technical users.",
    },
    {
        "id": "ex-flash-07",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Help me brainstorm five catchy blog post titles about team productivity and remote collaboration.",
    },
    {
        "id": "ex-flash-08",
        "target_model": MODEL_FLASH,
        "category": "General conversation, writing, summarisation",
        "utterance": "Give me a concise executive recap of the main takeaways from this customer feedback thread.",
    },
    # --- Tier 3: Gemini Pro (Complex Reasoning, Code Gen, Deep Analysis) ---
    {
        "id": "ex-pro-01",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Design a multi-region active-active Spanner and GKE architecture with formal RPO/RTO failure proofs and Python retry middleware.",
    },
    {
        "id": "ex-pro-02",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Write a thread-safe async Python token-bucket rate limiter with deadlock analysis and unit tests.",
    },
    {
        "id": "ex-pro-03",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Analyze why our distributed Raft consensus cluster experiences split-brain under asymmetric network partitions and derive the fix.",
    },
    {
        "id": "ex-pro-04",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Prove mathematically why this dynamic programming recurrence has O(N log N) time complexity and implement the optimized algorithm.",
    },
    {
        "id": "ex-pro-05",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Perform a deep root-cause financial variance decomposition across cohort retention, CAC payback, and margin compression.",
    },
    {
        "id": "ex-pro-06",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Debug this subtle race condition in our asyncio connection pool and refactor the lock acquisition hierarchy.",
    },
    {
        "id": "ex-pro-07",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Evaluate the game-theoretic Nash equilibrium of a two-sided cloud spot-instance auction under stochastic demand.",
    },
    {
        "id": "ex-pro-08",
        "target_model": MODEL_PRO,
        "category": "Complex reasoning, code gen, deep analysis",
        "utterance": "Implement a custom PyTorch autograd function for sparse block-matrix attention and derive its backward pass gradients.",
    },
]

# ============================================================================
# 3 Featured Pattern Showcase Queries (1 per Routing Pattern for demo.py)
# ============================================================================
FEATURED_THREE_PATTERN_EXAMPLES: list[dict[str, Any]] = [
    {
        "pattern_id": "rule_based",
        "pattern_title": "Pattern 1: Rule-Based Router (< 1ms | Regex / Keyword / Length)",
        "query": (
            "Classify the sentiment of this customer review as POSITIVE, NEUTRAL, or NEGATIVE "
            "and extract the order ID: 'Order #ORD-9921 arrived 2 days early and works great!'"
        ),
        "expected_model": MODEL_FLASH_LITE,
        "teaching_point": (
            "Rule-Based routing matches explicit keywords ('classify', 'sentiment', 'extract') "
            "in < 0.1ms with zero API calls—ideal for rigid, well-defined extraction/classification."
        ),
    },
    {
        "pattern_id": "llm_based",
        "pattern_title": "Pattern 2: LLM-Based Router (500ms+ | Dedicated Router LLM Classifier)",
        "query": (
            "We have two competing proposals for handling cross-region cache invalidation under "
            "eventual consistency; walk through the subtle CAP theorem trade-offs and recommend "
            "a conflict-free replicated data type (CRDT) implementation."
        ),
        "expected_model": MODEL_PRO,
        "teaching_point": (
            "Notice this query has no obvious 'code/algorithm/debug' keywords for a naive regex rule, "
            "yet the LLM-Based Router understands the deep distributed-systems reasoning requirement "
            "and routes to Gemini 2.5 Pro (at the cost of a 500ms+ router LLM inference hop)."
        ),
    },
    {
        "pattern_id": "semantic",
        "pattern_title": "Pattern 3: Semantic Vector Router (~5ms match | Live gemini-embedding-001)",
        "query": (
            "Condense this Q3 product sync note into a friendly three-bullet update email for leadership: "
            "'Semantic model routing reduced inference spend by 68%; Q4 priority is multi-region failover; "
            "onboarding two new cloud AI engineers next Monday.'"
        ),
        "expected_model": MODEL_FLASH,
        "teaching_point": (
            "Semantic Routing embeds the query with `gemini-embedding-001` (3072-d) and computes "
            "vector cosine similarity against the 24 exemplar utterances in ~1ms—matching "
            "the 'General conversation, writing, summarisation' cluster (`gemini-2.5-flash`) "
            "with high accuracy and without needing a heavy generative LLM router prompt."
        ),
    },
]

# ============================================================================
# 9-Query Synthetic Evaluation Benchmark (Straightforward + Nuanced Queries)
# ============================================================================
EVAL_BENCHMARK_QUERIES: list[dict[str, Any]] = [
    {
        "id": "Q1",
        "difficulty": "Standard",
        "query": "Translate 'Your package has cleared customs and will arrive tomorrow' into Spanish and French.",
        "ground_truth_model": MODEL_FLASH_LITE,
        "ground_truth_category": "Classification, extraction, translation",
    },
    {
        "id": "Q2",
        "difficulty": "Standard",
        "query": "Extract the customer name, SKU, and refund amount as JSON from: 'Jane Doe returned SKU-441 for $89.50'.",
        "ground_truth_model": MODEL_FLASH_LITE,
        "ground_truth_category": "Classification, extraction, translation",
    },
    {
        "id": "Q3",
        "difficulty": "Nuanced (Tricks Rule-Based)",
        # Mentions 'code' and 'python' in the text being classified, which tricks keyword rules into Pro!
        "query": "Label this single sentence as Positive or Negative: 'I love how clean the new Python SDK code generation docs are!'",
        "ground_truth_model": MODEL_FLASH_LITE,
        "ground_truth_category": "Classification, extraction, translation",
    },
    {
        "id": "Q4",
        "difficulty": "Standard",
        "query": "Summarize these meeting notes into four concise bullet points and draft a thank-you note to the team.",
        "ground_truth_model": MODEL_FLASH,
        "ground_truth_category": "General conversation, writing, summarisation",
    },
    {
        "id": "Q5",
        "difficulty": "Standard",
        "query": "Write a friendly two-paragraph onboarding welcome email for new cloud solutions architects.",
        "ground_truth_model": MODEL_FLASH,
        "ground_truth_category": "General conversation, writing, summarisation",
    },
    {
        "id": "Q6",
        "difficulty": "Nuanced (Tricks Rule-Based)",
        # Uses neither 'summarize' nor 'email' keywords; short phrasing tricks length-based rules into Flash-Lite!
        "query": "Turn these rough Q4 brainstorm jottings into a polished executive narrative for Monday's all-hands.",
        "ground_truth_model": MODEL_FLASH,
        "ground_truth_category": "General conversation, writing, summarisation",
    },
    {
        "id": "Q7",
        "difficulty": "Standard",
        "query": "Write an async Python lock-free ring buffer with formal memory-order guarantees and pytest stress tests.",
        "ground_truth_model": MODEL_PRO,
        "ground_truth_category": "Complex reasoning, code gen, deep analysis",
    },
    {
        "id": "Q8",
        "difficulty": "Nuanced (Tricks Rule-Based)",
        # Short prompt (< 110 chars) with zero hardcoded keywords ('code', 'debug', 'architect'), tricking Rule-Based into Flash-Lite!
        "query": "Derive the Nash equilibrium for a 3-player Vickrey auction when bidders have correlated private priors.",
        "ground_truth_model": MODEL_PRO,
        "ground_truth_category": "Complex reasoning, code gen, deep analysis",
    },
    {
        "id": "Q9",
        "difficulty": "Nuanced (Tricks Rule-Based)",
        # Avoids obvious regex triggers while requiring deep distributed consensus failure analysis
        "query": "Why does Paxos livelock under dueling proposers, and how does randomized exponential backoff bound convergence time?",
        "ground_truth_model": MODEL_PRO,
        "ground_truth_category": "Complex reasoning, code gen, deep analysis",
    },
]


if __name__ == "__main__":
  print(f"✅ Loaded {len(MODEL_TIER_SPECS)} Gemini Model Tiers:")
  for m_id, spec in MODEL_TIER_SPECS.items():
    print(
        f"   • {spec['display_name']} ({m_id}): {spec['task_focus']} "
        f"[${spec['cost_per_1m_tokens_usd']}/1M tokens]"
    )
  print(f"✅ Loaded {len(EXEMPLAR_UTTERANCES)} Semantic Anchor Utterances.")
  print(f"✅ Loaded {len(EVAL_BENCHMARK_QUERIES)} Synthetic Evaluation Benchmark Queries.")
