from google.adk.agents import LlmAgent
from google.adk.code_executors import BuiltInCodeExecutor

# BuiltInCodeExecutor enables Gemini's secure server-side sandbox.
# The model writes Python scripts to solve math, data manipulation,
# and algorithmic problems, and uses standard output to formulate its answer.
root_agent = LlmAgent(
    name="code_execution_agent",
    model="gemini-2.5-flash",
    description="An agent that solves math, data analysis, and algorithmic problems using Python code execution.",
    instruction=(
        "You are an analytical assistant. When asked complex mathematical, data processing, "
        "or algorithmic questions, ALWAYS use Python code execution to calculate the exact answer."
    ),
    code_executor=BuiltInCodeExecutor(),
)
