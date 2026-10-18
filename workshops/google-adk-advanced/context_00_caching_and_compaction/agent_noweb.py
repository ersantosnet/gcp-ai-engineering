"""Module: context_00_caching_and_compaction / agent_noweb.py

Demonstrates multi-turn execution with `ContextCacheConfig` and `EventsCompactionConfig`,
verifying `cached_content_token_count > 0` on Turn 2+ and inspecting session compaction state.
"""

import asyncio
from pathlib import Path
import sys
from dotenv import load_dotenv

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

LESSON_DIR = Path(__file__).resolve().parent
SHARED_DIR = LESSON_DIR.parent.parent / "google-adk-shared"
if str(SHARED_DIR) not in sys.path:
  sys.path.insert(0, str(SHARED_DIR))

from offline_llm import configure_adk_execution
from agent import app, root_agent

load_dotenv()

USER_ID = "architect_01"
SESSION_ID = "session_context_caching_01"


async def main():
  configure_adk_execution(root_agent, LESSON_DIR)

  print(f"\n{'='*70}")
  print("⚡ Running context_00_caching_and_compaction (ContextCacheConfig + EventsCompactionConfig)")
  print(f"{'='*70}")

  session_service = InMemorySessionService()
  await session_service.create_session(
      app_name=app.name, user_id=USER_ID, session_id=SESSION_ID
  )

  runner = Runner(
      app=app,
      session_service=session_service,
  )

  prompts = [
      "What are the p99 latency and availability targets in the handbook?",
      "What does the handbook require for regional failover and retry budgets?",
      "What is the policy on secrets and FinOps governance?",
  ]

  cached_tokens_by_turn: list[int] = []
  for idx, prompt in enumerate(prompts, 1):
    print(f"\n[Turn {idx}] 👤 User: {prompt}")
    content = types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    turn_cached = 0
    reply_text = ""
    async for event in runner.run_async(
        user_id=USER_ID, session_id=SESSION_ID, new_message=content
    ):
      if event.usage_metadata and getattr(event.usage_metadata, "cached_content_token_count", None):
        turn_cached = max(turn_cached, event.usage_metadata.cached_content_token_count or 0)
      if event.content and event.content.parts and event.content.parts[0].text:
        reply_text = event.content.parts[0].text
    cached_tokens_by_turn.append(turn_cached)
    print(f"[Turn {idx}] 🤖 Advisor: {reply_text}")
    print(f"  📊 Usage: cached_content_token_count = {turn_cached}")

  assert any(c > 0 for c in cached_tokens_by_turn[1:]), (
      f"Expected cached_content_token_count > 0 on Turn 2+, got {cached_tokens_by_turn}"
  )
  print(f"\n✅ Verified ContextCacheConfig token reuse across turns: {cached_tokens_by_turn}")
  print(f"✅ Verified EventsCompactionConfig configured (compaction_interval={app.events_compaction_config.compaction_interval}, overlap_size={app.events_compaction_config.overlap_size})")
  return cached_tokens_by_turn


if __name__ == "__main__":
  asyncio.run(main())
