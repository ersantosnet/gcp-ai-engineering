"""Folder 05 · Notebook 06 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/06_solutions.py

- Challenge 1 — Deterministic Checkpoint/Resume & TensorBoard Scalar Verification:
  Trains a compact CNN on CPU with deterministic algorithms enabled; saves weights via safetensors and
  optimizer/scheduler/RNG state via torch.save; verifies that resuming at step 10 reproduces the next
  20 uninterrupted batch losses within atol=1e-6 (weights_only=True); validates TensorBoard event logs.
- Challenge 2 — Production ONNX Export with Dynamic Shapes vs ONNX Runtime:
  Demonstrates that fixed-batch ONNX exports reject batch-size-8 requests in ONNX Runtime;
  exports with dynamic batch dimension via torch.onnx.export(..., dynamo=True, dynamic_shapes=...);
  verifies numerical logit parity against PyTorch within atol=1e-4 across batch sizes 1, 8, and 32.
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import os
import shutil
import matplotlib

matplotlib.use("Agg")
import numpy as np
import onnxruntime as ort
import safetensors.torch
import torch
import torch.nn as nn
import torch.nn.functional as F
from tensorboard.backend.event_processing.event_accumulator import EventAccumulator
from torch.utils.tensorboard import SummaryWriter


class CompactVisionCNN(nn.Module):
    """Compact CNN for Fashion-MNIST classification and ONNX deployment."""

    def __init__(self, in_channels: int = 1, num_classes: int = 10):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channels, 8, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(8, 16, kernel_size=3, padding=1)
        self.pool = nn.AdaptiveAvgPool2d((4, 4))
        self.fc = nn.Linear(16 * 4 * 4, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = F.relu(self.conv1(x))
        h = F.relu(self.conv2(h))
        h = self.pool(h)
        h = torch.flatten(h, 1)
        return self.fc(h)


def challenge_1() -> None:
    """Verify deterministic checkpoint/resume parity and TensorBoard EventAccumulator logging."""
    print("=== Challenge 1: Deterministic Checkpoint/Resume & TensorBoard Logging ===")
    learnkit.seed_everything(42, deterministic=True)
    torch.use_deterministic_algorithms(True)

    n_total_steps = 30
    checkpoint_step = 10
    batch_size = 16

    # Fixed synthetic batches for deterministic sequence replay
    rng = np.random.default_rng(42)
    batches_x = [
        torch.tensor(rng.normal(0, 1, size=(batch_size, 1, 28, 28)).astype(np.float32))
        for _ in range(n_total_steps)
    ]
    batches_y = [
        torch.tensor(rng.integers(0, 10, size=(batch_size,)).astype(np.int64))
        for _ in range(n_total_steps)
    ]

    log_dir = str(learnkit.artifact_path("05", "runs", "checkpoint_run"))
    shutil.rmtree(log_dir, ignore_errors=True)
    os.makedirs(log_dir, exist_ok=True)
    writer = SummaryWriter(log_dir=log_dir)

    model = CompactVisionCNN()
    optimizer = torch.optim.Adam(model.parameters(), lr=1e-3)
    scheduler = torch.optim.lr_scheduler.StepLR(optimizer, step_size=10, gamma=0.5)

    weights_ckpt_path = learnkit.artifact_path("05", "cnn_weights_step10.safetensors")
    extra_ckpt_path = learnkit.artifact_path("05", "cnn_extra_step10.pt")

    # Step 1: Train first 10 steps
    for step in range(checkpoint_step):
        optimizer.zero_grad()
        logits = model(batches_x[step])
        loss = F.cross_entropy(logits, batches_y[step])
        loss.backward()
        optimizer.step()
        scheduler.step()
        writer.add_scalar("loss/train", loss.item(), step)

    # Save checkpoint at step 10
    safetensors.torch.save_file(model.state_dict(), weights_ckpt_path)
    torch.save(
        {
            "optimizer": optimizer.state_dict(),
            "scheduler": scheduler.state_dict(),
            "torch_rng": torch.get_rng_state(),
        },
        extra_ckpt_path,
    )

    # Step 2: Uninterrupted continuation for steps 10..29
    uninterrupted_losses = []
    for step in range(checkpoint_step, n_total_steps):
        optimizer.zero_grad()
        logits = model(batches_x[step])
        loss = F.cross_entropy(logits, batches_y[step])
        loss.backward()
        optimizer.step()
        scheduler.step()
        writer.add_scalar("loss/train", loss.item(), step)
        uninterrupted_losses.append(loss.item())

    writer.flush()
    writer.close()

    # Step 3: Resumed training in a fresh model from checkpoint_step
    resumed_model = CompactVisionCNN()
    resumed_model.load_state_dict(safetensors.torch.load_file(weights_ckpt_path))

    resumed_opt = torch.optim.Adam(resumed_model.parameters(), lr=1e-3)
    resumed_sched = torch.optim.lr_scheduler.StepLR(resumed_opt, step_size=10, gamma=0.5)

    extra_state = torch.load(extra_ckpt_path, weights_only=True)
    resumed_opt.load_state_dict(extra_state["optimizer"])
    resumed_sched.load_state_dict(extra_state["scheduler"])
    torch.set_rng_state(extra_state["torch_rng"])

    resumed_losses = []
    for step in range(checkpoint_step, n_total_steps):
        resumed_opt.zero_grad()
        logits = resumed_model(batches_x[step])
        loss = F.cross_entropy(logits, batches_y[step])
        loss.backward()
        resumed_opt.step()
        resumed_sched.step()
        resumed_losses.append(loss.item())

    # Verify that all 20 post-resume batch losses match within 1e-6
    max_discrepancy = max(
        abs(u - r) for u, r in zip(uninterrupted_losses, resumed_losses, strict=True)
    )
    print(f"  Max loss discrepancy across 20 post-resume steps: {max_discrepancy:.2e}")
    learnkit.assert_close(
        np.array(resumed_losses),
        np.array(uninterrupted_losses),
        atol=1e-6,
        name="Resumed run reproduces uninterrupted batch losses within 1e-6",
    )

    # Step 4: Verify TensorBoard scalar logs with EventAccumulator
    event_acc = EventAccumulator(log_dir).Reload()
    scalar_events = event_acc.Scalars("loss/train")
    print(f"  TensorBoard logged scalars count: {len(scalar_events)}")
    learnkit.check(
        len(scalar_events) == n_total_steps,
        f"TensorBoard EventAccumulator verified all {n_total_steps} loss steps",
    )
    print("  -> Deterministic checkpoint/resume and TensorBoard verification passed.")


def challenge_2() -> None:
    """Verify production ONNX export with dynamic shapes, batch-8 rejection on fixed, and ORT parity."""
    print("=== Challenge 2: Production ONNX Export & ONNX Runtime Parity ===")
    learnkit.seed_everything(42, deterministic=True)

    model = CompactVisionCNN()
    model.eval()

    # 1. Fixed-Shape Export (Batch Size = 1)
    fixed_onnx_path = str(learnkit.artifact_path("05", "model_fixed_bs1.onnx"))
    dummy_fixed = (torch.randn(1, 1, 28, 28),)
    torch.onnx.export(model, dummy_fixed, fixed_onnx_path, dynamo=True)

    sess_fixed = ort.InferenceSession(fixed_onnx_path, providers=["CPUExecutionProvider"])
    in_name_fixed = sess_fixed.get_inputs()[0].name

    # Running batch size 8 on fixed export must fail
    with learnkit.expect_failure(Exception, match="invalid dimensions|INVALID_ARGUMENT"):
        test_batch8 = np.random.randn(8, 1, 28, 28).astype(np.float32)
        sess_fixed.run(None, {in_name_fixed: test_batch8})
    print("  Fixed export correctly raised invalid dimensions exception for batch size 8.")

    # 2. Dynamic-Batch Export
    dynamic_onnx_path = str(learnkit.artifact_path("05", "model_dynamic.onnx"))
    batch_dim = torch.export.Dim("batch", min=1, max=1024)
    dummy_dynamic = (torch.randn(2, 1, 28, 28),)
    torch.onnx.export(
        model,
        dummy_dynamic,
        dynamic_onnx_path,
        dynamo=True,
        dynamic_shapes={"x": {0: batch_dim}},
    )

    sess_dyn = ort.InferenceSession(dynamic_onnx_path, providers=["CPUExecutionProvider"])
    in_name_dyn = sess_dyn.get_inputs()[0].name
    print(f"  Dynamic ONNX input name: {in_name_dyn}, shape: {sess_dyn.get_inputs()[0].shape}")

    # 3. Numerical Parity Check Across Batch Sizes 1, 8, 32
    test_batch_sizes = [1, 8, 32]
    for bs in test_batch_sizes:
        x_np = np.random.randn(bs, 1, 28, 28).astype(np.float32)
        ort_logits = sess_dyn.run(None, {in_name_dyn: x_np})[0]

        with torch.no_grad():
            pt_logits = model(torch.tensor(x_np)).numpy()

        max_err = np.abs(ort_logits - pt_logits).max()
        print(f"  Batch size {bs:>2} parity max error: {max_err:.2e}")
        learnkit.assert_close(
            ort_logits,
            pt_logits,
            atol=1e-4,
            name=f"ONNX Runtime vs PyTorch parity at batch size {bs}",
        )

    print("  -> Dynamic ONNX export and ONNX Runtime parity verified across all batch sizes.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 06_solutions.py passed all tests")
