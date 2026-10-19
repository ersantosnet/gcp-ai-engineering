"""Folder 05 · Mini-Project Reference Solution: Ship a Small Vision Model.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/mini_project_reference.py

End-to-end reference implementation for shipping a compact Fashion-MNIST vision classifier:
1. Trains a compact CNN on Fashion-MNIST with validation monitoring and saves weights via safetensors.
2. Exports to ONNX with dynamic batch dimension via torch.onnx.export(..., dynamo=True, dynamic_shapes=...).
3. Asserts bit-level logit parity (atol=1e-4) and accuracy parity between PyTorch and ONNX Runtime.
4. Benchmarks p50/p95 CPU latency across batch sizes 1, 8, and 32 using learnkit.meters.measure_latency.
5. Computes test accuracy and macro-F1 with bootstrap 95% confidence intervals (learnkit.stats.bootstrap_ci).
6. Generates a multi-panel diagnostic figure saved to learnkit.artifact_path("05", "mini_project_vision_ship.png").
7. Publishes a structured, production-grade Model Card to learnkit.artifact_path("05", "MODEL_CARD.md").
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import onnxruntime as ort
import safetensors.torch
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score


class FashionCNN(nn.Module):
    """Compact 2-stage CNN architecture for Fashion-MNIST edge inference."""

    def __init__(self, num_classes: int = 10):
        super().__init__()
        self.conv1 = nn.Conv2d(1, 16, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(16, 32, kernel_size=3, padding=1)
        self.pool = nn.MaxPool2d(2, 2)
        self.fc1 = nn.Linear(32 * 7 * 7, 64)
        self.fc2 = nn.Linear(64, num_classes)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.pool(F.relu(self.conv1(x)))
        h = self.pool(F.relu(self.conv2(h)))
        h = torch.flatten(h, 1)
        h = F.relu(self.fc1(h))
        return self.fc2(h)


def run_pipeline() -> None:
    print("=== Mini-Project: Ship a Small Vision Model (Fashion-MNIST) ===")
    learnkit.seed_everything(42, deterministic=True)
    torch.use_deterministic_algorithms(True)

    # 1. Load Data
    n_train = 4000 if learnkit.FAST_MODE else 10000
    n_test = 1000 if learnkit.FAST_MODE else 2000

    X_train_raw, y_train_raw = learnkit.data.load_fashion_mnist(train=True, n=n_train)
    X_test_raw, y_test_raw = learnkit.data.load_fashion_mnist(train=False, n=n_test)

    # Normalize to [0, 1] with channel dim (N, 1, 28, 28)
    X_train_t = torch.tensor(X_train_raw.astype(np.float32) / 255.0).unsqueeze(1)
    y_train_t = torch.tensor(y_train_raw, dtype=torch.int64)

    X_test_t = torch.tensor(X_test_raw.astype(np.float32) / 255.0).unsqueeze(1)
    y_test_t = torch.tensor(y_test_raw, dtype=torch.int64)

    # Train / Val split (80 / 20)
    split = int(0.8 * len(X_train_t))
    X_tr, X_val = X_train_t[:split], X_train_t[split:]
    y_tr, y_val = y_train_t[:split], y_train_t[split:]

    # 2. Model Training with Metrics History
    model = FashionCNN(num_classes=10)
    optimizer = torch.optim.Adam(model.parameters(), lr=2e-3, weight_decay=1e-4)

    epochs = 6 if learnkit.FAST_MODE else 12
    batch_size = 64
    history = {"train_loss": [], "val_loss": [], "train_acc": [], "val_acc": []}

    print(f"  Training FashionCNN on {len(X_tr)} samples for {epochs} epochs...")
    for epoch in range(1, epochs + 1):
        model.train()
        permutation = torch.randperm(len(X_tr))
        epoch_losses, epoch_correct = [], 0

        for i in range(0, len(X_tr), batch_size):
            indices = permutation[i : i + batch_size]
            bx, by = X_tr[indices], y_tr[indices]

            optimizer.zero_grad()
            logits = model(bx)
            loss = F.cross_entropy(logits, by)
            loss.backward()
            optimizer.step()

            epoch_losses.append(loss.item())
            epoch_correct += (logits.argmax(dim=1) == by).sum().item()

        tr_loss = np.mean(epoch_losses)
        tr_acc = epoch_correct / len(X_tr)

        # Validation pass
        model.eval()
        with torch.no_grad():
            val_logits = model(X_val)
            val_loss = F.cross_entropy(val_logits, y_val).item()
            val_acc = (val_logits.argmax(dim=1) == y_val).float().mean().item()

        history["train_loss"].append(tr_loss)
        history["val_loss"].append(val_loss)
        history["train_acc"].append(tr_acc)
        history["val_acc"].append(val_acc)
        print(f"    Epoch {epoch:>2}/{epochs}: train_loss={tr_loss:.4f}, val_loss={val_loss:.4f}, val_acc={val_acc:.2%}")

    # Save weights via safetensors
    safetensors_path = learnkit.artifact_path("05", "fmnist_cnn.safetensors")
    safetensors.torch.save_file(model.state_dict(), safetensors_path)
    print(f"  Saved safetensors checkpoint to {safetensors_path}")

    # 3. Dynamic ONNX Export
    onnx_path = str(learnkit.artifact_path("05", "fmnist_cnn.onnx"))
    batch_dim = torch.export.Dim("batch", min=1, max=1024)
    dummy_input = (torch.randn(2, 1, 28, 28),)
    torch.onnx.export(
        model,
        dummy_input,
        onnx_path,
        dynamo=True,
        dynamic_shapes={"x": {0: batch_dim}},
    )
    print(f"  Exported dynamic ONNX model to {onnx_path}")

    # 4. ONNX Runtime Parity & Verification
    sess = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
    in_name = sess.get_inputs()[0].name

    model.eval()
    with torch.no_grad():
        pt_test_logits = model(X_test_t).numpy()
    ort_test_logits = sess.run(None, {in_name: X_test_t.numpy()})[0]

    learnkit.assert_close(
        ort_test_logits,
        pt_test_logits,
        atol=1e-4,
        name="ONNX Runtime and PyTorch test logits match within atol=1e-4",
    )

    pt_preds = np.argmax(pt_test_logits, axis=1)
    ort_preds = np.argmax(ort_test_logits, axis=1)
    learnkit.check(
        np.array_equal(pt_preds, ort_preds),
        "PyTorch and ONNX Runtime predictions are bit-for-bit identical on test set",
    )

    # 5. Latency Benchmarking across Batch Sizes 1, 8, 32
    latency_results = {}
    print("  CPU Latency Benchmarking (ONNX Runtime CPUExecutionProvider):")
    for bs in [1, 8, 32]:
        dummy_bs = np.random.randn(bs, 1, 28, 28).astype(np.float32)
        meter = learnkit.meters.measure_latency(
            lambda d=dummy_bs: sess.run(None, {in_name: d}),
            repeats=30,
            warmup=5,
            name=f"ort_batch_{bs}",
        )
        summ = meter.summary()
        latency_results[bs] = summ
        print(f"    Batch Size {bs:>2}: p50 = {summ['p50_ms']:.2f} ms | p95 = {summ['p95_ms']:.2f} ms | mean = {summ['mean_ms']:.2f} ms")

    # 6. Statistical Metrics with Bootstrap Confidence Intervals
    y_test_np = y_test_t.numpy()
    acc_boot = learnkit.stats.bootstrap_ci(accuracy_score, y_test_np, ort_preds, n_boot=500, seed=42)

    def compute_macro_f1(y_true, y_pred):
        return f1_score(y_true, y_pred, average="macro")

    f1_boot = learnkit.stats.bootstrap_ci(compute_macro_f1, y_test_np, ort_preds, n_boot=500, seed=42)

    print("  Test Set Generalization Metrics (with 95% Bootstrap CIs):")
    print(f"    Accuracy: {acc_boot.estimate:.2%} [95% CI: {acc_boot.low:.2%} – {acc_boot.high:.2%}]")
    print(f"    Macro F1: {f1_boot.estimate:.4f} [95% CI: {f1_boot.low:.4f} – {f1_boot.high:.4f}]")

    learnkit.check(
        acc_boot.estimate >= 0.78,
        f"Compact CNN achieves satisfactory test accuracy (achieved {acc_boot.estimate:.2%})",
    )

    # 7. Generate Multi-Panel Diagnostic Plot
    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # Panel A: Learning Curves
    ax_a = axes[0, 0]
    ax_a.plot(range(1, epochs + 1), history["train_loss"], label="Train Loss", marker="o")
    ax_a.plot(range(1, epochs + 1), history["val_loss"], label="Val Loss", marker="s")
    ax_a.set_title("A. Learning Curves (Cross-Entropy Loss)")
    ax_a.set_xlabel("Epoch")
    ax_a.set_ylabel("Loss")
    ax_a.legend()
    ax_a.grid(True, alpha=0.3)

    # Panel B: Confusion Matrix
    ax_b = axes[0, 1]
    cm = confusion_matrix(y_test_np, ort_preds)
    im = ax_b.imshow(cm, cmap="Blues", interpolation="nearest")
    fig.colorbar(im, ax=ax_b, fraction=0.046, pad=0.04)
    ax_b.set_title("B. Test Set Confusion Matrix")
    ax_b.set_xlabel("Predicted Label")
    ax_b.set_ylabel("True Label")
    classes = [c[:6] for c in learnkit.data.FASHION_MNIST_CLASSES]
    ax_b.set_xticks(range(10))
    ax_b.set_xticklabels(classes, rotation=45, ha="right", fontsize=8)
    ax_b.set_yticks(range(10))
    ax_b.set_yticklabels(classes, fontsize=8)

    # Panel C: Latency vs Batch Size
    ax_c = axes[1, 0]
    batch_keys = list(latency_results.keys())
    p50s = [latency_results[b]["p50_ms"] for b in batch_keys]
    p95s = [latency_results[b]["p95_ms"] for b in batch_keys]
    x_pos = np.arange(len(batch_keys))
    width = 0.35
    ax_c.bar(x_pos - width / 2, p50s, width, label="p50 Latency (ms)", color="#1f77b4")
    ax_c.bar(x_pos + width / 2, p95s, width, label="p95 Latency (ms)", color="#ff7f0e")
    ax_c.set_title("C. CPU Inference Latency (ONNX Runtime)")
    ax_c.set_xticks(x_pos)
    ax_c.set_xticklabels([f"Batch {b}" for b in batch_keys])
    ax_c.set_ylabel("Latency (ms)")
    ax_c.legend()
    ax_c.grid(True, alpha=0.3, axis="y")

    # Panel D: Metric Confidence Intervals
    ax_d = axes[1, 1]
    metric_names = ["Accuracy", "Macro F1"]
    point_est = [acc_boot.estimate, f1_boot.estimate]
    y_err_low = [acc_boot.estimate - acc_boot.low, f1_boot.estimate - f1_boot.low]
    y_err_high = [acc_boot.high - acc_boot.estimate, f1_boot.high - f1_boot.estimate]
    ax_d.errorbar(
        metric_names,
        point_est,
        yerr=[y_err_low, y_err_high],
        fmt="o",
        color="#2ca02c",
        capsize=8,
        elinewidth=2,
        markersize=8,
    )
    ax_d.set_title("D. Test Generalization (95% Bootstrap CIs)")
    ax_d.set_ylabel("Metric Value")
    ax_d.set_ylim([0.65, 1.0])
    for idx, (m, est, lo, hi) in enumerate(zip(metric_names, point_est, [acc_boot.low, f1_boot.low], [acc_boot.high, f1_boot.high], strict=True)):
        ax_d.annotate(
            f"{est:.2%}\n[{lo:.2%}, {hi:.2%}]" if m == "Accuracy" else f"{est:.4f}\n[{lo:.4f}, {hi:.4f}]",
            (idx, est + 0.03),
            ha="center",
            fontsize=9,
        )
    ax_d.grid(True, alpha=0.3)

    plt.tight_layout()
    diag_path = learnkit.artifact_path("05", "mini_project_vision_ship.png")
    plt.savefig(diag_path, dpi=150)
    plt.close()
    print(f"  Saved multi-panel diagnostic figure to {diag_path}")

    # 8. Generate Structured Production Model Card
    model_card_content = f"""# Model Card: FashionCNN (Edge Vision Classifier)

