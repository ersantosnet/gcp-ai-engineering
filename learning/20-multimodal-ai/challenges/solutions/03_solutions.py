"""Folder 20 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 20-multimodal-ai/challenges/solutions/03_solutions.py

- Challenge 1 — Layout-Aware Reading Order with Footnote & Margin Deferral: extend Recursive XY-Cut
  with semantic block classification to isolate sidebars and bottom footnotes, ensuring that body
  narrative flows uninterrupted across columns before footnote text is visited.
- Challenge 2 — Dynamic Aspect-Ratio Preserving Tiling Grid Optimizer: implement the optimal integer
  tiling grid (n_w, n_h) for arbitrary image resolutions under a hard maximum tile budget (max_tiles=4
  or 14) that minimizes aspect ratio distortion, verifying against extreme panoramic and receipt images.
"""

from __future__ import annotations

from dataclasses import dataclass

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Hierarchical XY-Cut with Footnote and Marginal Note Deferral
# ---------------------------------------------------------------------------------------------------------------------
@dataclass
class DocumentBlock:
    """Document bounding box with semantic block classification."""

    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    semantic_type: str  # "header", "body", "margin_note", "footnote", "footer"


def xy_cut_with_semantic_deferral(
    boxes: list[DocumentBlock],
    page_h: float = 1000.0,
    page_w: float = 800.0,
    min_gap_y: float = 30.0,
    min_gap_x: float = 25.0,
) -> list[DocumentBlock]:
    """Decompose document preserving narrative flow by deferring margin notes and footnotes."""
    # Classify / partition by semantic type
    headers = [b for b in boxes if b.semantic_type == "header"]
    footers = [b for b in boxes if b.semantic_type == "footer"]
    footnotes = [b for b in boxes if b.semantic_type == "footnote"]
    margins = [b for b in boxes if b.semantic_type == "margin_note"]
    body = [b for b in boxes if b.semantic_type == "body"]

    # Base XY-cut helper for standard rectangular blocks
    def _base_xy_cut(sub_boxes: list[DocumentBlock]) -> list[DocumentBlock]:
        if len(sub_boxes) <= 1:
            return sub_boxes

        # 1. Horizontal cuts
        y_intervals = sorted([(b.y0, b.y1) for b in sub_boxes], key=lambda item: item[0])
        merged_y: list[list[float]] = []
        for start, end in y_intervals:
            if not merged_y or start > merged_y[-1][1]:
                merged_y.append([start, end])
            else:
                merged_y[-1][1] = max(merged_y[-1][1], end)

        for i in range(len(merged_y) - 1):
            gap = merged_y[i + 1][0] - merged_y[i][1]
            if gap >= min_gap_y:
                cut_coord = 0.5 * (merged_y[i][1] + merged_y[i + 1][0])
                top = [b for b in sub_boxes if b.y1 <= cut_coord]
                bottom = [b for b in sub_boxes if b.y0 >= cut_coord]
                if top and bottom and len(top) + len(bottom) == len(sub_boxes):
                    return _base_xy_cut(top) + _base_xy_cut(bottom)

        # 2. Vertical cuts
        x_intervals = sorted([(b.x0, b.x1) for b in sub_boxes], key=lambda item: item[0])
        merged_x: list[list[float]] = []
        for start, end in x_intervals:
            if not merged_x or start > merged_x[-1][1]:
                merged_x.append([start, end])
            else:
                merged_x[-1][1] = max(merged_x[-1][1], end)

        for i in range(len(merged_x) - 1):
            gap = merged_x[i + 1][0] - merged_x[i][1]
            if gap >= min_gap_x:
                cut_coord = 0.5 * (merged_x[i][1] + merged_x[i + 1][0])
                left = [b for b in sub_boxes if b.x1 <= cut_coord]
                right = [b for b in sub_boxes if b.x0 >= cut_coord]
                if left and right and len(left) + len(right) == len(sub_boxes):
                    return _base_xy_cut(left) + _base_xy_cut(right)

        return sorted(sub_boxes, key=lambda b: (b.y0, b.x0))

    # Standard order: Headers -> Main Body narrative -> Side Margins -> Footnotes -> Footer
    sorted_headers = sorted(headers, key=lambda b: (b.y0, b.x0))
    sorted_body = _base_xy_cut(body)
    sorted_margins = sorted(margins, key=lambda b: (b.y0, b.x0))
    sorted_footnotes = sorted(footnotes, key=lambda b: (b.y0, b.x0))
    sorted_footers = sorted(footers, key=lambda b: (b.y0, b.x0))

    return sorted_headers + sorted_body + sorted_margins + sorted_footnotes + sorted_footers


