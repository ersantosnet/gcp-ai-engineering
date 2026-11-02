"""Core engineering models and verifiers for `workshops/ai-native-harness-engineering/`.

All models use current GA Gemini 3 / 4 Series identifiers (`gemini-3.5-flash-lite`,
`gemini-3.8-flash`, `gemini-4-argon`, `gemini-embedding-2`) and deterministic math so
every lesson runs in `<2 seconds` in `--dry-run` mode at $0 cost.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass, field
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
from typing import Any
import zipfile

import yaml

WORKSHOP_ROOT = Path(__file__).resolve().parent.parent
HARNESS_PACK_DIR = WORKSHOP_ROOT / "harness_pack"

# Antigravity customization limits grounded in official documentation
MAX_RULE_FILE_BYTES = 24_000
DEFAULT_RULES_TOKEN_BUDGET = 20_000
KV_BLOCK_TOKENS = 64
CUSTOMIZATION_DOT_DIRS: tuple[str, str] = (".agents", ".agent")
SUBAGENT_MODEL_TIERS: tuple[str, ...] = ("flash_lite", "flash", "pro", "inherit")

# Skill Registry specification limits grounded in Agent Platform P1
MAX_SKILL_NAME_LEN = 64
MAX_SKILL_DESC_LEN = 1024
MAX_SKILL_BODY_CHARS = 500_000
MAX_SKILL_ZIP_BYTES = 10 * 1024 * 1024
MAX_SKILL_UNZIPPED_BYTES = 500 * 1024 * 1024
MAX_SKILL_COMPRESSION_RATIO = 100.0
MAX_SKILL_ZIP_ENTRIES = 10_000
MAX_SKILL_DIR_DEPTH = 8
SKILL_NAME_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def parse_cli_flags(description: str = "AI-Native Harness Engineering Lesson") -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        default=True,
        help="Run deterministic local simulation (default: True)",
    )
    parser.add_argument(
        "--live",
        action="store_true",
        default=False,
        help="Run against live Gemini on Vertex AI when credentials are configured",
    )
    args, _ = parser.parse_known_args()
    if args.live:
        args.dry_run = False
    return args


def estimate_tokens(text: str) -> int:
    """Deterministic subword token estimator (~4 chars/token with whitespace floor)."""
    if not text:
        return 0
    words = len(text.split())
    chars = len(text)
    return max(words, (chars + 3) // 4)


@dataclass(frozen=True)
class KVBlockSimulationResult:
    layout_name: str
    turns: int
    total_Blocks: int
    cached_blocks: int
    cache_hit_rate: float
    uncached_prefill_ms: float
    cached_prefill_ms: float
    cost_usd_per_1k_sessions: float


def compute_kv_block_hashes(prompt_text: str, block_size_tokens: int = KV_BLOCK_TOKENS) -> list[str]:
    """Compute chained SHA-256 block hashes over 64-token prefix chunks.

    Each KV-cache block hash depends on `(prev_block_hash, current_block_tokens)`.
    Any mutation in block `0` cascades and invalidates every subsequent block hash.
    """
    words = prompt_text.split()
    if not words:
        return []
    blocks: list[str] = []
    prev_hash = "0" * 64
    for idx in range(0, len(words), block_size_tokens):
        chunk = " ".join(words[idx : idx + block_size_tokens])
        prev_hash = hashlib.sha256(f"{prev_hash}|{chunk}".encode("utf-8")).hexdigest()
        blocks.append(prev_hash)
    return blocks


def simulate_prefix_cache_turns(
    static_prefix: str,
    dynamic_turn_messages: list[str],
    inject_timestamp_at_top: bool = False,
) -> KVBlockSimulationResult:
    """Compare KV prefix cache hit rates between Anti-Pattern (top timestamp) vs Static-Prefix-First."""
    prev_blocks: list[str] = []
    total_blocks = 0
    cached_blocks = 0
    history = ""
    for turn_idx, user_msg in enumerate(dynamic_turn_messages, 1):
        history = f"{history}\n[Turn {turn_idx}] {user_msg}"
        if inject_timestamp_at_top:
            full_prompt = f"current_timestamp: 2026-10-21T02:00:0{turn_idx}Z\n{static_prefix}\n{history}"
        else:
            full_prompt = f"{static_prefix}\n{history}\ncurrent_timestamp: 2026-10-21T02:00:0{turn_idx}Z"

        cur_blocks = compute_kv_block_hashes(full_prompt)
        total_blocks += len(cur_blocks)
        # Count contiguous prefix block matches from block 0
        matched = 0
        for b_prev, b_cur in zip(prev_blocks, cur_blocks):
            if b_prev == b_cur:
                matched += 1
            else:
                break
        cached_blocks += matched
        prev_blocks = cur_blocks

    hit_rate = cached_blocks / max(total_blocks, 1)
    uncached_ms = round(total_blocks * 14.5, 1)
    cached_ms = round((total_blocks - cached_blocks) * 14.5 + cached_blocks * 1.4, 1)
    # Cached input tokens receive 90% discount on Gemini 3.8 Flash ($0.15/1M uncached vs $0.015/1M cached)
    total_toks = total_blocks * KV_BLOCK_TOKENS
    cached_toks = cached_blocks * KV_BLOCK_TOKENS
    uncached_toks = total_toks - cached_toks
    cost_per_session = (uncached_toks * 0.15 + cached_toks * 0.015) / 1_000_000
    return KVBlockSimulationResult(
        layout_name="Dynamic-First (Broken Prefix)" if inject_timestamp_at_top else "Static-Prefix-First (KV Aligned)",
        turns=len(dynamic_turn_messages),
        total_Blocks=total_blocks,
        cached_blocks=cached_blocks,
        cache_hit_rate=round(hit_rate, 4),
        uncached_prefill_ms=uncached_ms,
        cached_prefill_ms=cached_ms,
        cost_usd_per_1k_sessions=round(cost_per_session * 1000, 4),
    )


def compound_reliability(step_prob: float, steps: int, max_sensor_retries: int = 0) -> float:
    """Compute end-to-end multi-step reliability with optional deterministic sensor-guided retries.

    Without sensor feedback: P_success = p^k.
    With deterministic sensor catching failures and allowing up to `r` bounded self-correction retries:
    P_step_effective = 1 - (1 - p)^(r + 1), and P_total = (P_step_effective)^k.
    """
    p_clamped = min(max(step_prob, 0.0), 1.0)
    effective_step = 1.0 - ((1.0 - p_clamped) ** (max_sensor_retries + 1))
    return round(effective_step**steps, 6)


def simulate_workflow_vs_agent(steps: int = 8) -> dict[str, dict[str, float]]:
    """Compare Pure Code, DAG Workflow (`Workflow`), Unverified ReAct Agent, and Harnessed Agent."""
    return {
        "pure_python_pipeline": {
            "pass_rate": 0.999,
            "p99_latency_ms": 45.0,
            "cost_usd_per_1k": 0.00,
            "novel_input_adaptability": 0.15,
        },
        "adk_dag_workflow": {
            "pass_rate": compound_reliability(0.985, steps, max_sensor_retries=1),
            "p99_latency_ms": 1850.0,
            "cost_usd_per_1k": 1.45,
            "novel_input_adaptability": 0.65,
        },
        "unverified_react_agent": {
            "pass_rate": compound_reliability(0.91, steps, max_sensor_retries=0),
            "p99_latency_ms": 6400.0,
            "cost_usd_per_1k": 5.80,
            "novel_input_adaptability": 0.92,
        },
        "harnessed_agent_with_sensors": {
            "pass_rate": compound_reliability(0.93, steps, max_sensor_retries=2),
            "p99_latency_ms": 3900.0,
            "cost_usd_per_1k": 3.10,
            "novel_input_adaptability": 0.92,
        },
    }


@dataclass(frozen=True)
class ModelCandidateRun:
    """Single candidate model run in a Google Antigravity Best-of-N comparison."""

    candidate_id: str
    model_label: str
    pattern: str  # "subagent_branch_race" or "agent_manager_worktree_fork"
    workspace_mode: str  # "branch", "share", "inherit", "git_worktree"
    tests_passed: bool
    linter_clean: bool
    latency_ms: float
    cost_usd: float
    forward_rubric_score: float
    flipped_rubric_score: float


def recommend_antigravity_best_of_n_pattern(
    models_to_compare: list[str],
    mutates_files: bool = True,
) -> dict[str, Any]:
    """Recommend the Google Antigravity Multi-Model Best-of-N pattern for a target model set.

    - Tier aliases (`flash_lite`, `flash`, `pro`, `inherit`): use parallel `invoke_subagent` calls
      with `Workspace='branch'` (if `mutates_files=True`) or `Workspace='inherit'` (if read-only).
    - Specific named or cross-provider frontier models (e.g., `gemini-3.1-pro` vs. `claude-sonnet-4.6`):
      use Agent Manager `/fork` (`/branch`) + `New Worktree Mode` + Split View independent Model Selector.
    """
    normalized = [m.strip().lower() for m in models_to_compare if m.strip()]
    uses_only_subagent_tiers = bool(normalized) and all(m in SUBAGENT_MODEL_TIERS for m in normalized)

    if uses_only_subagent_tiers:
        return {
            "models_to_compare": models_to_compare,
            "mutates_files": mutates_files,
            "pattern": "subagent_branch_race",
            "workspace_mode": "branch" if mutates_files else "inherit",
            "mechanism": (
                "Parallel invoke_subagent calls with Model tier overrides ('flash_lite' | 'flash' | 'pro') "
                "and isolated Workspace='branch' clones"
                if mutates_files
                else "Parallel read-only invoke_subagent calls with Model tier overrides and Workspace='inherit'"
            ),
            "reusable_customization": ".agents/skills/best-of-models/SKILL.md + .agents/agents/*.md (model frontmatter)",
        }

    return {
        "models_to_compare": models_to_compare,
        "mutates_files": mutates_files,
        "pattern": "agent_manager_worktree_fork",
        "workspace_mode": "git_worktree" if mutates_files else "conversation_fork",
        "mechanism": (
            "Agent Manager /fork (/branch) + New Worktree Mode + Split View independent Model Selector"
        ),
        "reusable_customization": ".agents/skills/best-of-models/SKILL.md rubric + Split View side-by-side comparison",
    }


def evaluate_best_of_n_candidates(
    candidates: list[ModelCandidateRun],
    tie_margin: float = 0.015,
    baseline_id: str | None = None,
) -> dict[str, Any]:
    """Evaluate Multi-Model Best-of-N candidates with deterministic sensor gating and flipEnabled debiasing.

    1. Hard Sensor Gate: Candidates that fail unit tests (`tests_passed=False`) or AST/linter checks
       (`linter_clean=False`) are disqualified before LLM-as-a-Judge scoring.
    2. Position-Flipped Consensus (`flipEnabled` / `flip_enabled=True`): Averages forward `(A, B)` and
       flipped `(B, A)` rubric scores (`0.5 * (forward + flipped)`) and flags positional bias (`> 0.15`).
    3. Baseline-Anchored `PairwiseChoice`: Emits `'BASELINE'`, `'CANDIDATE'`, or `'TIE'` comparing
       `baseline_id` (defaulting to `candidates[0].candidate_id`) against the top challenger.
    4. FinOps Tie-Breaker: When top passing candidates finish within `tie_margin`, selects the lower-cost,
       lower-latency candidate.
    """
    if not candidates:
        raise ValueError("candidates must be non-empty")

    scored_rows: list[dict[str, Any]] = []
    for c in candidates:
        sensor_ok = bool(c.tests_passed and c.linter_clean)
        debiased = round((c.forward_rubric_score + c.flipped_rubric_score) / 2.0, 4)
        bias_delta = round(abs(c.forward_rubric_score - c.flipped_rubric_score), 4)
        scored_rows.append(
            {
                "candidate_id": c.candidate_id,
                "model_label": c.model_label,
                "pattern": c.pattern,
                "workspace_mode": c.workspace_mode,
                "tests_passed": c.tests_passed,
                "linter_clean": c.linter_clean,
                "sensor_gate_passed": sensor_ok,
                "latency_ms": c.latency_ms,
                "cost_usd": c.cost_usd,
                "forward_rubric_score": c.forward_rubric_score,
                "flipped_rubric_score": c.flipped_rubric_score,
                "debiased_score": debiased,
                "position_bias_delta": bias_delta,
                "position_bias_alert": bias_delta > 0.15,
                "confidence": round(max(0.0, 1.0 - bias_delta), 4),
            }
        )

    eligible = [r for r in scored_rows if r["sensor_gate_passed"]]
    disqualified = [r for r in scored_rows if not r["sensor_gate_passed"]]

    winner: dict[str, Any] | None = None
    tie_broken_by_finops = False
    if eligible:
        max_score = max(r["debiased_score"] for r in eligible)
        top_tier = [r for r in eligible if (max_score - r["debiased_score"]) <= tie_margin]
        if len(top_tier) > 1:
            tie_broken_by_finops = True
            top_tier.sort(key=lambda r: (r["cost_usd"], r["latency_ms"], -r["debiased_score"]))
            winner = top_tier[0]
        else:
            winner = max(eligible, key=lambda r: (r["debiased_score"], -r["cost_usd"], -r["latency_ms"]))

    effective_baseline_id = baseline_id or scored_rows[0]["candidate_id"]
    baseline_row = next(
        (r for r in scored_rows if r["candidate_id"] == effective_baseline_id),
        scored_rows[0],
    )
    non_baseline_eligible = [r for r in eligible if r["candidate_id"] != baseline_row["candidate_id"]]
    non_baseline_all = [r for r in scored_rows if r["candidate_id"] != baseline_row["candidate_id"]]
    challenger_Pool = non_baseline_eligible if non_baseline_eligible else non_baseline_all
    challenger_row = (
        max(challenger_Pool, key=lambda r: (r["sensor_gate_passed"], r["debiased_score"], -r["cost_usd"]))
        if challenger_Pool
        else None
    )

    if challenger_row is None:
        pairwise_choice = "BASELINE"
    elif not baseline_row["sensor_gate_passed"] and challenger_row["sensor_gate_passed"]:
        pairwise_choice = "CANDIDATE"
    elif baseline_row["sensor_gate_passed"] and not challenger_row["sensor_gate_passed"]:
        pairwise_choice = "BASELINE"
    elif abs(challenger_row["debiased_score"] - baseline_row["debiased_score"]) <= tie_margin:
        pairwise_choice = "TIE"
    elif challenger_row["debiased_score"] > baseline_row["debiased_score"]:
        pairwise_choice = "CANDIDATE"
    else:
        pairwise_choice = "BASELINE"

    return {
        "winner": winner,
        "eligible_count": len(eligible),
        "disqualified_count": len(disqualified),
        "tie_broken_by_finops": tie_broken_by_finops,
        "pairwise_summary": {
            "baseline_id": baseline_row["candidate_id"],
            "challenger_id": challenger_row["candidate_id"] if challenger_row else None,
            "pairwise_choice": pairwise_choice,
            "flip_enabled": True,
            "tie_margin": tie_margin,
        },
        "candidates": scored_rows,
    }


@dataclass
class RuleEntry:
    name: str
    path: str
    level: int
    level_label: str
    trigger: str  # "always_on" or "model_decision"
    content: str
    byte_length: int = 0
    tokens: int = 0
    status: str = "active_inline"  # "active_inline", "demoted_to_pointer", "truncated_24kb", "model_decision_index"


def discover_and_budget_rules(
    rules: list[RuleEntry],
    token_budget: int = DEFAULT_RULES_TOKEN_BUDGET,
    max_file_bytes: int = MAX_RULE_FILE_BYTES,
) -> dict[str, Any]:
    """Simulate Antigravity's 7-level discovery order, 24KB file cap, and 20k-token pointer demotion."""
    ordered = sorted(rules, key=lambda r: (r.level, r.path))
    used_tokens = 0
    processed: list[dict[str, Any]] = []
    demoted_count = 0

    for entry in ordered:
        raw_bytes = entry.content.encode("utf-8")
        was_truncated = len(raw_bytes) > max_file_bytes
        effective_text = raw_bytes[:max_file_bytes].decode("utf-8", errors="ignore") if was_truncated else entry.content
        toks = estimate_tokens(effective_text)

        if entry.trigger == "model_decision":
            # Only compact description + path index (~35 tokens) is loaded at startup
            index_toks = 35
            used_tokens += index_toks
            status = "model_decision_index"
        else:
            if used_tokens + toks <= token_budget:
                used_tokens += toks
                status = "truncated_24kb" if was_truncated else "active_inline"
            else:
                # Auto-demoted to a file pointer (~28 tokens)
                pointer_toks = 28
                used_tokens += pointer_toks
                status = "demoted_to_pointer"
                demoted_count += 1

        processed.append(
            {
                "name": entry.name,
                "path": entry.path,
                "level": entry.level,
                "level_label": entry.level_label,
                "trigger": entry.trigger,
                "raw_bytes": len(raw_bytes),
                "inline_tokens": toks,
                "status": status,
            }
        )

    return {
        "token_budget": token_budget,
        "used_startup_tokens": used_tokens,
        "remaining_budget_tokens": max(0, token_budget - used_tokens),
        "demoted_rules_count": demoted_count,
        "rules": processed,
    }