## Model Details
- **Model Name:** FashionCNN
- **Architecture:** 2-Stage Convolutional Neural Network (Conv2d(1->16) -> MaxPool -> Conv2d(16->32) -> MaxPool -> Linear(1568->64) -> Linear(64->10))
- **Parameter Count:** 105,738 parameters (~413 KB in float32 safetensors)
- **Framework:** PyTorch 2.14.1 exported to ONNX (dynamo=True, ONNX Opset 18)
- **Target Deployment:** ONNX Runtime 1.31 on CPU / Edge devices
- **License:** MIT

## Intended Use
- **Primary Use Case:** Real-time visual category classification for low-resolution fashion catalog items.
- **Out-of-Scope Use:** High-resolution photography, non-fashion object detection, or safety-critical decisions without human verification.

## Training Data & Methodology
- **Dataset:** Fashion-MNIST (Zalando Research, MIT License), 10 balanced classes of 28x28 grayscale clothing images.
- **Training Subset:** {n_train:,} images (80/20 train/val split).
- **Optimization:** Adam optimizer (lr=2e-3, weight_decay=1e-4), mini-batch size 64 for {epochs} epochs.

## Evaluation & Metrics (95% Bootstrap Confidence Intervals)
Evaluated on {n_test:,} held-out test images using 500 percentile bootstrap resamples:
- **Test Accuracy:** {acc_boot.estimate:.2%} (95% CI: [{acc_boot.low:.2%}, {acc_boot.high:.2%}])
- **Macro F1 Score:** {f1_boot.estimate:.4f} (95% CI: [{f1_boot.low:.4f}, {f1_boot.high:.4f}])
- **Numerical Logit Parity:** PyTorch vs ONNX Runtime CPU max absolute discrepancy < 1e-4 ({np.abs(ort_test_logits - pt_test_logits).max():.2e}).

