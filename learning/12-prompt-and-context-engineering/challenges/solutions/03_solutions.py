"""Folder 12 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:
    uv run python 12-prompt-and-context-engineering/challenges/solutions/03_solutions.py

- Challenge 1: Automated GEPA Mutation Engine generating alternative candidate instructions from error clusters.
- Challenge 2: Cost-Constrained Pareto Optimizer filtering prompts by max token budget.
"""

import learnkit  # noqa: I001

from dataclasses import dataclass
import matplotlib

matplotlib.use("Agg")
learnkit.setup()


@dataclass
class PromptVariant:
    name: str
    instruction: str
    token_cost: int
    dev_accuracy: float


# =====================================================================
# Challenge 1: Automated GEPA Mutation Engine
# =====================================================================
def generate_gepa_mutations(base_instruction: str, failure_cluster: list[dict[str, str]]) -> list[str]:
    """Generates targeted candidate mutations addressing specific error clusters."""
    mutations: list[str] = []

    # Mutation 1: Rule-augmented directive
    rules = []
    for f in failure_cluster[:3]:
        rules.append(f"When query involves '{f['keyword']}', route to {f['true_label']}.")
    m1 = f"{base_instruction}\nExplicit Boundary Constraints:\n" + "\n".join(f"- {r}" for r in rules)
    mutations.append(m1)

    # Mutation 2: Role-specialized framing
    m2 = (
        f"You are a specialized policy compliance classifier. {base_instruction} "
        f"Pay strict attention to boundary confusion around {[f['keyword'] for f in failure_cluster[:2]]}."
    )
    mutations.append(m2)

    # Mutation 3: Negative constraint framing
    m3 = (
        f"{base_instruction} "
        f"CRITICAL: Do NOT misclassify {[f['keyword'] for f in failure_cluster]} as technical tickets."
    )
    mutations.append(m3)

    return mutations


# =====================================================================
# Challenge 2: Cost-Constrained Pareto Optimizer
# =====================================================================
def select_best_prompt_within_budget(candidates: list[PromptVariant], max_token_budget: int) -> PromptVariant:
    """Selects the highest-accuracy candidate whose token cost is <= max_token_budget."""
    feasible = [c for c in candidates if c.token_cost <= max_token_budget]
    if not feasible:
        # Fall back to the lowest-cost candidate if none fit
        return min(candidates, key=lambda c: c.token_cost)
    # Return highest accuracy among feasible
    return max(feasible, key=lambda c: (c.dev_accuracy, -c.token_cost))


def main() -> None:
    print("Testing Challenge 1: Automated GEPA Mutation Engine...")
    base = "Classify enterprise customer support tickets."
    failures = [
        {"keyword": "2FA phone reset", "true_label": "ACCOUNT_SECURITY"},
        {"keyword": "VAT tax exemption", "true_label": "BILLING"},
    ]
    mutations = generate_gepa_mutations(base, failures)
    learnkit.check(len(mutations) == 3, "Mutation engine must produce 3 distinct variants")
    learnkit.check("ACCOUNT_SECURITY" in mutations[0], "First mutation must incorporate targeted category constraint")
    print(f"Generated {len(mutations)} mutations successfully.")

    print("\nTesting Challenge 2: Cost-Constrained Pareto Optimizer...")
    pool = [
        PromptVariant(name="v0_minimal", instruction="Classify.", token_cost=80, dev_accuracy=0.68),
        PromptVariant(name="v1_rules", instruction="Classify with rules.", token_cost=190, dev_accuracy=0.88),
        PromptVariant(name="v2_rules_fewshot", instruction="Classify with rules and examples.", token_cost=240, dev_accuracy=0.96),
        PromptVariant(name="v3_exhaustive", instruction="Exhaustive catalog.", token_cost=450, dev_accuracy=0.97),
    ]

    # Test budget constraint 250 -> should select v2 (acc=0.96, cost=240)
    best_250 = select_best_prompt_within_budget(pool, max_token_budget=250)
    print(f"Best within 250 tokens: {best_250.name} (Acc={best_250.dev_accuracy:.2f}, Cost={best_250.token_cost})")
    learnkit.assert_equal(best_250.name, "v2_rules_fewshot", name="Best within 250 token budget")

    # Test budget constraint 150 -> should select v0 (cost=80)
    best_150 = select_best_prompt_within_budget(pool, max_token_budget=150)
    print(f"Best within 150 tokens: {best_150.name} (Acc={best_150.dev_accuracy:.2f}, Cost={best_150.token_cost})")
    learnkit.assert_equal(best_150.name, "v0_minimal", name="Best within 150 token budget")

    # Test unconstrained budget 500 -> should select v3 (acc=0.97, cost=450)
    best_500 = select_best_prompt_within_budget(pool, max_token_budget=500)
    print(f"Best within 500 tokens: {best_500.name} (Acc={best_500.dev_accuracy:.2f}, Cost={best_500.token_cost})")
    learnkit.assert_equal(best_500.name, "v3_exhaustive", name="Best within 500 token budget")

    print("\n✅ All Challenge 1 & 2 solutions verified successfully.")


if __name__ == "__main__":
    main()