def classify_customization_path(path: str) -> dict[str, Any]:
    """Classify a customization path against Google Antigravity's `.agents/` vs. `.gemini/` rules.

    - Workspace customizations (`.agents/` or legacy `.agent/`): auto-discovered.
    - Walk-up Markdown rules (`AGENTS.md` or `GEMINI.md`): auto-discovered.
    - Workspace repository config (`<workspace>/.gemini/config.json`): auto-discovered (config only).
    - Global user customizations (`~/.gemini/config/...` or `~/.gemini/GEMINI.md`): auto-discovered.
    - Workspace `.gemini/{rules,skills,agents,plugins,hooks.json}`: NOT auto-discovered unless
      bridged via `.agents/{rules,skills,agents,plugins}.json`.
    """
    norm = path.strip().replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]

    if norm.startswith("~/.gemini/config/") or norm in {"~/.gemini/GEMINI.md", "~/.gemini/AGENTS.md"}:
        return {
            "path": path,
            "auto_discovered": True,
            "scope": "global_user",
            "reason": "Global machine-wide customization under ~/.gemini/config/ (or ~/.gemini/GEMINI.md).",
            "recommended_fix": None,
        }

    parts = [p for p in norm.split("/") if p]
    if not parts:
        return {
            "path": path,
            "auto_discovered": False,
            "scope": "invalid",
            "reason": "Empty path.",
            "recommended_fix": "Use .agents/ for workspace customizations or ~/.gemini/config/ for global customizations.",
        }

    if parts[-1] in {"AGENTS.md", "GEMINI.md"} and ".gemini" not in parts:
        return {
            "path": path,
            "auto_discovered": True,
            "scope": "workspace_markdown_rule",
            "reason": "Hierarchical walk-up Markdown rule (AGENTS.md / GEMINI.md).",
            "recommended_fix": None,
        }

    if parts == [".gemini", "config.json"] or (len(parts) >= 2 and parts[-2] == ".gemini" and parts[-1] == "config.json"):
        return {
            "path": path,
            "auto_discovered": True,
            "scope": "workspace_config",
            "reason": "Sole workspace-level .gemini file read by Antigravity (configures personal_customization_dir).",
            "recommended_fix": None,
        }

    if any(seg in CUSTOMIZATION_DOT_DIRS for seg in parts):
        return {
            "path": path,
            "auto_discovered": True,
            "scope": "workspace_dot_dir",
            "reason": "Standard Antigravity workspace customization inside .agents/ (or legacy alias .agent/).",
            "recommended_fix": None,
        }

    if ".gemini" in parts:
        return {
            "path": path,
            "auto_discovered": False,
            "scope": "unscanned_workspace_gemini",
            "reason": (
                "Antigravity does NOT auto-discover workspace .gemini/{rules,skills,agents,plugins,hooks.json}; "
                "only .gemini/config.json is read at the workspace level."
            ),
            "recommended_fix": (
                "Move to .agents/ (e.g. .agents/rules/ or .agents/skills/) OR bridge via "
                ".agents/rules.json / .agents/skills.json with {\"entries\": [{\"path\": \"../.gemini/...\"}]}."
            ),
        }

    return {
        "path": path,
        "auto_discovered": False,
        "scope": "unregistered_custom_path",
        "reason": "Path is outside .agents/ and ~/.gemini/config/.",
        "recommended_fix": "Place inside .agents/ or register the path in .agents/{rules,skills,agents,plugins}.json.",
    }


