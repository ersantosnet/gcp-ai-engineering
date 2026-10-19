"""Folder 05 · Notebook 05 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 05-deep-learning/challenges/solutions/05_solutions.py

- Challenge 1 — Variational Autoencoder (VAE) ELBO & Posterior Collapse:
  Verifies closed-form Gaussian KL divergence against torch.distributions.kl_divergence in float64 (atol=1e-6);
  proves validation ELBO improves during training; demonstrates posterior collapse under high beta penalty (beta=50.0).
- Challenge 2 — Unsupervised Anomaly Detection: Autoencoder vs Isolation Forest:
  Trains an autoencoder strictly on inlier clothing classes (0..8) and scores held-out class 9 (ankle boots)
  as anomalies using reconstruction error; compares ROC-AUC against IsolationForest (both >= 0.70).
"""

import learnkit  # noqa: I001 (deliberately first: it points every cache at learning/.cache)
import matplotlib

matplotlib.use("Agg")
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from sklearn.ensemble import IsolationForest
from sklearn.metrics import roc_auc_score
from torch.distributions import Normal, kl_divergence


class VariationalAutoencoder(nn.Module):
    """Compact Variational Autoencoder with reparameterization trick."""

    def __init__(self, in_dim: int = 784, hidden_dim: int = 64, latent_dim: int = 8):
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(in_dim, hidden_dim),
            nn.ReLU(),
        )
        self.fc_mu = nn.Linear(hidden_dim, latent_dim)
        self.fc_logvar = nn.Linear(hidden_dim, latent_dim)

        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, in_dim),
            nn.Sigmoid(),
        )

    def encode(self, x: torch.Tensor):
        h = self.encoder(x)
        return self.fc_mu(h), self.fc_logvar(h)

    def reparameterize(self, mu: torch.Tensor, logvar: torch.Tensor) -> torch.Tensor:
        std = torch.exp(0.5 * logvar)
        eps = torch.randn_like(std)
        return mu + eps * std

    def decode(self, z: torch.Tensor) -> torch.Tensor:
        return self.decoder(z)

    def forward(self, x: torch.Tensor):
        mu, logvar = self.encode(x)
        z = self.reparameterize(mu, logvar)
        recon_x = self.decode(z)
        return recon_x, mu, logvar


def compute_gaussian_kl(mu: torch.Tensor, logvar: torch.Tensor) -> torch.Tensor:
    """Closed-form KL divergence between N(mu, diag(sigma^2)) and standard normal N(0, I)."""
    return -0.5 * torch.sum(1.0 + logvar - mu.pow(2) - logvar.exp(), dim=-1)


def challenge_1() -> None:
    """Verify closed-form VAE KL against torch.distributions, ELBO training, and posterior collapse."""
    print("=== Challenge 1: VAE Closed-Form KL Parity, ELBO & Posterior Collapse ===")
    learnkit.seed_everything(42, deterministic=True)

    # 1. Closed-Form Gaussian KL Parity Check in float64
    batch_size, latent_dim = 16, 8
    mu_f64 = torch.randn(batch_size, latent_dim, dtype=torch.float64)
    logvar_f64 = torch.randn(batch_size, latent_dim, dtype=torch.float64)

    kl_closed = compute_gaussian_kl(mu_f64, logvar_f64)

    # PyTorch distributions equivalent
    dist_q = Normal(mu_f64, torch.exp(0.5 * logvar_f64))
    dist_p = Normal(torch.zeros_like(mu_f64), torch.ones_like(mu_f64))
    kl_pytorch = kl_divergence(dist_q, dist_p).sum(dim=-1)

    learnkit.assert_close(
        kl_closed.numpy(),
        kl_pytorch.numpy(),
        atol=1e-6,
        name="Closed-form Gaussian KL matches torch.distributions.kl_divergence",
    )
    print("  -> Closed-form Gaussian KL matches torch.distributions within atol=1e-6.")

    # 2. Train VAE on Fashion-MNIST and verify ELBO improves
    X_train_raw, _ = learnkit.data.load_fashion_mnist(train=True, n=1500)
    X_train = torch.tensor(X_train_raw.astype(np.float32).reshape(-1, 784) / 255.0)

    X_tr, X_val = X_train[:1200], X_train[1200:]

    vae = VariationalAutoencoder(in_dim=784, hidden_dim=64, latent_dim=8)
    opt = torch.optim.Adam(vae.parameters(), lr=2e-3)

    # Compute initial validation ELBO
    vae.eval()
    with torch.no_grad():
        recon_init, mu_init, logvar_init = vae(X_val)
        recon_loss_init = F.binary_cross_entropy(recon_init, X_val, reduction="mean")
        kl_loss_init = compute_gaussian_kl(mu_init, logvar_init).mean()
        val_elbo_initial = recon_loss_init + kl_loss_init

    # Train for 8 epochs
    vae.train()
    for _ in range(8):
        opt.zero_grad()
        recon, mu, logvar = vae(X_tr)
        recon_loss = F.binary_cross_entropy(recon, X_tr, reduction="mean")
        kl_loss = compute_gaussian_kl(mu, logvar).mean()
        loss = recon_loss + kl_loss
        loss.backward()
        opt.step()

    # Compute final validation ELBO
    vae.eval()
    with torch.no_grad():
        recon_final, mu_final, logvar_final = vae(X_val)
        recon_loss_final = F.binary_cross_entropy(recon_final, X_val, reduction="mean")
        kl_loss_final = compute_gaussian_kl(mu_final, logvar_final).mean()
        val_elbo_final = recon_loss_final + kl_loss_final

    print(f"  Validation ELBO Loss: Initial = {val_elbo_initial:.4f} -> Final = {val_elbo_final:.4f}")
    learnkit.check(
        val_elbo_final < val_elbo_initial - 0.05,
        f"Validation ELBO improves during training ({val_elbo_initial:.4f} -> {val_elbo_final:.4f})",
    )

    # 3. Posterior Collapse Diagnostic under High Beta (beta=50.0)
    beta_vae = VariationalAutoencoder(in_dim=784, hidden_dim=64, latent_dim=8)
    opt_beta = torch.optim.Adam(beta_vae.parameters(), lr=2e-3)
    beta = 50.0

    beta_vae.train()
    for _ in range(12):
        opt_beta.zero_grad()
        recon, mu, logvar = beta_vae(X_tr)
        recon_loss = F.binary_cross_entropy(recon, X_tr, reduction="mean")
        kl_loss = compute_gaussian_kl(mu, logvar).mean()
        # High beta forces KL to zero, causing latent dimensions to ignore data
        loss = recon_loss + beta * kl_loss
        loss.backward()
        opt_beta.step()

    beta_vae.eval()
    with torch.no_grad():
        _, mu_beta, logvar_beta = beta_vae(X_val)
        mean_kl_beta = compute_gaussian_kl(mu_beta, logvar_beta).mean().item()

    print(f"  Standard VAE Mean KL: {kl_loss_final:.4f} vs Beta-VAE (beta={beta}) Mean KL: {mean_kl_beta:.4f}")
    learnkit.check(
        mean_kl_beta < 0.05,
        f"Extreme beta weight forces posterior collapse (mean KL={mean_kl_beta:.4f} < 0.05)",
    )
    print("  -> VAE ELBO improvement and posterior collapse diagnostic verified.")