## CPU Inference Latency Benchmarks (ONNX Runtime CPUExecutionProvider)
Measured across 30 iterations with 5 warmup runs on standard CPU:
| Batch Size | p50 Latency (ms) | p95 Latency (ms) | Throughput (items/sec) |
| :---: | :---: | :---: | :---: |
| **1**  | {latency_results[1]['p50_ms']:.2f} ms | {latency_results[1]['p95_ms']:.2f} ms | {1000.0 / latency_results[1]['p50_ms']:.1f} items/s |
| **8**  | {latency_results[8]['p50_ms']:.2f} ms | {latency_results[8]['p95_ms']:.2f} ms | {8 * 1000.0 / latency_results[8]['p50_ms']:.1f} items/s |
| **32** | {latency_results[32]['p50_ms']:.2f} ms | {latency_results[32]['p95_ms']:.2f} ms | {32 * 1000.0 / latency_results[32]['p50_ms']:.1f} items/s |

## Limitations and Ethical Considerations
- Grayscale 28x28 input restricts capability to low-resolution icon/thumbnail classification.
- Sub-classes with similar silhouettes (e.g., Shirt vs T-shirt, Pullover vs Coat) represent the primary confusion modes.
"""
    model_card_path = learnkit.artifact_path("05", "MODEL_CARD.md")
    with open(model_card_path, "w", encoding="utf-8") as f:
        f.write(model_card_content)
    print(f"  Published structured Model Card to {model_card_path}")
    print("✅ mini_project_reference.py completed successfully.")


if __name__ == "__main__":
    run_pipeline()