@dataclass
class SkillValidationReport:
    skill_dir: str
    valid: bool
    name: str
    description_len: int
    body_chars: int
    level1_metadata_tokens: int
    level2_body_tokens: int
    level3_resource_tokens: int
    errors: list[str] = field(default_factory=list)


def validate_skill_directory(skill_dir: Path) -> SkillValidationReport:
    """Validate an Agent Skill directory against the open `agentskills.io` & Skill Registry spec."""
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        return SkillValidationReport(
            skill_dir=str(skill_dir),
            valid=False,
            name="",
            description_len=0,
            body_chars=0,
            level1_metadata_tokens=0,
            level2_body_tokens=0,
            level3_resource_tokens=0,
            errors=["Missing required SKILL.md file"],
        )

    raw = skill_md.read_text(encoding="utf-8")
    if not raw.startswith("---\n"):
        errors.append("SKILL.md must begin with YAML frontmatter delimiter '---'")
        fm_data: dict[str, Any] = {}
        body = raw
    else:
        parts = raw.split("---", 2)
        if len(parts) < 3:
            errors.append("SKILL.md YAML frontmatter is not closed with '---'")
            fm_data = {}
            body = raw
        else:
            fm_data = yaml.safe_load(parts[1]) or {}
            body = parts[2].strip()

    name = str(fm_data.get("name", "")).strip()
    desc = str(fm_data.get("description", "")).strip()

    if not name:
        errors.append("Missing required 'name' in YAML frontmatter")
    else:
        if len(name) > MAX_SKILL_NAME_LEN:
            errors.append(f"name length ({len(name)}) exceeds {MAX_SKILL_NAME_LEN}")
        if not SKILL_NAME_RE.match(name):
            errors.append(f"name '{name}' must be lowercase alphanumeric + single hyphens")
        if name != skill_dir.name:
            errors.append(f"frontmatter name '{name}' must match directory name '{skill_dir.name}'")

    if not desc:
        errors.append("Missing required 'description' in YAML frontmatter")
    elif len(desc) > MAX_SKILL_DESC_LEN:
        errors.append(f"description length ({len(desc)}) exceeds {MAX_SKILL_DESC_LEN}")

    if len(body) > MAX_SKILL_BODY_CHARS:
        errors.append(f"SKILL.md body ({len(body)} chars) exceeds {MAX_SKILL_BODY_CHARS}")

    # Check directory depth, symlinks, and path traversal
    level3_tokens = 0
    for p in skill_dir.rglob("*"):
        if p.is_symlink():
            errors.append(f"Symlinks are prohibited in Skill bundles: {p}")
        rel_parts = p.relative_to(skill_dir).parts
        if len(rel_parts) > MAX_SKILL_DIR_DEPTH:
            errors.append(f"Directory depth ({len(rel_parts)}) exceeds {MAX_SKILL_DIR_DEPTH}: {p}")
        if ".." in rel_parts:
            errors.append(f"Relative path traversal '..' prohibited: {p}")
        if p.is_file() and p.name != "SKILL.md" and p.suffix in {".md", ".py", ".json", ".yaml", ".txt"}:
            level3_tokens += estimate_tokens(p.read_text(encoding="utf-8", errors="ignore"))

    l1_tokens = estimate_tokens(f"{name}: {desc}")
    l2_tokens = estimate_tokens(body)

    return SkillValidationReport(
        skill_dir=str(skill_dir),
        valid=len(errors) == 0,
        name=name,
        description_len=len(desc),
        body_chars=len(body),
        level1_metadata_tokens=l1_tokens,
        level2_body_tokens=l2_tokens,
        level3_resource_tokens=level3_tokens,
        errors=errors,
    )


