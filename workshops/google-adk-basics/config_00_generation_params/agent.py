"""Lesson: Fine-Tuning LLM Sampling with GenerateContentConfig.

Demonstrates configuring `types.GenerateContentConfig` to control sampling dynamics,
determinism, token length constraints, and reproducibility.

Usage:
  - Interactive UI: `adk web`
  - Standalone CLI: `uv run python agent_noweb.py`
"""
import os

from google.adk.agents import LlmAgent
from google.genai import types

# -----------------------------------------------------------------------------
# Detailed Model Generation Configuration
# -----------------------------------------------------------------------------
# `GenerateContentConfig` gives the engineer precise control over how Gemini samples
# candidate tokens, enforces safety thresholds, and halts generation.
generation_config = types.GenerateContentConfig(
    # [Temperature] Controls randomness of candidate token selection:
    #   - 0.0 - 0.2: High determinism. Best for classification, extraction, SQL, and math.
    #   - 0.7 - 1.0: High creativity and diversity. Best for brainstorming and creative writing.
    temperature=0.1,

    # [Top-P / Nucleus Sampling] Cumulative probability cutoff threshold:
    #   - The model considers only the smallest set of tokens whose cumulative probability exceeds P.
    #   - 0.9 means top 90% of probability mass is evaluated, trimming low-probability long-tail tokens.
    top_p=0.9,

    # [Max Output Tokens] Hard ceiling on total generated tokens in the response:
    #   - Critical for latency management, cost containment, and preventing runaway generations.
    max_output_tokens=200,

    # -------------------------------------------------------------------------
    # 💡 Learning Note: Other Popular & High-Value Generation Parameters:
    # -------------------------------------------------------------------------
    # top_k=40,                     # Caps candidate selection to the top K most likely tokens
    # stop_sequences=["###", "END"],# Explicit delimiter tokens that immediately halt model generation
    # seed=42,                      # Integer seed to produce reproducible outputs for evals & tests
    # presence_penalty=0.0,         # Penalizes tokens based on presence in generated text (encourages new topics)
    # frequency_penalty=0.0,        # Penalizes tokens based on frequency of appearance (reduces repetitive words)
    # response_mime_type="application/json", # Forces raw JSON syntax emission without markdown backticks
)

root_agent = LlmAgent(
    name="generation_config_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent configured with strict generation parameters for deterministic, concise output.",
    instruction=(
        "You are a factual summarization agent. Answer user inquiries with extreme precision "
        "and factual accuracy in 2 sentences or less."
    ),
    generate_content_config=generation_config,
)
