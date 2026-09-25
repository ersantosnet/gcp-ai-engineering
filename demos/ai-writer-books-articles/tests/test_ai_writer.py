"""Automated Pytest Suite for AI Writer: Book & Technical Article Studio (`demos/ai-writer-books-articles`)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient
from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent
import pytest

from ai_writer_agent.agent import (
    blueprint_architect_agent,
    editorial_critic_agent,
    editorial_refinement_loop,
    initial_draft_writer_agent,
    manuscript_reviser_agent,
    publisher_exporter_agent,
    root_agent,
    run_authoring_pipeline,
)
from ai_writer_agent.presets import get_preset_by_id, list_presets
from ai_writer_agent.tools import (
    approve_manuscript_and_exit_loop,
    compute_draft_metrics,
    export_manuscript_markdown,
    record_editorial_critique,
)
from web_ui import STUDIO_HTML, app


def test_agent_topology_and_loop_config() -> None:
    """Verify the 4-Stage SequentialAgent + LoopAgent topology and sub-agent contracts."""
    assert isinstance(root_agent, SequentialAgent)
    assert root_agent.name == "ai_writer_studio_pipeline"
    assert [a.name for a in root_agent.sub_agents] == [
        "blueprint_architect_agent",
        "initial_draft_writer_agent",
        "editorial_refinement_loop",
        "publisher_exporter_agent",
    ]

    assert isinstance(blueprint_architect_agent, LlmAgent)
    assert blueprint_architect_agent.output_key == "manuscript_blueprint"
    assert isinstance(initial_draft_writer_agent, LlmAgent)
    assert initial_draft_writer_agent.output_key == "current_draft"

    assert isinstance(editorial_refinement_loop, LoopAgent)
    assert editorial_refinement_loop.max_iterations == 3
    assert [a.name for a in editorial_refinement_loop.sub_agents] == [
        "editorial_critic_agent",
        "manuscript_reviser_agent",
    ]
    assert manuscript_reviser_agent.output_key == "current_draft"
    assert publisher_exporter_agent.output_key == "published_manuscript"


def test_presets_catalog() -> None:
    """Verify all 4 curated book and technical article presets are valid."""
    presets = list_presets()
    assert len(presets) == 4
    modes = {p["authoring_mode"] for p in presets}
    assert modes == {"technical_article", "mini_book"}

    article_p = get_preset_by_id("adk-multi-agent-article")
    assert article_p is not None
    assert article_p.authoring_mode == "technical_article"

    book_p = get_preset_by_id("vertex-agentic-minibook")
    assert book_p is not None
    assert book_p.authoring_mode == "mini_book"


def test_editorial_rubric_and_exit_loop_escalation() -> None:
    """Verify 4-Dimension rubric math and exit_loop (tool_context.actions.escalate=True)."""
    ctx = SimpleNamespace(
        state={
            "quality_threshold": 8.8,
            "current_draft": "# Chapter 1\n\n```mermaid\nflowchart LR\nA-->B\n```\n\n```python\nx = 1\n```",
        },
        actions=SimpleNamespace(escalate=False, skip_summarization=False),
    )

    # Iteration 1: Below threshold (8.00 < 8.8)
    res1 = record_editorial_critique(
        technical_depth=8.0,
        structural_coherence=8.0,
        code_and_diagrams=8.0,
        prose_clarity=8.0,
        strengths="Good structure",
        actionable_fixes=["Add latency benchmark table"],
        tool_context=ctx,
    )
    assert res1["overall_score"] == 8.0
    assert res1["qualifies_for_approval"] is False
    assert ctx.actions.escalate is False

    # Iteration 2: Above threshold (9.35 >= 8.8)
    res2 = record_editorial_critique(
        technical_depth=9.5,
        structural_coherence=9.3,
        code_and_diagrams=9.2,
        prose_clarity=9.3,
        strengths="Publication grade",
        actionable_fixes=[],
        tool_context=ctx,
    )
    assert res2["overall_score"] >= 8.8
    assert res2["qualifies_for_approval"] is True

    # Trigger approve_manuscript_and_exit_loop
    exit_res = approve_manuscript_and_exit_loop(
        final_editorial_verdict="Approved for publication",
        overall_score=res2["overall_score"],
        tool_context=ctx,
    )
    assert exit_res["escalate"] is True
    assert ctx.actions.escalate is True
    assert ctx.actions.skip_summarization is True
    assert ctx.state["loop_exit_triggered"] is True


@pytest.mark.asyncio
async def test_end_to_end_article_and_minibook_pipelines() -> None:
    """Verify full 4-stage execution for both technical_article and mini_book modes."""
    art = await run_authoring_pipeline(
        topic="Designing Production Multi-Agent Systems with Google ADK",
        authoring_mode="technical_article",
        preset_id="adk-multi-agent-article",
    )
    assert art["loop_exit_triggered"] is True
    assert art["escalate_flag"] is True
    assert art["final_approved_score"] >= 8.8
    assert len(art["critique_history"]) == 2
    assert Path(art["exported_files"]["markdown_file"]).exists()
    assert Path(art["exported_files"]["audit_file"]).exists()

    book = await run_authoring_pipeline(
        topic="Enterprise Agentic AI Architecture on Vertex AI",
        authoring_mode="mini_book",
        preset_id="vertex-agentic-minibook",
    )
    assert book["authoring_mode"] == "mini_book"
    assert book["loop_exit_triggered"] is True
    assert Path(book["exported_files"]["markdown_file"]).exists()
    metrics = compute_draft_metrics(book["published_manuscript"])
    assert metrics["chapter_count"] >= 3
    assert metrics["mermaid_diagram_count"] >= 3


def test_web_ui_endpoints_and_zero_native_alerts() -> None:
    """Verify FastAPI Studio endpoints and strict compliance with zero browser native alerts."""
    for forbidden in ("window.alert(", "alert(", "window.confirm(", "confirm(", "window.prompt(", "prompt("):
        assert forbidden not in STUDIO_HTML, f"Forbidden native dialog {forbidden} found in STUDIO_HTML"

    client = TestClient(app)
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "Google ADK — AI Writer" in r_index.text

    r_presets = client.get("/api/presets")
    assert r_presets.status_code == 200
    assert len(r_presets.json()["presets"]) == 4

    r_gen = client.post(
        "/api/generate",
        json={
            "topic": "Building Self-Correcting Code & Writing Pipelines with LoopAgent",
            "authoring_mode": "mini_book",
            "preset_id": "self-correcting-loop-minibook",
            "quality_threshold": 8.8,
            "max_iterations": 3,
        },
    )
    assert r_gen.status_code == 200
    payload = r_gen.json()
    assert payload["loop_exit_triggered"] is True
    slug = payload["exported_files"]["slug"]

    r_dl = client.get(f"/api/outputs/{slug}.md")
    assert r_dl.status_code == 200
    assert "# Building Self-Correcting Code" in r_dl.text
