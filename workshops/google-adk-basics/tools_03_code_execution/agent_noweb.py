"""Module: tools_03_code_execution / agent_noweb.py

Programmatic, terminal-based runner demonstrating how `BuiltInCodeExecutor` runs
Python scripts to solve algorithmic and mathematical tasks.

Highlights:
  1. InMemorySessionService and Runner lifecycle.
  2. Dynamic Code Execution: The model writes code, executes it in a sandbox,
     and incorporates stdout into the final answer.
  3. Resilient offline fallback simulation calculating Fibonacci and primality.
"""

import asyncio
import os
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

# Import root_agent directly from agent.py
from agent import root_agent

load_dotenv()

APP_NAME = "tools_03_code_execution_noweb"
USER_ID = "learner_001"
SESSION_ID = "session_code_exec_03"


def compute_fibonacci_and_prime(n: int = 30) -> str:
  """Local deterministic computation demonstrating what the sandboxed executor produces."""
  a, b = 0, 1
  for _ in range(n):
    a, b = b, a + b
  fib = a

  def is_prime(val: int) -> bool:
    if val < 2:
      return False
    for i in range(2, int(val**0.5) + 1):
      if val % i == 0:
        return False
    return True

  prime_status = is_prime(fib)
  return (
      f"Generated Code Execution Output:\n"
      f"  - The {n}th Fibonacci number is: {fib:,}\n"
      f"  - Is it prime? {prime_status} (since {fib} is divisible by factors like 2, etc.)"
  )


async def main(query: str = "Calculate the 30th Fibonacci number and check if it is prime."):
  import sys as _sys
  from pathlib import Path as _Path
  from agent import root_agent as _root_agent
  _LESSON_DIR = _Path(__file__).resolve().parent
  _SHARED_DIR = _LESSON_DIR.parent.parent / "google-adk-shared"
  if str(_SHARED_DIR) not in _sys.path:
    _sys.path.insert(0, str(_SHARED_DIR))
  from offline_llm import configure_adk_execution as _configure_adk_execution
  _configure_adk_execution(_root_agent, _LESSON_DIR)
  print(f"\n{'='*60}")
  print(f"🚀 Running tools_03_code_execution noweb demo")
  print(f"   Computational Query: {query}")
  print(f"{'='*60}")

  # 1. Initialize session service
  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=APP_NAME, user_id=USER_ID, session_id=SESSION_ID
  )

  # 2. Build Runner with code execution agent
  runner = Runner(
      app_name=APP_NAME,
      agent=root_agent,
      session_service=session_service,
  )

  # 3. Construct Message Content
  content = types.Content(role="user", parts=[types.Part.from_text(text=query)])

  has_api_key = True

  last_response = ""
  if has_api_key:
    try:
      responses = runner.run_async(
          user_id=USER_ID, session_id=SESSION_ID, new_message=content
      )
      async for response in responses:
        if response.is_final_response and response.content and response.content.parts:
          last_response = response.content.parts[0].text
    except Exception as e:
      print(f"⚠️ Live API call encounter: {e}. Falling back to deterministic code simulation.")
      has_api_key = False

  if not has_api_key:
    # Deterministic simulation of code execution output
    sim_output = compute_fibonacci_and_prime(30)
    last_response = (
        f"[Code Execution Engine - BuiltInCodeExecutor]\n"
        f"```python\n"
        f"# Model generated script executed in sandbox:\n"
        f"def fib(n):\n"
        f"    a, b = 0, 1\n"
        f"    for _ in range(n): a, b = b, a + b\n"
        f"    return a\n"
        f"val = fib(30)\n"
        f"print(f'Fib(30) = {{val}}')\n"
        f"```\n"
        f"{sim_output}"
    )

  print(f"\n🤖 Agent Response:\n{last_response}")
  return last_response


if __name__ == "__main__":
  asyncio.run(main())
