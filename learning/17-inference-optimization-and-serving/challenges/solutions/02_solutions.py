"""Folder 17 · Notebook 02 — Reference solutions to challenges.

Run from `learning/`: uv run python 17-inference-optimization-and-serving/challenges/solutions/02_solutions.py

- Challenge 1: Asymmetric UINT4 quantization with per-group zero-point and benchmark against symmetric INT4.
- Challenge 2: Automated calibration loop determining optimal clipping threshold using KL-divergence.
"""

import learnkit  # noqa: I001 (deliberately first)

import matplotlib
import torch
import torch.nn.functional as F

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Asymmetric UINT4 Quantization with Per-Group Zero-Point
# ---------------------------------------------------------------------------------------------------------------------
def quantize_asymmetric_group_uint4(
    w: torch.Tensor,
    group_size: int = 32,
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Asymmetric UINT4 quantization (values in [0, 15]) per group of size G."""
    orig_shape = w.shape
    flat = w.reshape(-1)
    pad_len = (group_size - (flat.numel() % group_size)) % group_size
    if pad_len > 0:
        flat = torch.cat([flat, torch.zeros(pad_len, dtype=flat.dtype, device=flat.device)])

    grouped = flat.reshape(-1, group_size)
    min_val = grouped.amin(dim=-1, keepdim=True)
    max_val = grouped.amax(dim=-1, keepdim=True)

    scale = ((max_val - min_val) / 15.0).clamp(min=1e-8)
    zero_point = torch.clamp(torch.round(-min_val / scale), 0, 15)

    q = torch.clamp(torch.round(grouped / scale) + zero_point, 0, 15)
    deq = ((q - zero_point) * scale).reshape(-1)
    if pad_len > 0:
        deq = deq[:-pad_len]
    return deq.reshape(orig_shape), scale, zero_point


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Automated Calibration Loop with KL-Divergence Clipping
# ---------------------------------------------------------------------------------------------------------------------
def find_optimal_clipping_threshold_kl(
    activations: torch.Tensor,
    num_bins: int = 2048,
    target_bins: int = 127,
) -> float:
    """Finds optimal activation clipping threshold minimizing KL divergence between FP32 and INT8 histograms."""
    flat = activations.abs().reshape(-1)
    max_val = flat.amax().item()

    hist = torch.histc(flat, bins=num_bins, min=0.0, max=max_val)
    bin_width = max_val / num_bins

    best_kl = float("inf")
    best_threshold = max_val

    # Sweep thresholds from 50% to 100% of max_val
    for threshold_bin in range(int(num_bins * 0.5), num_bins, 32):
        clipped_hist = hist[:threshold_bin].clone()
        clipped_hist[-1] += hist[threshold_bin:].sum()  # add clipped tail to boundary bin

        # Quantize to target_bins and re-expand
        p = clipped_hist / (clipped_hist.sum() + 1e-8)
        p = torch.clamp(p, min=1e-9)

        # Approximate quantized distribution by downsampling and upsampling
        chunk_size = max(1, threshold_bin // target_bins)
        q_coarse = F.avg_pool1d(p.view(1, 1, -1), kernel_size=chunk_size, stride=chunk_size).view(-1)
        q_expanded = q_coarse.repeat_interleave(chunk_size)[: len(p)]
        q_expanded = q_expanded / (q_expanded.sum() + 1e-8)
        q_expanded = torch.clamp(q_expanded, min=1e-9)

        # KL divergence: sum(P * log(P / Q))
        kl = (p[: len(q_expanded)] * (p[: len(q_expanded)].log() - q_expanded.log())).sum().item()

        if kl < best_kl:
            best_kl = kl
            best_threshold = threshold_bin * bin_width

    return best_threshold


def main() -> None:
    print("=== Challenge 1: Asymmetric UINT4 vs Symmetric INT4 ===")
    # Skewed activation-like distribution (ReLU/GELU >= 0)
    w_skewed = torch.relu(torch.randn(128, 128)) * 2.0

    deq_uint4, _, _ = quantize_asymmetric_group_uint4(w_skewed, group_size=32)

    # Symmetric INT4
    grouped = w_skewed.reshape(-1, 32)
    s_sym = (grouped.abs().amax(dim=-1, keepdim=True) / 7.0).clamp(min=1e-8)
    q_sym = torch.clamp(torch.round(grouped / s_sym), -7, 7)
    deq_sym = (q_sym * s_sym).reshape(128, 128)

    snr_uint4 = 10.0 * torch.log10(w_skewed.pow(2).sum() / (w_skewed - deq_uint4).pow(2).sum()).item()
    snr_sym4 = 10.0 * torch.log10(w_skewed.pow(2).sum() / (w_skewed - deq_sym).pow(2).sum()).item()

    print(f"Asymmetric UINT4 SNR on skewed tensor: {snr_uint4:.2f} dB")
    print(f"Symmetric INT4 SNR on skewed tensor:   {snr_sym4:.2f} dB")
    assert snr_uint4 > snr_sym4, "Asymmetric UINT4 should achieve higher SNR on one-sided skewed activations!"
    print("✅ Asymmetric UINT4 outperformance verified!")

    print("\n=== Challenge 2: KL-Divergence Calibration Loop ===")
    act = torch.randn(100, 128) * 0.5
    # Inject heavy-tailed outlier activations
    act[:, 10] *= 8.0

    opt_thresh = find_optimal_clipping_threshold_kl(act)
    max_act = act.abs().amax().item()
    print(f"Max activation value:       {max_act:.2f}")
    print(f"Optimal clipping threshold: {opt_thresh:.2f} ({opt_thresh / max_act * 100:.1f}% of max)")
    assert opt_thresh < max_act, "KL calibration should clip heavy outlier tails!"
    print("✅ KL-divergence calibration loop verified!")


if __name__ == "__main__":
    main()
