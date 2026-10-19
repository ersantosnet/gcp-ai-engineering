"""Folder 20 · Notebook 04 — Reference solutions to the two challenges.

Run from `learning/`:
    uv run python 20-multimodal-ai/challenges/solutions/04_solutions.py

- Challenge 1: Dynamic Time Warping (DTW) on Log-Mel Spectrograms for variable-speed speech alignment.
- Challenge 2: SpecAugment frequency and time masking data augmentation for robust acoustic modeling.
"""

from __future__ import annotations

import math

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# Challenge 1: Dynamic Time Warping (DTW) on Log-Mel Spectrograms
# =====================================================================
def compute_dtw_distance(
    spec1: np.ndarray,
    spec2: np.ndarray,
) -> tuple[float, list[tuple[int, int]]]:
    """Compute Dynamic Time Warping (DTW) distance and optimal warping path between two spectrograms.

    Args:
        spec1: Spectrogram of shape (T1, F)
        spec2: Spectrogram of shape (T2, F)

    Returns:
        (normalized_dtw_cost, warping_path)
    """
    T1, F1 = spec1.shape
    T2, F2 = spec2.shape
    assert F1 == F2, f"Frequency bins must match: {F1} != {F2}"

    # Pairwise frame Euclidean distance matrix: (T1, T2)
    dist_matrix = np.zeros((T1, T2), dtype=np.float32)
    for i in range(T1):
        diff = spec2 - spec1[i]
        dist_matrix[i] = np.linalg.norm(diff, axis=-1)

    # Accumulated cost matrix
    cost_matrix = np.full((T1, T2), fill_value=np.inf, dtype=np.float32)
    cost_matrix[0, 0] = dist_matrix[0, 0]

    for i in range(T1):
        for j in range(T2):
            if i == 0 and j == 0:
                continue
            prev_costs = []
            if i > 0:
                prev_costs.append(cost_matrix[i - 1, j])
            if j > 0:
                prev_costs.append(cost_matrix[i, j - 1])
            if i > 0 and j > 0:
                prev_costs.append(cost_matrix[i - 1, j - 1])
            cost_matrix[i, j] = dist_matrix[i, j] + min(prev_costs)

    # Backtrack to find optimal warping path
    path: list[tuple[int, int]] = []
    curr_i, curr_j = T1 - 1, T2 - 1
    path.append((curr_i, curr_j))

    while curr_i > 0 or curr_j > 0:
        candidates = []
        if curr_i > 0 and curr_j > 0:
            candidates.append((cost_matrix[curr_i - 1, curr_j - 1], curr_i - 1, curr_j - 1))
        if curr_i > 0:
            candidates.append((cost_matrix[curr_i - 1, curr_j], curr_i - 1, curr_j))
        if curr_j > 0:
            candidates.append((cost_matrix[curr_i, curr_j - 1], curr_i, curr_j - 1))

        candidates.sort(key=lambda x: x[0])
        _, curr_i, curr_j = candidates[0]
        path.append((curr_i, curr_j))

    path.reverse()
    normalized_cost = float(cost_matrix[-1, -1] / len(path))
    return normalized_cost, path


# =====================================================================
# Challenge 2: SpecAugment Frequency and Time Masking
# =====================================================================
def apply_spec_augment(
    spectrogram: np.ndarray,
    freq_mask_param: int = 12,
    time_mask_param: int = 15,
    num_freq_masks: int = 2,
    num_time_masks: int = 2,
    mask_value: float = -10.0,
    seed: int = 42,
) -> np.ndarray:
    """Apply Google Brain SpecAugment masking directly to an acoustic spectrogram.

    Zeroes out rectangular bands in both frequency (horizontal) and time (vertical)
    dimensions to prevent acoustic models from overfitting to narrow formants or accents.
    """
    augmented = spectrogram.copy()
    T, F = augmented.shape
    local_rng = np.random.default_rng(seed)

    # 1. Frequency Masking
    for _ in range(num_freq_masks):
        f_width = int(local_rng.integers(1, min(freq_mask_param, F)))
        f_start = int(local_rng.integers(0, F - f_width))
        augmented[:, f_start : f_start + f_width] = mask_value

    # 2. Time Masking
    for _ in range(num_time_masks):
        t_width = int(local_rng.integers(1, min(time_mask_param, T)))
        t_start = int(local_rng.integers(0, T - t_width))
        augmented[t_start : t_start + t_width, :] = mask_value

    return augmented


# =====================================================================
# Verification and Demonstration Runner
# =====================================================================
def main() -> None:
    print("=== Folder 20 · Notebook 04 Challenge Solutions ===")

    # Test Challenge 1: DTW between two simulated speed variants of the same utterance
    # Utterance 1: 30 frames, Utterance 2: 45 frames (spoken slower)
    T1, T2, N_MELS = 30, 45, 80
    time1 = np.linspace(0, 1, T1)[:, np.newaxis]
    time2 = np.linspace(0, 1, T2)[:, np.newaxis]
    mel_channels = np.linspace(0, 1, N_MELS)[np.newaxis, :]

    # Same formant trajectory stretched over time
    spec1 = np.sin(2.0 * math.pi * time1 @ mel_channels * 4.0).astype(np.float32)
    spec2 = (np.sin(2.0 * math.pi * time2 @ mel_channels * 4.0) + 0.05 * np.random.randn(T2, N_MELS)).astype(np.float32)

    cost, path = compute_dtw_distance(spec1, spec2)
    print(f"✅ Challenge 1 (DTW): Normalized Distance = {cost:.4f} across {len(path)} alignment steps")
    assert path[0] == (0, 0)
    assert path[-1] == (T1 - 1, T2 - 1)
    assert cost < 1.0, f"DTW cost between identical trajectories should be small, got {cost}"

    # Test Challenge 2: SpecAugment masking
    augmented_spec = apply_spec_augment(spec1, freq_mask_param=10, time_mask_param=8, mask_value=0.0)
    masked_pixels = np.sum(augmented_spec == 0.0)
    total_pixels = spec1.size
    mask_fraction = masked_pixels / total_pixels

    print(f"✅ Challenge 2 (SpecAugment): Masked {masked_pixels}/{total_pixels} elements ({mask_fraction*100:.1f}%)")
    assert mask_fraction > 0.05, "SpecAugment should mask at least 5% of spectrogram area"
    assert augmented_spec.shape == spec1.shape, "SpecAugment must preserve spectrogram dimensions"

    print("✅ All Notebook 04 Challenge solutions verified successfully!")


if __name__ == "__main__":
    main()