def challenge_2() -> None:
    """Compare Autoencoder reconstruction-based anomaly detection against IsolationForest."""
    print("=== Challenge 2: Autoencoder Reconstruction Error vs IsolationForest Anomaly Detection ===")
    learnkit.seed_everything(42, deterministic=True)

    # Load Fashion-MNIST: train on inliers (classes 0..8), evaluate on mixture with class 9 (ankle boots)
    X_train_raw, y_train_raw = learnkit.data.load_fashion_mnist(train=True, n=2000)
    X_train_flat = X_train_raw.astype(np.float32).reshape(-1, 784) / 255.0

    inlier_mask = y_train_raw != 9
    X_inliers = X_train_flat[inlier_mask]

    # 1. Train Autoencoder strictly on inliers
    autoencoder = nn.Sequential(
        nn.Linear(784, 64),
        nn.ReLU(),
        nn.Linear(64, 16),
        nn.ReLU(),
        nn.Linear(16, 64),
        nn.ReLU(),
        nn.Linear(64, 784),
        nn.Sigmoid(),
    )
    opt_ae = torch.optim.Adam(autoencoder.parameters(), lr=3e-3)
    t_inliers = torch.tensor(X_inliers[:1000])

    autoencoder.train()
    for _ in range(15):
        opt_ae.zero_grad()
        recon = autoencoder(t_inliers)
        loss = F.mse_loss(recon, t_inliers)
        loss.backward()
        opt_ae.step()

    # 2. Test Set Anomaly Evaluation
    X_test_raw, y_test_raw = learnkit.data.load_fashion_mnist(train=False, n=500)
    X_test_flat = X_test_raw.astype(np.float32).reshape(-1, 784) / 255.0
    y_test_anomaly = (y_test_raw == 9).astype(int)  # 1 = anomaly, 0 = inlier

    # Autoencoder anomaly score = per-sample reconstruction MSE
    autoencoder.eval()
    with torch.no_grad():
        recon_test = autoencoder(torch.tensor(X_test_flat))
        ae_scores = ((torch.tensor(X_test_flat) - recon_test) ** 2).mean(dim=1).numpy()

    roc_ae = roc_auc_score(y_test_anomaly, ae_scores)

    # 3. Isolation Forest Baseline on Inliers
    iso_forest = IsolationForest(contamination=0.1, random_state=42)
    iso_forest.fit(X_inliers[:1000])
    # Lower score_samples indicates higher anomaly likelihood
    iso_scores = -iso_forest.score_samples(X_test_flat)

    roc_iso = roc_auc_score(y_test_anomaly, iso_scores)

    print(f"  Anomaly Detection ROC-AUC: Autoencoder Reconstruction = {roc_ae:.4f}")
    print(f"  Anomaly Detection ROC-AUC: IsolationForest Baseline    = {roc_iso:.4f}")

    learnkit.check(
        roc_ae >= 0.70,
        f"Autoencoder reconstruction error detects out-of-distribution anomalies (ROC-AUC={roc_ae:.4f} >= 0.70)",
    )
    learnkit.check(
        roc_iso >= 0.70,
        f"Isolation Forest baseline successfully separates held-out class (ROC-AUC={roc_iso:.4f} >= 0.70)",
    )
    print("  -> Autoencoder vs IsolationForest anomaly detection benchmarks verified.")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ 05_solutions.py passed all tests")