def validate_skill_archive(skill_dir: Path) -> dict[str, Any]:
    """Package `skill_dir` into an in-memory `.zip` and verify all Skill Registry zip-bomb rules."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(skill_dir.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts:
                zf.write(p, arcname=str(p.relative_to(skill_dir)))

    zip_bytes = buf.tell()
    buf.seek(0)
    with zipfile.ZipFile(buf, "r") as zf:
        infos = zf.infolist()
        entry_count = len(infos)
        unzipped_bytes = sum(i.file_size for i in infos)
        has_traversal = any(".." in Path(i.filename).parts or i.filename.startswith("/") for i in infos)

    ratio = round(unzipped_bytes / max(zip_bytes, 1), 2)
    valid = (
        zip_bytes < MAX_SKILL_ZIP_BYTES
        and unzipped_bytes < MAX_SKILL_UNZIPPED_BYTES
        and ratio <= MAX_SKILL_COMPRESSION_RATIO
        and entry_count < MAX_SKILL_ZIP_ENTRIES
        and not has_traversal
    )
    return {
        "skill": skill_dir.name,
        "valid_archive": valid,
        "zip_bytes": zip_bytes,
        "unzipped_bytes": unzipped_bytes,
        "compression_ratio": ratio,
        "entry_count": entry_count,
        "has_traversal": has_traversal,
    }


def compute_skill_disclosure_tokens(num_skills: int = 40, active_skills_used: int = 1) -> dict[str, Any]:
    """Compare Eager Full-Prompt Injection vs 3-Level Progressive Skill Disclosure across `num_skills`."""
    avg_l1 = 42
    avg_l2 = 680
    avg_l3 = 920
    eager_startup = num_skills * (avg_l1 + avg_l2 + avg_l3)
    progressive_startup = num_skills * avg_l1
    progressive_active = progressive_startup + active_skills_used * (avg_l2 + avg_l3)
    savings_pct = round((1.0 - (progressive_active / max(eager_startup, 1))) * 100.0, 2)
    return {
        "num_skills_installed": num_skills,
        "active_skills_triggered": active_skills_used,
        "eager_startup_tokens": eager_startup,
        "progressive_startup_tokens": progressive_startup,
        "progressive_total_turn_tokens": progressive_active,
        "token_savings_percent": savings_pct,
    }


def benchmark_cli_skills_mcp() -> list[dict[str, Any]]:
    """4-Way Head-to-Head Benchmark: Sandboxed CLI vs SKILL.md+Scripts vs Eager MCP vs Lazy MCP."""
    return [
        {
            "paradigm": "A. Sandboxed CLI & Unix Pipes (git / jq / uv)",
            "startup_schema_tokens": 140,
            "active_turn_tokens": 390,
            "p95_latency_ms": 18.0,
            "pipe_composable": True,
            "cross_org_oauth_governance": False,
            "best_for": "Local developer workflows, composable stdout filtering, zero schema bloat",
        },
        {
            "paradigm": "B. Agent Skill (SKILL.md + scripts/ via SkillToolset)",
            "startup_schema_tokens": 168,
            "active_turn_tokens": 920,
            "p95_latency_ms": 420.0,
            "pipe_composable": True,
            "cross_org_oauth_governance": False,
            "best_for": "Multi-step domain SOPs, runbooks, and bundled validation scripts",
        },
        {
            "paradigm": "C. Eager MCP Server (40 Tools Loaded at Startup)",
            "startup_schema_tokens": 32_400,
            "active_turn_tokens": 33_100,
            "p95_latency_ms": 1150.0,
            "pipe_composable": False,
            "cross_org_oauth_governance": True,
            "best_for": "Small dedicated toolsets (<8 tools); anti-pattern when mounting 40+ tools eagerly",
        },
        {
            "paradigm": "D. Lazy On-Demand MCP (call_mcp_tool + Streamable HTTP)",
            "startup_schema_tokens": 640,
            "active_turn_tokens": 1_480,
            "p95_latency_ms": 540.0,
            "pipe_composable": False,
            "cross_org_oauth_governance": True,
            "best_for": "Enterprise SaaS/DB connectors (Federated Query, OAuth 2.1, Agent Gateway ABAC)",
        },
    ]


EIGHT_PRIMITIVES: list[dict[str, Any]] = [
    {
        "id": "system_prompt",
        "name": "1. System Prompt",
        "determinism": 0.35,
        "startup_tokens": 1200,
        "dynamic_tokens": 0,
        "ideal_use": "Global persona, output contract, invariant framing",
    },
    {
        "id": "workspace_rule",
        "name": "2. Workspace Rule (AGENTS.md / rules/*.md)",
        "determinism": 0.55,
        "startup_tokens": 650,
        "dynamic_tokens": 120,
        "ideal_use": "Repo coding standards, directory conventions (<=20k token budget, <=24KB/file)",
    },
    {
        "id": "agent_skill",
        "name": "3. Agent Skill (SKILL.md + references/ + scripts/)",
        "determinism": 0.82,
        "startup_tokens": 42,
        "dynamic_tokens": 850,
        "ideal_use": "On-demand domain SOPs, checklists, deterministic helper scripts",
    },
    {
        "id": "lifecycle_hook",
        "name": "4. Lifecycle Hook (hooks.json)",
        "determinism": 1.00,
        "startup_tokens": 0,
        "dynamic_tokens": 60,
        "ideal_use": "100% deterministic PreToolUse block, PostToolUse linter sensor, Stop DoD gate",
    },
    {
        "id": "sandboxed_cli",
        "name": "5. Sandboxed CLI & Unix Pipes",
        "determinism": 0.98,
        "startup_tokens": 140,
        "dynamic_tokens": 350,
        "ideal_use": "Fast local dev binaries, Unix pipelines, prefix-matchable sandbox commands",
    },
    {
        "id": "mcp_server",
        "name": "6. MCP Server (Stdio / Streamable HTTP)",
        "determinism": 0.96,
        "startup_tokens": 640,
        "dynamic_tokens": 840,
        "ideal_use": "Typed cross-boundary integrations, Federated Query DBs, OAuth 2.1 + Agent Gateway",
    },
    {
        "id": "subagent_workflow_swarm",
        "name": "7. Subagent / run_workflow / swarm / A2A",
        "determinism": 0.88,
        "startup_tokens": 0,
        "dynamic_tokens": 3400,
        "ideal_use": "Context isolation, parallel map-reduce fan-out, Generator-Critic verification",
    },
    {
        "id": "deterministic_code",
        "name": "8. Deterministic Application Code / SQL",
        "determinism": 1.00,
        "startup_tokens": 0,
        "dynamic_tokens": 0,
        "ideal_use": "Exact math, schema validation, state mutations, zero-latency/zero-token logic",
    },
]


def score_8_primitives(
    requires_hard_block: bool = False,
    cross_org_auth: bool = False,
    repeatable_sop: bool = False,
    pure_algorithmic_task: bool = False,
    parallel_isolation_needed: bool = False,
) -> list[dict[str, Any]]:
    """Rank the 8 AI-Native primitives for a workload requirement profile."""
    scored: list[dict[str, Any]] = []
    for prim in EIGHT_PRIMITIVES:
        pid = prim["id"]
        score = 50.0
        if pure_algorithmic_task and pid == "deterministic_code":
            score += 48.0
        if requires_hard_block and pid == "lifecycle_hook":
            score += 47.0
        if cross_org_auth and pid == "mcp_server":
            score += 44.0
        if repeatable_sop and pid == "agent_skill":
            score += 43.0
        if parallel_isolation_needed and pid == "subagent_workflow_swarm":
            score += 42.0
        scored.append({**prim, "fit_score": round(score, 1)})
    scored.sort(key=lambda x: x["fit_score"], reverse=True)
    return scored


@dataclass(frozen=True)
class ArchitectureCandidate:
    arch_id: str
    name: str
    model_tier: str
    orchestration: str
    tool_strategy: str
    harness_level: str
    p99_latency_ms: float
    monthly_cost_usd: float
    pass_rate: float
    determinism_score: float
    blast_radius_risk: float  # lower is safer (0.0 to 1.0)


CANDIDATE_ARCHITECTURES: list[ArchitectureCandidate] = [
    ArchitectureCandidate(
        arch_id="arch_01_deterministic_microservice",
        name="Pure Python + SQL State Machine (Zero LLM)",
        model_tier="none",
        orchestration="deterministic_code",
        tool_strategy="native_code",
        harness_level="strict_types",
        p99_latency_ms=35.0,
        monthly_cost_usd=12.0,
        pass_rate=0.995,
        determinism_score=1.00,
        blast_radius_risk=0.02,
    ),
    ArchitectureCandidate(
        arch_id="arch_02_flash_lite_router_workflow",
        name="Gemini 3.5 Flash-Lite + DAG Workflow + Sandboxed CLI",
        model_tier="gemini-3.5-flash-lite",
        orchestration="adk_workflow_dag",
        tool_strategy="sandboxed_cli",
        harness_level="hooks_and_sensors",
        p99_latency_ms=680.0,
        monthly_cost_usd=65.0,
        pass_rate=0.942,
        determinism_score=0.93,
        blast_radius_risk=0.08,
    ),
    ArchitectureCandidate(
        arch_id="arch_03_flash_workflow_progressive_skills",
        name="Gemini 3.8 Flash + DAG Workflow + Progressive SKILL.md + Hooks",
        model_tier="gemini-3.8-flash",
        orchestration="adk_workflow_dag",
        tool_strategy="progressive_skills",
        harness_level="hooks_and_sensors",
        p99_latency_ms=1350.0,
        monthly_cost_usd=185.0,
        pass_rate=0.978,
        determinism_score=0.94,
        blast_radius_risk=0.06,
    ),
    ArchitectureCandidate(
        arch_id="arch_04_flash_lazy_mcp_gateway",
        name="Gemini 3.8 Flash + Lazy Streamable HTTP MCP + Agent Gateway",
        model_tier="gemini-3.8-flash",
        orchestration="bounded_react_agent",
        tool_strategy="lazy_mcp_gateway",
        harness_level="hooks_and_sensors",
        p99_latency_ms=1920.0,
        monthly_cost_usd=260.0,
        pass_rate=0.968,
        determinism_score=0.90,
        blast_radius_risk=0.07,
    ),
    ArchitectureCandidate(
        arch_id="arch_05_flash_eager_mcp_unharnessed",
        name="Gemini 3.8 Flash + 50 Eager MCP Tools (Unharnessed Anti-Pattern)",
        model_tier="gemini-3.8-flash",
        orchestration="unbounded_react_agent",
        tool_strategy="eager_mcp_50_tools",
        harness_level="prompt_only",
        p99_latency_ms=4850.0,
        monthly_cost_usd=1420.0,
        pass_rate=0.715,
        determinism_score=0.45,
        blast_radius_risk=0.68,
    ),
    ArchitectureCandidate(
        arch_id="arch_06_pro_run_workflow_verifier",
        name="Gemini 4 Argon + run_workflow (parallel + verify) + Full Harness",
        model_tier="gemini-4-argon",
        orchestration="run_workflow_verified",
        tool_strategy="progressive_skills_plus_lazy_mcp",
        harness_level="hooks_and_sensors",
        p99_latency_ms=3400.0,
        monthly_cost_usd=540.0,
        pass_rate=0.992,
        determinism_score=0.95,
        blast_radius_risk=0.05,
    ),
    ArchitectureCandidate(
        arch_id="arch_07_pro_unbounded_swarm_unharnessed",
        name="Gemini 4 Argon + 6-Agent Unbounded Swarm (Unharnessed)",
        model_tier="gemini-4-argon",
        orchestration="unbounded_swarm",
        tool_strategy="eager_mcp_50_tools",
        harness_level="prompt_only",
        p99_latency_ms=14200.0,
        monthly_cost_usd=3850.0,
        pass_rate=0.790,
        determinism_score=0.38,
        blast_radius_risk=0.75,
    ),
    ArchitectureCandidate(
        arch_id="arch_08_hybrid_tiered_a2a_enterprise",
        name="Tiered Router (3.5 Flash-Lite -> 3.8 Flash -> 4 Argon) + A2A + Gateway",
        model_tier="tiered_routing",
        orchestration="workflow_plus_a2a",
        tool_strategy="progressive_skills_plus_lazy_mcp",
        harness_level="hooks_and_sensors",
        p99_latency_ms=1680.0,
        monthly_cost_usd=230.0,
        pass_rate=0.986,
        determinism_score=0.94,
        blast_radius_risk=0.05,
    ),
]


def compute_pareto_frontier(
    candidates: list[ArchitectureCandidate] | None = None,
) -> list[dict[str, Any]]:
    """Identify Pareto-optimal architectures minimizing (latency, cost, risk) and maximizing pass_rate."""
    pool = candidates or CANDIDATE_ARCHITECTURES
    results: list[dict[str, Any]] = []
    for c in pool:
        dominated_by: list[str] = []
        for other in pool:
            if other.arch_id == c.arch_id:
                continue
            if (other.model_tier == "none") != (c.model_tier == "none"):
                continue
            no_worse = (
                other.p99_latency_ms <= c.p99_latency_ms
                and other.monthly_cost_usd <= c.monthly_cost_usd
                and other.pass_rate >= c.pass_rate
                and other.blast_radius_risk <= c.blast_radius_risk
            )
            strictly_better = (
                other.p99_latency_ms < c.p99_latency_ms
                or other.monthly_cost_usd < c.monthly_cost_usd
                or other.pass_rate > c.pass_rate
                or other.blast_radius_risk < c.blast_radius_risk
            )
            if no_worse and strictly_better:
                dominated_by.append(other.arch_id)
        row = asdict(c)
        row["is_pareto_optimal"] = len(dominated_by) == 0
        row["dominated_by"] = dominated_by
        results.append(row)
    return results


def recommend_architecture(
    max_p99_latency_ms: float = 2500.0,
    max_monthly_cost_usd: float = 400.0,
    min_pass_rate: float = 0.96,
    require_open_ended_reasoning: bool = True,
) -> dict[str, Any]:
    """Select the highest-pass-rate Pareto-optimal architecture meeting hard SLA/FinOps constraints."""
    frontier = compute_pareto_frontier()
    feasible = [
        r
        for r in frontier
        if r["p99_latency_ms"] <= max_p99_latency_ms
        and r["monthly_cost_usd"] <= max_monthly_cost_usd
        and r["pass_rate"] >= min_pass_rate
        and (not require_open_ended_reasoning or r["model_tier"] != "none")
    ]
    feasible.sort(key=lambda r: (-r["pass_rate"], r["monthly_cost_usd"]))
    return {
        "constraints": {
            "max_p99_latency_ms": max_p99_latency_ms,
            "max_monthly_cost_usd": max_monthly_cost_usd,
            "min_pass_rate": min_pass_rate,
            "require_open_ended_reasoning": require_open_ended_reasoning,
        },
        "recommended": feasible[0] if feasible else frontier[0],
        "feasible_count": len(feasible),
        "all_evaluated": frontier,
    }
