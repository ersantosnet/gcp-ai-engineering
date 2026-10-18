"""Module: tools_03_code_execution / agent.py

Demonstrates sandboxed code execution in ADK using `BuiltInCodeExecutor`.

Concepts Covered:
  - Sandboxed Python Execution: Gemini writes Python code, executes it inside Google's secure
    cloud-hosted runtime sandbox, and consumes the stdout/stderr to answer.
  - Deterministic Computation: Eliminates arithmetic and algorithmic hallucinations by computing
    results via Python execution rather than probability-based token prediction.
  - `BuiltInCodeExecutor`: Pre-packaged ADK executor requiring zero local environment or container setup.
  - Dual-entry execution: Run in ADK Web UI (`adk web`) or standalone terminal (`uv run python agent_noweb.py`).

💡 Real-World Use Case:
  Mathematical simulations, financial formulas, statistical analysis, string manipulation,
  Fibonacci/prime number computations, and JSON/CSV data transformations.
"""
import os

from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor


# =====================================================================
# 1. Code-Executing Agent Definition
# =====================================================================
# Providing `code_executor=BuiltInCodeExecutor()` activates Gemini's native
# code interpreter capability.
root_agent = LlmAgent(
    name="code_execution_agent",
    model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
    description="An agent that solves math, data analysis, and algorithmic problems using Python code execution.",
    instruction=(
        "You are an analytical assistant. When asked complex mathematical, data processing, "
        "or algorithmic questions, ALWAYS write and execute Python code to calculate the exact answer."
    ),
    code_executor=BuiltInCodeExecutor(),
    # 💡 Learning Note: Other Popular & Useful Parameters
    # - generate_content_config: Low temperature (e.g. 0.1) produces clean, syntactically sound code snippets.
    # - tools: You can combine code_executor with other tools (e.g., fetch data via API tool, then process with code_executor).
    # - output_key: Store final computational outputs into session state.
)
