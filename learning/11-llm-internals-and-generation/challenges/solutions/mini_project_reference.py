"""Reference implementation for Folder 11 Mini-Project:
Constrained Long-Context Incident Investigation Studio.

Run from learning/:  uv run --offline python 11-llm-internals-and-generation/challenges/solutions/mini_project_reference.py
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Literal

import learnkit  # import FIRST: seeds RNG and points caches at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04, Q13)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import torch  # noqa: E402
from pydantic import BaseModel, ConfigDict, Field, ValidationError  # noqa: E402

rng = learnkit.setup()
PALETTE = learnkit.plots.PALETTE
ARTIFACTS_DIR = Path(__file__).resolve().parents[3] / ".cache" / "artifacts" / "11"
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------------------------
# 1. Pydantic Incident Triage Contract
# ---------------------------------------------------------------------------------------------

class IncidentTriageReport(BaseModel):
    """Strict schema for automated cloud infrastructure incident response."""
    model_config = ConfigDict(extra="forbid")

    root_cause_service: Literal["payment-gateway", "auth-service", "cache-cluster", "inventory-db"] = Field(
        description="Failing upstream microservice"
    )
    severity: Literal["SEV-1", "SEV-2", "SEV-3"] = Field(
        description="Assessed incident severity level"
    )
    recovery_action: Literal["restart-pod", "flush-cache", "failover-replica", "rate-limit"] = Field(
        description="Immediate automated remediation action"
    )
    escalate_oncall: bool = Field(
        description="Whether immediate human on-call paging is required"
    )

SERVICES = ["payment-gateway", "auth-service", "cache-cluster", "inventory-db"]
SEVERITIES = ["SEV-1", "SEV-2", "SEV-3"]
ACTIONS = ["restart-pod", "flush-cache", "failover-replica", "rate-limit"]
ESCALATES = ["true", "false"]

ALL_CANONICAL_REPORTS = [
    f'{{"root_cause_service": "{svc}", "severity": "{sev}", "recovery_action": "{act}", "escalate_oncall": {esc}}}'
    for svc in SERVICES for sev in SEVERITIES for act in ACTIONS for esc in ESCALATES
]

VOCAB = [
    '{"root_cause_service": "',
    '", "severity": "',
    '", "recovery_action": "',
    '", "escalate_oncall": ',
    '}',
    '<eos>',
    # Services
    'payment-gateway', 'auth-service', 'cache-cluster', 'inventory-db',
    # Severities
    'SEV-1', 'SEV-2', 'SEV-3',
    # Actions
    'restart-pod', 'flush-cache', 'failover-replica', 'rate-limit',
    # Booleans
    'true', 'false',
    # Distractors
    '```json\n', '```\n', 'unknown', 'null', 'SEV-0', 'reboot-server', '\n', ' '
]

VOCAB_TO_ID = {t: i for i, t in enumerate(VOCAB)}
ID_TO_VOCAB = {i: t for i, t in enumerate(VOCAB)}

# ---------------------------------------------------------------------------------------------
# 2. Grammar-Constrained Token Masker
# ---------------------------------------------------------------------------------------------

class IncidentGrammarMasker:
    """Finite-state prefix validator for incident report generation."""
    def __init__(self, canonical_targets: list[str], vocab: list[str]):
        self.targets = list(canonical_targets)
        self.vocab = list(vocab)
        self.target_set = set(self.targets)

    def mask_logits(self, logits: torch.Tensor, prefix: str) -> torch.Tensor:
        is_complete = prefix in self.target_set
        allowed = torch.zeros(len(self.vocab), dtype=torch.bool)
        for idx, tok in enumerate(self.vocab):
            if tok == '<eos>':
                if is_complete:
                    allowed[idx] = True
            elif not is_complete:
                cand = prefix + tok
                if any(w.startswith(cand) for w in self.targets):
                    allowed[idx] = True
        masked = logits.clone()
        masked[~allowed] = -torch.inf
        return masked

# ---------------------------------------------------------------------------------------------
# 3. RoPE Context Window Extension (NTK-Aware Scaling)
# ---------------------------------------------------------------------------------------------

def compute_ntk_thetas(dim: int, scale: float, base: float = 10000.0) -> torch.Tensor:
    base_ntk = base * (scale ** (dim / (dim - 2)))
    i = torch.arange(0, dim, 2).float()
    return 1.0 / (base_ntk ** (i / dim))

def apply_rotary_emb(x: torch.Tensor, pos: torch.Tensor, thetas: torch.Tensor) -> torch.Tensor:
    half_d = x.shape[-1] // 2
    angles = pos.unsqueeze(-1) * thetas.unsqueeze(0)
    cos = torch.cos(angles)
    sin = torch.sin(angles)
    x1, x2 = x[..., :half_d], x[..., half_d:]
    return torch.cat([x1 * cos - x2 * sin, x1 * sin + x2 * cos], dim=-1)

# ---------------------------------------------------------------------------------------------
# 4. Long-Context Incident Investigation Pipeline
# ---------------------------------------------------------------------------------------------

def run_incident_studio():
    print("=" * 80)
    print("Folder 11 Mini-Project: Constrained Long-Context Incident Studio")
    print("=" * 80)

    dim = 64
    l_train = 512
    l_trace = 2048  # Long trace sequence length (4x extension)
    scale = l_trace / l_train
    _thetas_ntk = compute_ntk_thetas(dim, scale=scale)

    masker = IncidentGrammarMasker(ALL_CANONICAL_REPORTS, VOCAB)
    print(f"Total canonical valid incident reports: {len(ALL_CANONICAL_REPORTS)}")
    print(f"NTK-aware RoPE scale factor: {scale:.1f}x (from {l_train} to {l_trace} tokens)")

    # Execute 25 automated incident investigations
    n_trials = 25
    validated_reports = []
    latencies_constrained = []
    latencies_unconstrained = []
    unconstrained_failures = 0

    for trial in range(n_trials):
        seed = 7000 + trial * 19
        g = torch.Generator().manual_seed(seed)

        # 1. Constrained decoding
        t0 = time.perf_counter()
        prefix = ""
        for _step in range(25):
            raw_logits = torch.randn(len(VOCAB), generator=g) * 1.5
            # Inject bias for specific root-cause
            if "root_cause_service" in prefix and not any(s in prefix for s in SERVICES):
                raw_logits[VOCAB_TO_ID['payment-gateway']] = 4.0
                raw_logits[VOCAB_TO_ID['unknown']] = 5.0  # Invalid distractor!

            logits = masker.mask_logits(raw_logits, prefix)
            probs = torch.softmax(logits, dim=-1)
            tok_id = torch.multinomial(probs, 1).item()
            tok = VOCAB[tok_id]
            if tok == '<eos>':
                break
            prefix += tok
            if prefix in ALL_CANONICAL_REPORTS:
                break
        t_const = (time.perf_counter() - t0) * 1000.0
        latencies_constrained.append(t_const)

        report = IncidentTriageReport.model_validate_json(prefix)
        validated_reports.append(report)

        # 2. Unconstrained decoding from same logits
        t0 = time.perf_counter()
        u_prefix = ""
        for _step in range(25):
            raw_logits = torch.randn(len(VOCAB), generator=g) * 1.5
            if "root_cause_service" in u_prefix and not any(s in u_prefix for s in SERVICES):
                raw_logits[VOCAB_TO_ID['payment-gateway']] = 4.0
                raw_logits[VOCAB_TO_ID['unknown']] = 5.0

            probs = torch.softmax(raw_logits, dim=-1)
            tok_id = torch.multinomial(probs, 1).item()
            tok = VOCAB[tok_id]
            if tok == '<eos>':
                break
            u_prefix += tok

        t_unconst = (time.perf_counter() - t0) * 1000.0
        latencies_unconstrained.append(t_unconst)
        try:
            IncidentTriageReport.model_validate_json(u_prefix)
        except (ValidationError, Exception):
            unconstrained_failures += 1

    pass_rate_c = len(validated_reports) / n_trials * 100.0
    pass_rate_u = (n_trials - unconstrained_failures) / n_trials * 100.0

    print("\n--- Studio Evaluation Results ---")
    print(f"Total Incident Trials:             {n_trials}")
    print(f"Constrained Schema Pass Rate:      {pass_rate_c:.1f}% ({len(validated_reports)}/{n_trials})")
    print(f"Unconstrained Schema Pass Rate:    {pass_rate_u:.1f}% ({n_trials - unconstrained_failures}/{n_trials})")
    print(f"Mean Constrained Decoding Time:    {np.mean(latencies_constrained):.2f} ms")
    print(f"Mean Unconstrained Decoding Time:  {np.mean(latencies_unconstrained):.2f} ms")

    assert pass_rate_c == 100.0, f"Expected 100% constrained pass rate, got {pass_rate_c}%"
    assert pass_rate_u < 100.0, f"Expected unconstrained failure due to distractors, got {pass_rate_u}%"

    # Save artifact plot
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.5), layout="constrained")

    # Plot 1: Schema Compliance
    ax1.bar(["Constrained (Grammar Masked)", "Unconstrained (Prompt Only)"], [pass_rate_c, pass_rate_u],
            color=[PALETTE[0], PALETTE[3]], width=0.55)
    ax1.set_ylabel("Pydantic Validation Pass Rate (%)", fontsize=11, fontweight="bold")
    ax1.set_ylim(0, 110)
    ax1.set_title("Incident Triage Schema Compliance", fontsize=12, fontweight="bold")
    ax1.grid(True, linestyle="--", alpha=0.4, axis="y")
    for idx, val in enumerate([pass_rate_c, pass_rate_u]):
        ax1.text(idx, val + 2, f"{val:.1f}%", ha="center", fontweight="bold")

    # Plot 2: Latency Distribution
    ax2.boxplot([latencies_constrained, latencies_unconstrained], tick_labels=["Constrained", "Unconstrained"])
    ax2.set_ylabel("Decoding Time (ms)", fontsize=11, fontweight="bold")
    ax2.set_title("Local Decoding Latency Comparison", fontsize=12, fontweight="bold")
    ax2.grid(True, linestyle="--", alpha=0.4)

    fig_path = ARTIFACTS_DIR / "incident_studio.png"
    plt.savefig(fig_path, dpi=150)
    plt.close()
    print(f"\nArtifact saved to: {fig_path}")

    print("\nSample Validated Triage Report:")
    sample = validated_reports[0]
    print(json.dumps(sample.model_dump(), indent=2))
    print("\n✅ Mini-project completed successfully!")

if __name__ == "__main__":
    run_incident_studio()
