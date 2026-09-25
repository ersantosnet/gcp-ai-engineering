"""ADK Tool Functions for the AI Writer Book & Technical Article Studio.

Implements:
  1. `record_editorial_critique`: Evaluates a manuscript draft across a 4-Dimension
     Editorial Rubric (Technical Depth, Structural Coherence, Code & Diagrams, Prose Clarity),
     logs telemetry to `session.state["critique_history"]`, and checks against `quality_threshold`.
  2. `approve_manuscript_and_exit_loop`: Calls `google.adk.tools.exit_loop(tool_context)`
     (`tool_context.actions.escalate = True`) to terminate `LoopAgent` early once the quality
     gate (`>= 8.8 / 10.0`) is met.
  3. `export_manuscript_markdown`: Sanitizes paths and exports the final polished `.md`
     manuscript and `_audit.json` telemetry report into `demos/ai-writer-books-articles/output/`.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any

from google.adk.tools import ToolContext, exit_loop

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "output"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def sanitize_slug(title: str) -> str:
    """Convert an arbitrary manuscript title into a safe kebab-case filename slug."""
    slug = re.sub(r"[^a-z0-9]+", "-", (title or "manuscript").lower()).strip("-")
    return slug[:80] or "manuscript"


def compute_draft_metrics(markdown_text: str) -> dict[str, int]:
    """Compute structural metrics (word count, headings, Mermaid blocks, code blocks)."""
    text = markdown_text or ""
    words = re.findall(r"\b\w+\b", text)
    headings = re.findall(r"(?m)^#{1,4}\s+.+$", text)
    mermaid_blocks = re.findall(r"```mermaid", text, flags=re.IGNORECASE)
    code_blocks = re.findall(r"```(?:python|bash|sql|json|yaml)", text, flags=re.IGNORECASE)
    chapters = re.findall(r"(?mi)^#{1,2}\s+chapter\s+\d+", text)
    return {
        "word_count": len(words),
        "char_count": len(text),
        "heading_count": len(headings),
        "chapter_count": len(chapters),
        "mermaid_diagram_count": len(mermaid_blocks),
        "code_block_count": len(code_blocks),
    }


def snapshot_draft_in_state(
    state: dict[str, Any],
    draft_text: str,
    stage_label: str,
) -> dict[str, Any]:
    """Append a versioned draft snapshot into `state['draft_versions']` if non-empty."""
    if not draft_text or not draft_text.strip():
        return {}
    versions: list[dict[str, Any]] = list(state.get("draft_versions", []))
    # Avoid duplicating identical consecutive snapshots
    if versions and versions[-1].get("content") == draft_text:
        return versions[-1]

    version_num = len(versions) + 1
    metrics = compute_draft_metrics(draft_text)
    snapshot = {
        "version": version_num,
        "label": f"v{version_num} ({stage_label})",
        "stage_label": stage_label,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "metrics": metrics,
        "content": draft_text,
    }
    versions.append(snapshot)
    state["draft_versions"] = versions
    return snapshot


def record_editorial_critique(
    technical_depth: float,
    structural_coherence: float,
    code_and_diagrams: float,
    prose_clarity: float,
    strengths: str,
    actionable_fixes: list[str],
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Record a 4-Dimension Editorial Rubric scorecard for the current manuscript draft.

    Args:
        technical_depth: Score (1.0 to 10.0) for architectural rigor and accuracy.
        structural_coherence: Score (1.0 to 10.0) for chapter/section pacing and transitions.
        code_and_diagrams: Score (1.0 to 10.0) for runnable code blocks and Mermaid diagrams.
        prose_clarity: Score (1.0 to 10.0) for executive readability and style consistency.
        strengths: Summary of what the current draft does well.
        actionable_fixes: Specific, concrete revisions required if score is below threshold.
        tool_context: ADK ToolContext providing access to session.state.

    Returns:
        Dictionary containing the weighted `overall_score`, `qualifies_for_approval` boolean,
        iteration number, and next action instructions for the critic agent.
    """
    t_depth = round(max(1.0, min(10.0, float(technical_depth))), 2)
    s_coherence = round(max(1.0, min(10.0, float(structural_coherence))), 2)
    c_diagrams = round(max(1.0, min(10.0, float(code_and_diagrams))), 2)
    p_clarity = round(max(1.0, min(10.0, float(prose_clarity))), 2)

    overall_score = round(
        0.35 * t_depth + 0.25 * s_coherence + 0.20 * c_diagrams + 0.20 * p_clarity,
        2,
    )

    quality_threshold = float(
        tool_context.state.get(
            "quality_threshold",
            os.getenv("QUALITY_THRESHOLD", "8.8"),
        )
    )

    # Ensure current draft is snapshotted before recording critique
    current_draft = str(tool_context.state.get("current_draft", ""))
    history: list[dict[str, Any]] = list(tool_context.state.get("critique_history", []))
    iteration_num = len(history) + 1
    snapshot_draft_in_state(
        tool_context.state,
        current_draft,
        stage_label="Initial Draft" if iteration_num == 1 else f"Revision Cycle {iteration_num - 1}",
    )

    qualifies = overall_score >= quality_threshold
    scorecard = {
        "iteration": iteration_num,
        "technical_depth": t_depth,
        "structural_coherence": s_coherence,
        "code_and_diagrams": c_diagrams,
        "prose_clarity": p_clarity,
        "overall_score": overall_score,
        "quality_threshold": quality_threshold,
        "qualifies_for_approval": qualifies,
        "strengths": strengths,
        "actionable_fixes": list(actionable_fixes or []),
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    history.append(scorecard)
    tool_context.state["critique_history"] = history
    tool_context.state["latest_critique_scorecard"] = scorecard

    if qualifies:
        next_step = (
            f"QUALITY GATE MET (overall_score={overall_score} >= {quality_threshold}). "
            "Immediately call `approve_manuscript_and_exit_loop` to exit the LoopAgent."
        )
    else:
        next_step = (
            f"BELOW QUALITY GATE (overall_score={overall_score} < {quality_threshold}). "
            "Do NOT call `approve_manuscript_and_exit_loop`. Output your detailed critique "
            "so `manuscript_reviser_agent` can upgrade the draft in this iteration."
        )

    return {
        "status": "recorded",
        "iteration": iteration_num,
        "overall_score": overall_score,
        "quality_threshold": quality_threshold,
        "qualifies_for_approval": qualifies,
        "next_step_instruction": next_step,
    }


def approve_manuscript_and_exit_loop(
    final_editorial_verdict: str,
    overall_score: float,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Approve the manuscript draft and trigger early termination of the enclosing `LoopAgent`.

    Calls ADK's built-in `exit_loop(tool_context)` which sets
    `tool_context.actions.escalate = True` and `tool_context.actions.skip_summarization = True`.
    """
    exit_loop(tool_context)
    tool_context.state["loop_exit_triggered"] = True
    tool_context.state["loop_exit_reason"] = "quality_threshold_met"
    tool_context.state["final_editorial_verdict"] = final_editorial_verdict
    tool_context.state["final_approved_score"] = round(float(overall_score), 2)

    return {
        "status": "APPROVED_AND_ESCALATED",
        "escalate": bool(tool_context.actions.escalate),
        "overall_score": round(float(overall_score), 2),
        "final_editorial_verdict": final_editorial_verdict,
        "message": "LoopAgent escalation flag set (tool_context.actions.escalate=True). Proceeding to PublisherExporterAgent.",
    }


def export_manuscript_markdown(
    title: str,
    authoring_mode: str,
    final_markdown: str,
    tool_context: ToolContext,
) -> dict[str, Any]:
    """Export the final approved manuscript (.md) and editorial audit log (_audit.json) to output/."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = sanitize_slug(title)
    mode_prefix = "book" if authoring_mode == "mini_book" else "article"
    base_name = f"{mode_prefix}-{slug}"

    md_path = (OUTPUT_DIR / f"{base_name}.md").resolve()
    audit_path = (OUTPUT_DIR / f"{base_name}_audit.json").resolve()

    # Path traversal containment check
    md_path.relative_to(OUTPUT_DIR.resolve())
    audit_path.relative_to(OUTPUT_DIR.resolve())

    # Ensure final draft is snapshotted
    snapshot_draft_in_state(
        tool_context.state,
        final_markdown,
        stage_label="Final Published Manuscript",
    )

    md_path.write_text(final_markdown, encoding="utf-8")

    metrics = compute_draft_metrics(final_markdown)
    critique_history = list(tool_context.state.get("critique_history", []))
    draft_versions = [
        {
            "version": v.get("version"),
            "label": v.get("label"),
            "stage_label": v.get("stage_label"),
            "timestamp_utc": v.get("timestamp_utc"),
            "metrics": v.get("metrics"),
        }
        for v in tool_context.state.get("draft_versions", [])
    ]

    audit_payload = {
        "title": title,
        "slug": base_name,
        "authoring_mode": authoring_mode,
        "exported_at_utc": datetime.now(timezone.utc).isoformat(),
        "loop_exit_triggered": bool(tool_context.state.get("loop_exit_triggered", False)),
        "loop_exit_reason": tool_context.state.get("loop_exit_reason", "max_iterations_reached"),
        "final_approved_score": tool_context.state.get(
            "final_approved_score",
            critique_history[-1]["overall_score"] if critique_history else None,
        ),
        "final_editorial_verdict": tool_context.state.get("final_editorial_verdict", ""),
        "final_metrics": metrics,
        "total_critique_iterations": len(critique_history),
        "critique_history": critique_history,
        "draft_versions_summary": draft_versions,
        "markdown_file": str(md_path),
        "audit_file": str(audit_path),
    }
    audit_path.write_text(json.dumps(audit_payload, indent=2), encoding="utf-8")

    export_info = {
        "title": title,
        "slug": base_name,
        "authoring_mode": authoring_mode,
        "markdown_file": str(md_path),
        "audit_file": str(audit_path),
        "metrics": metrics,
    }
    tool_context.state["exported_files"] = export_info
    tool_context.state["published_manuscript"] = final_markdown
    return export_info