def challenge_1() -> None:
    print("\n--- Challenge 1: Layout-Aware Reading Order with Footnote Deferral ---")
    doc_blocks = [
        DocumentBlock(50, 30, 750, 70, "Executive Research Summary", "header"),
        # Multi-column body text
        DocumentBlock(50, 120, 360, 200, "Column 1: Deep learning models have rapidly expanded.", "body"),
        DocumentBlock(50, 220, 360, 300, "Column 1 (continued): Multimodal architectures bridge vision.", "body"),
        DocumentBlock(400, 120, 710, 200, "Column 2: Parameter efficiency remains critical in deployment.", "body"),
        DocumentBlock(400, 220, 710, 300, "Column 2 (continued): Token budgets must be optimized.", "body"),
        # Marginal note (e.g. reviewer callout on the right side)
        DocumentBlock(730, 150, 790, 250, "[Note: Verify citation 12]", "margin_note"),
        # Bottom footnote referencing citation
        DocumentBlock(50, 850, 750, 890, "* 1. Radford et al., OpenAI technical report, 2021.", "footnote"),
        DocumentBlock(50, 920, 750, 950, "Page 1 of 12 - Acme Publishing", "footer"),
    ]

    ordered = xy_cut_with_semantic_deferral(doc_blocks)
    ordered_types = [b.semantic_type for b in ordered]

    print("Extracted Reading Flow:")
    for idx, b in enumerate(ordered):
        print(f"  [{idx+1}] ({b.semantic_type}) {b.text[:40]}...")

    # Assertions:
    # 1. Header is read first
    learnkit.check(ordered[0].semantic_type == "header", "Header is visited first")
    # 2. Body narrative is visited before footnotes or margins
    last_body_idx = max(i for i, t in enumerate(ordered_types) if t == "body")
    first_footnote_idx = min(i for i, t in enumerate(ordered_types) if t == "footnote")
    learnkit.check(last_body_idx < first_footnote_idx, "Main body narrative is read completely before footnotes")
    # 3. Footer is visited last
    learnkit.check(ordered[-1].semantic_type == "footer", "Footer is visited last")
    print("✅ Challenge 1 passed: Reading order with footnote deferral verified.")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Dynamic Aspect-Ratio Preserving Tiling Grid Optimizer
# ---------------------------------------------------------------------------------------------------------------------
def optimize_tiling_grid(
    img_w: int,
    img_h: int,
    max_tiles: int = 14,
    base_tile_size: int = 768,
) -> tuple[int, int, float]:
    """Find the optimal integer grid (n_w, n_h) minimizing aspect ratio distortion.

    Subject to:
        1 <= n_w * n_h <= max_tiles
    Metric:
        distortion = abs( (n_w / n_h) - (img_w / img_h) ) / (img_w / img_h)

    Returns:
        Tuple of (optimal n_w, optimal n_h, minimum distortion ratio).
    """
    aspect_ratio_target = img_w / float(img_h)

    best_grid = (1, 1)
    min_distortion = float("inf")

    # Search all valid grid configurations (n_w, n_h) such that n_w * n_h <= max_tiles
    for n_w in range(1, max_tiles + 1):
        for n_h in range(1, max_tiles + 1):
            if n_w * n_h > max_tiles:
                continue
            grid_aspect = n_w / float(n_h)
            distortion = abs(grid_aspect - aspect_ratio_target) / aspect_ratio_target
            # Prefer configurations with lower distortion; break ties with more tiles for resolution
            if distortion < min_distortion or (abs(distortion - min_distortion) < 1e-4 and (n_w * n_h) > (best_grid[0] * best_grid[1])):
                min_distortion = distortion
                best_grid = (n_w, n_h)

    return best_grid[0], best_grid[1], min_distortion


def challenge_2() -> None:
    print("\n--- Challenge 2: Dynamic Aspect-Ratio Preserving Tiling Grid Optimizer ---")

    test_cases = [
        # (width, height, max_tiles, expected_nw_greater_than_nh)
        ("Standard Document (8.5x11)", 2550, 3300, 14, False),  # Tall
        ("Panoramic Banner (10:1)", 3000, 300, 14, True),  # Extremely wide
        ("Long Mobile Receipt (1:10)", 400, 4000, 14, False),  # Extremely tall
        ("Square Chart (1:1)", 1024, 1024, 4, None),  # Square
    ]

    for name, w, h, max_t, expect_wide in test_cases:
        nw, nh, dist = optimize_tiling_grid(w, h, max_tiles=max_t)
        total_tiles = nw * nh
        print(f"{name:28s} ({w}x{h}) -> Grid ({nw}, {nh}) = {total_tiles} tiles (Distortion: {dist:.1%})")

        learnkit.check(total_tiles <= max_t, f"Tiles {total_tiles} <= max_tiles {max_t}")
        if expect_wide is True:
            learnkit.check(nw > nh, f"Wide image correctly yielded n_w ({nw}) > n_h ({nh})")
        elif expect_wide is False:
            learnkit.check(nh > nw, f"Tall image correctly yielded n_h ({nh}) > n_w ({nw})")
        elif expect_wide is None:
            learnkit.check(nw == nh, f"Square image correctly yielded n_w ({nw}) == n_h ({nh})")

    print("✅ Challenge 2 passed: Dynamic Tiling Grid Optimizer verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("\n✅ All Folder 20 Notebook 03 challenge solutions passed successfully!")
