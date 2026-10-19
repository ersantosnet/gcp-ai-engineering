"""Folder 17 · Notebook 04 — Reference solutions to challenges.

Run from `learning/`: uv run python 17-inference-optimization-and-serving/challenges/solutions/04_solutions.py

- Challenge 1: Speculative Tree Attention Mask Generation for candidate token trees.
- Challenge 2: Adaptive Speculation Controller dynamically tuning gamma based on trailing acceptance rates.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import torch

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Speculative Tree Attention Mask Generation
# ---------------------------------------------------------------------------------------------------------------------
def build_tree_attention_mask(
    tree_edges: list[tuple[int, int]],
    num_nodes: int,
) -> torch.Tensor:
    """Builds an attention mask for a speculative candidate tree.

    A node j can attend to node i if and only if node i is an ancestor of node j (or i == j).
    Returns:
        mask tensor of shape (num_nodes, num_nodes) where True indicates permitted attention.
    """
    # Adjacency matrix: parent -> children
    parent_map: dict[int, int] = {}
    for parent, child in tree_edges:
        parent_map[child] = parent

    mask = torch.zeros((num_nodes, num_nodes), dtype=torch.bool)

    for node in range(num_nodes):
        curr: int | None = node
        while curr is not None:
            mask[node, curr] = True
            curr = parent_map.get(curr, None)

    return mask


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Adaptive Speculation Controller
# ---------------------------------------------------------------------------------------------------------------------
class AdaptiveSpeculationController:
    """Dynamically adjusts speculation window gamma based on trailing token acceptance rates."""

    def __init__(
        self,
        initial_gamma: int = 4,
        min_gamma: int = 1,
        max_gamma: int = 6,
        high_threshold: float = 0.85,
        low_threshold: float = 0.50,
    ) -> None:
        self.gamma = initial_gamma
        self.min_gamma = min_gamma
        self.max_gamma = max_gamma
        self.high_threshold = high_threshold
        self.low_threshold = low_threshold
        self.trailing_acceptance_rates: list[float] = []

    def record_step(self, accepted_tokens: int, proposed_tokens: int) -> None:
        rate = accepted_tokens / max(1, proposed_tokens)
        self.trailing_acceptance_rates.append(rate)
        if len(self.trailing_acceptance_rates) > 5:
            self.trailing_acceptance_rates.pop(0)

        smooth_rate = sum(self.trailing_acceptance_rates) / len(self.trailing_acceptance_rates)

        # Adapt gamma
        if smooth_rate >= self.high_threshold and self.gamma < self.max_gamma:
            self.gamma += 1
        elif smooth_rate <= self.low_threshold and self.gamma > self.min_gamma:
            self.gamma -= 1


def main() -> None:
    print("=== Challenge 1: Speculative Tree Attention Mask Generation ===")
    # Binary candidate tree with 7 nodes (root=0, children: 1, 2; children of 1: 3, 4; children of 2: 5, 6)
    edges = [
        (0, 1),
        (0, 2),
        (1, 3),
        (1, 4),
        (2, 5),
        (2, 6),
    ]
    num_nodes = 7
    mask = build_tree_attention_mask(edges, num_nodes)

    print("Tree Attention Permitted Attention Paths (7-node binary tree):")
    for row_idx in range(num_nodes):
        attended = [col_idx for col_idx in range(num_nodes) if mask[row_idx, col_idx].item()]
        print(f"Node {row_idx} attends to ancestors: {attended}")

    # Node 3 is child of 1, child of 0 -> should attend to [0, 1, 3]
    assert mask[3, 0] and mask[3, 1] and mask[3, 3], "Node 3 must attend to 0, 1, 3!"
    # Node 3 should NOT attend to parallel branch node 2 or 5
    assert not mask[3, 2] and not mask[3, 5], "Node 3 must NOT attend to sibling branch nodes!"
    print("✅ Speculative tree attention mask correctly enforces ancestor causal dependencies!")

    print("\n=== Challenge 2: Adaptive Speculation Controller ===")
    controller = AdaptiveSpeculationController(initial_gamma=3)

    # 1. High acceptance phase (e.g. repetitive code / boilerplate) -> gamma expands
    for _ in range(8):
        controller.record_step(accepted_tokens=controller.gamma, proposed_tokens=controller.gamma)
    print(f"Gamma after high acceptance (alpha=1.0): {controller.gamma}")
    assert controller.gamma > 3, "Controller should expand gamma when acceptance rate is high!"

    # 2. Low acceptance phase (e.g. complex reasoning branch) -> gamma contracts
    for _ in range(8):
        controller.record_step(accepted_tokens=0, proposed_tokens=controller.gamma)
    print(f"Gamma after low acceptance (alpha=0.0):  {controller.gamma}")
    assert controller.gamma == controller.min_gamma, "Controller should contract gamma to min_gamma under low acceptance!"
    print("✅ Adaptive speculation controller verified!")


if __name__ == "__main__":
    main()
