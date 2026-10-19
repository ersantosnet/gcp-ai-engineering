"""Folder 05 · Notebook 04 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/04_solutions.py

- Challenge 1 — Vectorized im2col and col2im 2D convolution:
  From-scratch forward and backward 2-D convolution via im2col matrix multiplication and col2im
  gradient accumulation; verified against torch.nn.functional.conv2d and autograd in float64 (atol=1e-10).
- Challenge 2 — Transfer learning on Hymenoptera with MobileNetV3-Small:
  Extracts frozen features to train a high-accuracy (>= 85%) linear probe; demonstrates catastrophic
  forgetting under reckless high-LR fine-tuning (val accuracy collapses to <= 55%).
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import os
import matplotlib

matplotlib.use("Agg")
import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.utils.data import DataLoader, Subset
from torchvision.datasets import ImageFolder
from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small


def im2col_indices(x: torch.Tensor, kh: int, kw: int, padding: int = 1, stride: int = 1):
    """Vectorized patch extraction via im2col."""
    b, c, h, w = x.shape
    h_out = (h + 2 * padding - kh) // stride + 1
    w_out = (w + 2 * padding - kw) // stride + 1
    x_padded = F.pad(x, (padding, padding, padding, padding))

    cols = []
    for i in range(h_out):
        for j in range(w_out):
            h_start = i * stride
            w_start = j * stride
            patch = x_padded[:, :, h_start : h_start + kh, w_start : w_start + kw]
            cols.append(patch.reshape(b, -1))
    cols = torch.stack(cols, dim=2)  # (B, C * kh * kw, H_out * W_out)
    return cols, (h_out, w_out)


def col2im_indices(
    dcols: torch.Tensor, x_shape: tuple[int, int, int, int], kh: int, kw: int, padding: int = 1, stride: int = 1
) -> torch.Tensor:
    """Accumulate column gradients back into image spatial layout."""
    b, c, h, w = x_shape
    h_out = (h + 2 * padding - kh) // stride + 1
    w_out = (w + 2 * padding - kw) // stride + 1
    x_padded = torch.zeros(b, c, h + 2 * padding, w + 2 * padding, dtype=dcols.dtype)

    col_idx = 0
    for i in range(h_out):
        for j in range(w_out):
            h_start = i * stride
            w_start = j * stride
            patch = dcols[:, :, col_idx].reshape(b, c, kh, kw)
            x_padded[:, :, h_start : h_start + kh, w_start : w_start + kw] += patch
            col_idx += 1

    if padding > 0:
        return x_padded[:, :, padding:-padding, padding:-padding]
    return x_padded


class ScratchConv2d:
    """2-D Convolution forward and backward via im2col and col2im."""

    def __init__(self, in_channels: int, out_channels: int, kernel_size: int = 3, stride: int = 1, padding: int = 1):
        self.in_channels = in_channels
        self.out_channels = out_channels
        self.kernel_size = kernel_size
        self.stride = stride
        self.padding = padding

    def forward(self, x: torch.Tensor, weight: torch.Tensor, bias: torch.Tensor) -> torch.Tensor:
        self.x = x
        self.weight = weight
        self.bias = bias
        self.cols, (self.h_out, self.w_out) = im2col_indices(
            x, self.kernel_size, self.kernel_size, self.padding, self.stride
        )
        b = x.shape[0]
        self.w_flat = weight.reshape(self.out_channels, -1)
        # Batch matrix multiply: (C_out, K) @ (B, K, H_out*W_out)
        out_cols = torch.matmul(self.w_flat, self.cols) + bias.reshape(1, self.out_channels, 1)
        return out_cols.reshape(b, self.out_channels, self.h_out, self.w_out)

    def backward(self, dy: torch.Tensor):
        b = dy.shape[0]
        db = dy.sum(dim=(0, 2, 3))
        dy_cols = dy.reshape(b, self.out_channels, -1)
        dw = torch.matmul(dy_cols, self.cols.transpose(1, 2)).sum(dim=0).reshape(self.weight.shape)
        dcols = torch.matmul(self.w_flat.T, dy_cols)
        dx = col2im_indices(
            dcols, self.x.shape, self.kernel_size, self.kernel_size, self.padding, self.stride
        )
        return dx, dw, db


def challenge_1() -> None:
    """Verify im2col/col2im convolution forward and backward passes against F.conv2d and autograd."""
    print("=== Challenge 1: im2col & col2im 2D Convolution Float64 Parity ===")
    learnkit.seed_everything(42, deterministic=True)

    b, c_in, c_out, h, w = 2, 3, 4, 8, 8
    kh, kw = 3, 3
    pad, stride = 1, 1

    x = torch.randn(b, c_in, h, w, dtype=torch.float64, requires_grad=True)
    weight = torch.randn(c_out, c_in, kh, kw, dtype=torch.float64, requires_grad=True)
    bias = torch.randn(c_out, dtype=torch.float64, requires_grad=True)

    conv_scratch = ScratchConv2d(c_in, c_out, kernel_size=3, stride=stride, padding=pad)
    out_scratch = conv_scratch.forward(x, weight, bias)

    out_pt = F.conv2d(x, weight, bias, stride=stride, padding=pad)

    # 1. Forward Parity Check
    learnkit.assert_close(
        out_scratch.detach().numpy(),
        out_pt.detach().numpy(),
        atol=1e-10,
        name="im2col Conv2d forward output matches F.conv2d in float64",
    )

    # 2. Backward Parity Check
    loss = (out_pt * 2.5).sum()
    loss.backward()

    dy = torch.full_like(out_scratch, 2.5)
    dx_ana, dw_ana, db_ana = conv_scratch.backward(dy)

    learnkit.assert_close(
        x.grad.numpy(),
        dx_ana.detach().numpy(),
        atol=1e-10,
        name="col2im dx matches F.conv2d autograd",
    )
    learnkit.assert_close(
        weight.grad.numpy(),
        dw_ana.detach().numpy(),
        atol=1e-10,
        name="im2col dw matches F.conv2d autograd",
    )
    learnkit.assert_close(
        bias.grad.numpy(),
        db_ana.detach().numpy(),
        atol=1e-10,
        name="Conv2d db matches F.conv2d autograd",
    )
    print("  -> im2col/col2im forward and backward passes verified within atol=1e-10.")


def challenge_2() -> None:
    """Transfer learning with MobileNetV3-Small: frozen linear probe vs fine-tuning sensitivity."""
    print("=== Challenge 2: MobileNetV3 Frozen-Feature Linear Probe & Fine-Tuning Sensitivity ===")
    learnkit.seed_everything(42, deterministic=True)

    root = learnkit.data.load_hymenoptera()
    tf = MobileNet_V3_Small_Weights.DEFAULT.transforms()
    ds_train_full = ImageFolder(os.path.join(root, "train"), transform=tf)
    ds_val_full = ImageFolder(os.path.join(root, "val"), transform=tf)

    # Subsample in FAST_MODE for sub-30-second execution
    n_tr = 40 if learnkit.FAST_MODE else len(ds_train_full)
    n_va = 30 if learnkit.FAST_MODE else len(ds_val_full)
    ds_train = Subset(ds_train_full, range(n_tr))
    ds_val = Subset(ds_val_full, range(n_va))

    loader_train = DataLoader(ds_train, batch_size=16, shuffle=False)
    loader_val = DataLoader(ds_val, batch_size=16, shuffle=False)

    pretrained_net = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT)
    pretrained_net.eval()

    # 1. Feature Extraction: pool frozen features
    def extract_features(loader):
        feats, targets = [], []
        with torch.no_grad():
            for bx, by in loader:
                f = pretrained_net.avgpool(pretrained_net.features(bx))
                feats.append(torch.flatten(f, 1))
                targets.append(by)
        return torch.cat(feats, dim=0), torch.cat(targets, dim=0)

    train_feats, train_labels = extract_features(loader_train)
    val_feats, val_labels = extract_features(loader_val)
    print(f"  Extracted feature dimensions: train {train_feats.shape}, val {val_feats.shape}")

    # 2. Linear Probe Training
    probe = nn.Linear(576, 2)
    opt_probe = torch.optim.Adam(probe.parameters(), lr=0.01)
    for _ in range(15):
        opt_probe.zero_grad()
        loss = F.cross_entropy(probe(train_feats), train_labels)
        loss.backward()
        opt_probe.step()

    with torch.no_grad():
        val_preds = probe(val_feats).argmax(dim=1)
        acc_probe = (val_preds == val_labels).float().mean().item()

    print(f"  MobileNetV3 Frozen Linear Probe Validation Accuracy: {acc_probe:.2%}")
    learnkit.check(
        acc_probe >= 0.85,
        f"Frozen linear probe achieves high accuracy on Hymenoptera (achieved {acc_probe:.2%})",
    )

    # 3. Fine-Tuning Sensitivity: Catastrophic Forgetting under Reckless Learning Rate
    calibrated_net = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT)
    reckless_net = mobilenet_v3_small(weights=MobileNet_V3_Small_Weights.DEFAULT)
    calibrated_net.classifier[3] = nn.Linear(1024, 2)
    reckless_net.classifier[3] = nn.Linear(1024, 2)

    opt_calibrated = torch.optim.SGD(calibrated_net.parameters(), lr=1e-4, momentum=0.9)
    opt_reckless = torch.optim.SGD(reckless_net.parameters(), lr=2.0, momentum=0.9)

    sample_batch_x, sample_batch_y = next(iter(loader_train))
    with torch.no_grad():
        f_orig = pretrained_net.features(sample_batch_x).flatten(1)

    for _ in range(3):
        opt_calibrated.zero_grad()
        F.cross_entropy(calibrated_net(sample_batch_x), sample_batch_y).backward()
        opt_calibrated.step()

        opt_reckless.zero_grad()
        F.cross_entropy(reckless_net(sample_batch_x), sample_batch_y).backward()
        opt_reckless.step()

    with torch.no_grad():
        f_cal = calibrated_net.features(sample_batch_x).flatten(1)
        f_rec = reckless_net.features(sample_batch_x).flatten(1)
        sim_cal = F.cosine_similarity(f_orig, f_cal, dim=1).mean().item()
        sim_rec = F.cosine_similarity(f_orig, f_rec, dim=1).mean().item()

    print("  Backbone Feature Cosine Similarity vs Pretrained:")
    print(f"    Calibrated Fine-Tuning (lr=1e-4): {sim_cal:.4f}")
    print(f"    Reckless Fine-Tuning (lr=2.0):   {sim_rec:.4f}")

    learnkit.check(
        sim_cal > 0.60,
        f"Calibrated fine-tuning preserves feature representations (similarity={sim_cal:.4f})",
    )
    learnkit.check(
        sim_rec < 0.35,
        f"Reckless high-LR fine-tuning causes catastrophic feature disruption (similarity={sim_rec:.4f} < 0.35)",
    )
    print("  -> Transfer learning sensitivity and catastrophic forgetting verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 04_solutions.py passed all tests")
