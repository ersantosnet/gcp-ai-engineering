#!/usr/bin/env python3
"""Config-driven Fashion-MNIST CNN trainer with checkpointing, TensorBoard, and ONNX export.

This module can be executed directly as a standalone CLI script, imported as a Python library,
or submitted as a custom training script to Google Cloud Vertex AI CustomJob.
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path

import safetensors.torch
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from torch.utils.tensorboard import SummaryWriter

# Set non-interactive matplotlib backend per quality rule Q13
os.environ["MPLBACKEND"] = "Agg"


class FashionCNN(nn.Module):
    """Compact 2-stage CNN for 28x28 grayscale images."""

    def __init__(self, num_classes: int = 10):
        super().__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),  # 28x28 -> 14x14
            nn.Conv2d(16, 32, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),  # 14x14 -> 7x7
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(32 * 7 * 7, 64),
            nn.ReLU(),
            nn.Dropout(0.2),
            nn.Linear(64, num_classes),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.classifier(self.features(x))


@dataclass
class TrainConfig:
    epochs: int = 3
    batch_size: int = 64
    lr: float = 1e-3
    weight_decay: float = 1e-4
    seed: int = 42
    checkpoint_dir: str | None = None
    log_dir: str | None = None
    export_onnx: bool = False
    export_path: str | None = None
    resume_checkpoint: str | None = None
    dynamic_batch: bool = True


def get_data(num_train: int = 2000, num_test: int = 500) -> tuple[TensorDataset, TensorDataset]:
    """Load Fashion-MNIST from learnkit cache or generate deterministic synthetic samples."""
    try:
        import learnkit

        X_tr, y_tr = learnkit.data.load_fashion_mnist(train=True, n=num_train)
        X_te, y_te = learnkit.data.load_fashion_mnist(train=False, n=num_test)
        X_tr_t = torch.tensor(X_tr, dtype=torch.float32).unsqueeze(1) / 255.0
        y_tr_t = torch.tensor(y_tr, dtype=torch.long)
        X_te_t = torch.tensor(X_te, dtype=torch.float32).unsqueeze(1) / 255.0
        y_te_t = torch.tensor(y_te, dtype=torch.long)
    except Exception:
        # Standalone synthetic fallback
        torch.manual_seed(42)
        X_tr_t = torch.randn(num_train, 1, 28, 28)
        y_tr_t = torch.randint(0, 10, (num_train,))
        X_te_t = torch.randn(num_test, 1, 28, 28)
        y_te_t = torch.randint(0, 10, (num_test,))

    return TensorDataset(X_tr_t, y_tr_t), TensorDataset(X_te_t, y_te_t)


def save_checkpoint(
    checkpoint_dir: Path,
    step: int,
    epoch: int,
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None = None,
) -> None:
    """Save weights with safetensors and execution/optimizer state with torch.save."""
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    weights_path = checkpoint_dir / f"model_step_{step}.safetensors"
    state_path = checkpoint_dir / f"training_state_step_{step}.pt"

    safetensors.torch.save_file(model.state_dict(), str(weights_path))
    training_state = {
        "step": step,
        "epoch": epoch,
        "optimizer": optimizer.state_dict(),
        "torch_rng": torch.get_rng_state(),
    }
    if scheduler is not None:
        training_state["scheduler"] = scheduler.state_dict()
    torch.save(training_state, str(state_path))


def load_checkpoint(
    weights_path: Path,
    state_path: Path,
    model: nn.Module,
    optimizer: torch.optim.Optimizer | None = None,
    scheduler: torch.optim.lr_scheduler.LRScheduler | None = None,
) -> dict:
    """Load model weights and optimizer state with weights_only=True."""
    weights = safetensors.torch.load_file(str(weights_path))
    model.load_state_dict(weights)

    state = torch.load(str(state_path), weights_only=True)
    if optimizer is not None and "optimizer" in state:
        optimizer.load_state_dict(state["optimizer"])
    if scheduler is not None and "scheduler" in state:
        scheduler.load_state_dict(state["scheduler"])
    if "torch_rng" in state:
        torch.set_rng_state(state["torch_rng"])
    return state


def train(cfg: TrainConfig) -> dict:
    """Run full training loop according to config."""
    torch.manual_seed(cfg.seed)
    train_ds, test_ds = get_data()
    train_loader = DataLoader(train_ds, batch_size=cfg.batch_size, shuffle=True)
    test_loader = DataLoader(test_ds, batch_size=cfg.batch_size, shuffle=False)

    model = FashionCNN()
    optimizer = torch.optim.AdamW(model.parameters(), lr=cfg.lr, weight_decay=cfg.weight_decay)
    criterion = nn.CrossEntropyLoss()

    writer = SummaryWriter(log_dir=cfg.log_dir) if cfg.log_dir else None

    start_epoch = 0
    global_step = 0
    if cfg.resume_checkpoint:
        ckpt_p = Path(cfg.resume_checkpoint)
        st_p = ckpt_p.parent / f"training_state_step_{ckpt_p.stem.split('_')[-1]}.pt"
        if ckpt_p.is_file() and st_p.is_file():
            saved_state = load_checkpoint(ckpt_p, st_p, model, optimizer)
            global_step = saved_state.get("step", 0)
            start_epoch = saved_state.get("epoch", 0) + 1

    model.train()
    history = {"train_loss": [], "val_acc": []}
    for epoch in range(start_epoch, cfg.epochs):
        running_loss = 0.0
        for xb, yb in train_loader:
            optimizer.zero_grad()
            logits = model(xb)
            loss = criterion(logits, yb)
            loss.backward()
            optimizer.step()

            running_loss += loss.item() * xb.size(0)
            global_step += 1
            if writer:
                writer.add_scalar("loss/train_batch", loss.item(), global_step)

        epoch_loss = running_loss / len(train_ds)
        history["train_loss"].append(epoch_loss)

        # Validation
        model.eval()
        correct, total = 0, 0
        with torch.no_grad():
            for xb, yb in test_loader:
                preds = model(xb).argmax(dim=1)
                correct += (preds == yb).sum().item()
                total += yb.size(0)
        val_acc = correct / total
        history["val_acc"].append(val_acc)
        model.train()

        if writer:
            writer.add_scalar("loss/epoch", epoch_loss, epoch + 1)
            writer.add_scalar("accuracy/val", val_acc, epoch + 1)

        if cfg.checkpoint_dir:
            save_checkpoint(Path(cfg.checkpoint_dir), global_step, epoch, model, optimizer)

    if writer:
        writer.close()

    # ONNX Export
    if cfg.export_onnx and cfg.export_path:
        out_p = Path(cfg.export_path)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        model.eval()
        dummy_input = torch.randn(2, 1, 28, 28)
        if cfg.dynamic_batch:
            batch_dim = torch.export.Dim("batch", min=1, max=1024)
            torch.onnx.export(
                model,
                (dummy_input,),
                str(out_p),
                dynamo=True,
                verbose=False,
                dynamic_shapes={"x": {0: batch_dim}},
            )
        else:
            torch.onnx.export(
                model,
                (torch.randn(1, 1, 28, 28),),
                str(out_p),
                dynamo=True,
                verbose=False,
            )

    return history


def main() -> None:
    parser = argparse.ArgumentParser(description="Fashion-MNIST CNN Trainer")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--lr", type=float, default=1e-3)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--checkpoint-dir", type=str, default=None)
    parser.add_argument("--log-dir", type=str, default=None)
    parser.add_argument("--export-onnx", action="store_true")
    parser.add_argument("--export-path", type=str, default=None)
    parser.add_argument("--resume-checkpoint", type=str, default=None)
    parser.add_argument("--fixed-batch", action="store_true")
    args = parser.parse_args()

    cfg = TrainConfig(
        epochs=args.epochs,
        batch_size=args.batch_size,
        lr=args.lr,
        seed=args.seed,
        checkpoint_dir=args.checkpoint_dir,
        log_dir=args.log_dir,
        export_onnx=args.export_onnx,
        export_path=args.export_path,
        resume_checkpoint=args.resume_checkpoint,
        dynamic_batch=not args.fixed_batch,
    )
    hist = train(cfg)
    print(f"Training finished successfully: final_val_acc={hist['val_acc'][-1]:.4f}")


if __name__ == "__main__":
    main()
