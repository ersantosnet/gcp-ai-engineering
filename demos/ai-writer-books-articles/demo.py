"""One-Command CLI Demo for AI Writer: Multi-Agent Book & Technical Article Studio.

Executes two complete 4-Stage Google ADK (`SequentialAgent` + `LoopAgent` + `exit_loop`)
authoring runs:
  1. Technical Article (`authoring_mode="technical_article"`):
     "Designing Production Multi-Agent Systems with Google ADK"
  2. Multi-Chapter Mini-Book (`authoring_mode="mini_book"`):
     "Enterprise Agentic AI Architecture on Vertex AI"

Prints stage-by-stage telemetry, the 4-Dimension Editorial Rubric scorecard across
loop iterations, `tool_context.actions.escalate = True` early loop exit status,
and the exported `.md` and `_audit.json` artifact paths in `output/`.
"""

from __future__ import annotations

import asyncio
from typing import Any

from ai_writer_agent.agent import root_agent, run_authoring_pipeline


def _print_banner() -> None:
    print("=" * 96)
    print(" 📚 GOOGLE ADK — AI WRITER: MULTI-AGENT BOOK & TECHNICAL ARTICLE STUDIO (SequentialAgent + LoopAgent)")
    print("=" * 96)
    sub_names = " -> ".join(a.name for a in root_agent.sub_agents)
    print(f"  • Root Orchestrator : {root_agent.name} (SequentialAgent)")
    print(f"  • 4-Stage Pipeline  : {sub_names}")
    print("  • Early Loop Exit   : approve_manuscript_and_exit_loop (tool_context.actions.escalate = True)")
    print("=" * 96)


def _print_run_report(run_idx: int, result: dict[str, Any]) -> None:
    mode_tag = "MULTI-CHAPTER MINI-BOOK" if result["authoring_mode"] == "mini_book" else "TECHNICAL ARTICLE"
    print(f"\n[{run_idx}] {mode_tag}: \"{result['title']}\"")
    print("-" * 96)

    print("  📋 Stage Execution Trace:")
    for step in result.get("stage_trace", []):
        print(f"     • [Stage {step['stage']:<4}] {step['agent_name']:<28} | {step['summary']}")

    print("\n  📊 4-Dimension Editorial Critique Rubric Progression (LoopAgent):")
    header = (
        f"     {'Iter':<6} | {'Tech Depth':<10} | {'Structure':<10} | "
        f"{'Code/Diag':<10} | {'Clarity':<9} | {'Overall':<10} | {'Gate Decision'}"
    )
    print(header)
    print("     " + "-" * (len(header) - 5))
    for c in result.get("critique_history", []):
        decision = (
            "✅ APPROVED & EXIT_LOOP (escalate=True)"
            if c["qualifies_for_approval"]
            else f"🔄 REVISE ({len(c['actionable_fixes'])} fixes issued)"
        )
        print(
            f"     #{c['iteration']:<5} | "
            f"{c['technical_depth']:>8.2f}/10 | "
            f"{c['structural_coherence']:>8.2f}/10 | "
            f"{c['code_and_diagrams']:>8.2f}/10 | "
            f"{c['prose_clarity']:>7.2f}/10 | "
            f"{c['overall_score']:>8.2f}/10 | "
            f"{decision}"
        )

    versions = result.get("draft_versions", [])
    if len(versions) >= 2:
        v1_m = versions[0]["metrics"]
        vf_m = versions[-1]["metrics"]
        print(
            f"\n  📈 Manuscript Evolution (v1 -> Final): "
            f"Words: {v1_m['word_count']} -> {vf_m['word_count']} | "
            f"Mermaid Diagrams: {v1_m['mermaid_diagram_count']} -> {vf_m['mermaid_diagram_count']} | "
            f"Code Blocks: {v1_m['code_block_count']} -> {vf_m['code_block_count']}"
        )

    exp = result.get("exported_files", {})
    print(f"  💾 Exported Markdown : {exp.get('markdown_file')}")
    print(f"  🧾 Exported Audit Log: {exp.get('audit_file')}")


async def main() -> None:
    _print_banner()

    # Scenario 1: Technical Deep-Dive Article
    article_res = await run_authoring_pipeline(
        topic="Designing Production Multi-Agent Systems with Google ADK",
        authoring_mode="technical_article",
        preset_id="adk-multi-agent-article",
    )
    _print_run_report(1, article_res)

    # Scenario 2: 3-Chapter O'Reilly-Style Mini-Book
    book_res = await run_authoring_pipeline(
        topic="Enterprise Agentic AI Architecture on Vertex AI",
        authoring_mode="mini_book",
        preset_id="vertex-agentic-minibook",
    )
    _print_run_report(2, book_res)

    print("\n" + "=" * 96)
    print(" ✅ Both Authoring Runs Completed! Launch Interactive Studio UI on http://127.0.0.1:8082:")
    print("    uv run python web_ui.py")
    print("=" * 96)


if __name__ == "__main__":
    asyncio.run(main())
