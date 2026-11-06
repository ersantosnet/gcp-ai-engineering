# 05 · Deep Learning

> **Core question:** *How do stacks of differentiable layers learn useful representations — and how do I turn a notebook experiment into a model artifact someone else can run?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-19 · [roadmap §5](../roadmap.md#folder-05-deep-learning)

> [!WARNING]
> **NotebookLM Grounding Unavailable:** Could not authenticate with NotebookLM (`notebooklm auth` / Chrome session expired). Falling back to Tier 1 installed library source inspection (PyTorch 2.14.1, Keras 3.12.0, Flax NNX 0.12.10, ONNX Runtime 1.20.1) and Tier 2 (Official Documentation & Primary Research Papers). Run `notebooklm login --browser-cookies 'chrome::Profile 1' --account erisantos@google.com` to restore Tier 1 NotebookLM grounding.

## The idea in 60 seconds

Classical linear models and gradient-boosted trees rely on manual feature engineering. **Deep learning** replaces
manual feature design with end-to-end differentiable representation learning: raw inputs (pixels, tokens, audio frames)
flow through cascades of non-linear transformations that progressively extract hierarchical representations.

1. **Matrix Calculus & Backpropagation:** Every neural layer applies an affine projection followed by a non-linear activation. Gradients flow backward via the multivariate chain rule, updating weights proportionally to their contribution to the downstream loss.
2. **Representation Stability & Normalization:** Stacking dozens of layers causes vanishing or exploding gradients unless stabilized by careful initialization (He, Xavier), residual skip connections ($y = x + F(x)$), and normalization layers (BatchNorm, LayerNorm, RMSNorm).
3. **Inductive Biases & Architectures:** Convolutions exploit translation equivariance and spatial locality for vision; bottleneck autoencoders force representation compression and generative manifold estimation via variational lower bounds (ELBO).
4. **Production Engineering & Artifacts:** Real-world AI engineering extends far beyond training loss in a notebook. Production models require deterministic checkpoint/resume pipelines, cross-framework weight interoperability (safetensors), portable execution runtimes (ONNX / ONNX Runtime), structured model cards, and scalable cloud training (Vertex AI `CustomJob`).

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Neural Networks from Scratch<br/>(NumPy MLP, backprop, matrix calculus)"] --> B["02 ⚡ PyTorch Fundamentals<br/>(Autograd, nn.Module, safetensors, Keras 3/Flax)"]
    B --> C["03 Training Deep Networks<br/>(He init, BatchNorm/LayerNorm/RMSNorm, ResNets)"]
    C --> D["04 CNNs & Transfer Learning<br/>(im2col Conv2d, MobileNetV3 linear probe)"]
    D --> E["05 Autoencoders & Representation<br/>(Bottleneck AE, VAE ELBO, anomaly detection)"]
    E --> F["06 ⚡ From Notebook to Model Artifact<br/>(Config CLI, TensorBoard, ONNX Runtime)"]
    F --> G["07 ☁️ Scale on GCP Custom Training<br/>(Vertex AI CustomJob & prebuilt GPU containers)"]
    D --> H["🎯 Mini-Project: Ship a Small Vision Model<br/>(FashionCNN -> ONNX, p50/p95 latency, Model Card)"]
    F --> H
```

## Why an AI engineer cares

1. **Framework interoperability prevents vendor and platform lock-in.**
   - Modern teams train with PyTorch or JAX, evaluate in Keras, and deploy to inference microservices using C++ ONNX Runtime or TensorRT.
   - Using open standard formats like **`safetensors`** eliminates the severe arbitrary code execution vulnerabilities of Python `pickle` while enabling memory-mapped zero-copy deserialization across frameworks.
2. **Normalization and residual connections dictate architectural scalability.**
   - In transformers and modern vision backbones, Pre-RMSNorm and Pre-LayerNorm prevent gradient explosion across hundreds of layers by keeping the residual stream unscaled, ensuring $\partial L / \partial x_l = \partial L / \partial x_L + \dots$ preserves gradient signal throughout the entire depth.
   - Understanding internal variance tracking ($\mathrm{Var}[x] + \epsilon$) and training-vs-eval running statistics prevents subtle, silent validation bugs.
3. **Inference latency, quantization, and deployment shape real-world user experience.**
   - Deploying raw PyTorch models directly to production microservices introduces heavy Python runtime overhead, slow cold-starts, and multi-threading GIL contention.
   - Exporting to **ONNX with dynamic batch dimensions** enables multi-platform compilation, graph operator fusions, and consistent sub-millisecond p95 latency on low-cost CPU instances without GPU cluster overhead.

## Express Track vs Full Track

- **⚡ Express Track (Notebooks 01 → 02 → 06, ~2.5 hours):** Focuses on core mechanics (NumPy backprop from scratch), production PyTorch idioms (clean training loops, state dicts, safetensors), and production artifact shipping (CLI trainer, TensorBoard telemetry, dynamic ONNX export, and ONNX Runtime CPU benchmarking).
- **Full Track (Notebooks 01–07 + Mini-Project, ~7.5 hours):** Comprehensive end-to-end curriculum covering normalization mathematics (BatchNorm/LayerNorm/RMSNorm), 2D convolution vectorization (`im2col`), transfer learning sensitivity, generative variational autoencoders (ELBO), and distributed cloud training with Vertex AI `CustomJob`.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_perceptrons_to_mlps_in_numpy.ipynb`](01_perceptrons_to_mlps_in_numpy.ipynb) | Multi-layer perceptron from scratch in NumPy: matrix calculus derivations, manual forward/backward passes, LeakyReLU and GELU activations, L2 weight decay, two-moons/spirals classification, and numerical gradient verification against central finite differences | 60 min | ≈ 20 s | Python, linear algebra, multivariable calculus |
| 2 ⚡ | [`02_pytorch_fundamentals.ipynb`](02_pytorch_fundamentals.ipynb) | PyTorch production essentials: tensor broadcasting, autograd computation graphs, modular `nn.Module`, clean `Dataset`/`DataLoader` pipelines, safe weight serialization with `safetensors`, cross-framework validation (Keras 3 and Flax NNX), and common silent gotchas | 60 min | ≈ 25 s | Notebook 01, Folder 04 (autograd) |
| 3 | [`03_initialization_normalization_regularization.ipynb`](03_initialization_normalization_regularization.ipynb) | Deep representation stabilization: Xavier and He initialization, analytical forward and backward passes of `BatchNorm1d`, `LayerNorm`, and `RMSNorm` verified against PyTorch, residual skip connections, Pre-LN vs Post-LN stability, and layerwise gradient norm auditing | 60 min | ≈ 35 s | Notebook 02, Folder 04 (optimizers) |
| 4 | [`04_cnns_and_transfer_learning.ipynb`](04_cnns_and_transfer_learning.ipynb) | Computer vision architectures: 2D convolution from scratch via unrolled loops and vectorized `im2col`/`col2im` GEMM operations matching `nn.Conv2d` to floating-point roundoff; transfer learning with pretrained MobileNetV3; frozen-feature linear probing vs catastrophic forgetting under high learning rates | 75 min | ≈ 45 s | Notebooks 02 & 03 |
| 5 | [`05_autoencoders_and_representation_learning.ipynb`](05_autoencoders_and_representation_learning.ipynb) | Unsupervised and generative representation learning: bottleneck autoencoders on Fashion-MNIST, denoising autoencoders, Variational Autoencoders (VAE) with reparameterization trick and closed-form Gaussian KL divergence, posterior collapse diagnostics, and reconstruction-based anomaly detection vs Scikit-Learn `IsolationForest` | 75 min | ≈ 50 s | Notebooks 02–04 |
| 6 ⚡ | [`06_training_loop_engineering_and_export.ipynb`](06_training_loop_engineering_and_export.ipynb) | Production ML engineering: refactoring notebook experiments into modular Python packages with CLI arguments (`argparse`), live telemetry with TensorBoard, deterministic checkpointing and resume verification, and modern ONNX export with dynamic batch dimensions validated against ONNX Runtime | 60 min | ≈ 30 s | Notebooks 02 & 04 |
| 7 ☁️ | [`07_scale_on_gcp_vertex_training.ipynb`](07_scale_on_gcp_vertex_training.ipynb) | Scalable training on Google Cloud: packaging training scripts for Vertex AI `CustomJob`, configuring prebuilt PyTorch GPU containers, cloud service account IAM, staging artifacts on Google Cloud Storage, and tracking remote job execution metrics | 45 min | not run in CI (cloud) | GCP billing-enabled project |

**🎯 Mini-project — "Ship a small vision model":** Train a compact vision model (`FashionCNN`) on Fashion-MNIST, export the trained weights to ONNX with dynamic batch dimensions, verify numerical logit parity (atol $\le 10^{-4}$) and prediction identity against ONNX Runtime, benchmark CPU inference latency across batch sizes 1, 8, and 32 with 95% bootstrap confidence intervals, and publish a structured production Model Card (`MODEL_CARD.md`). Full details and rubric in [`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group deep-learning --group jax
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser
```

To run all challenge solutions and verify numerical parity:

```bash
for s in 05-deep-learning/challenges/solutions/*.py; do
    echo "=== Running $s ==="
    PYTHONDONTWRITEBYTECODE=1 FAST_MODE=1 uv run --offline python "$s" || exit 1
done
```

## Glossary

| Term | Meaning with Concrete Evidence | Notebook |
| :--- | :--- | :---: |
| **Backpropagation** | Reverse-mode automatic differentiation applied to neural network computation graphs using the chain rule: $\frac{\partial L}{\partial W^{[l]}} = \frac{1}{m} \delta^{[l]} (A^{[l-1]})^T$. Verified to atol $\le 10^{-10}$ against `torch.autograd`. | 01, 02 |
| **`safetensors`** | Secure, zero-copy serialization format for deep learning tensors that prevents arbitrary code execution vulnerabilities inherent in Python `pickle` while allowing memory-mapped model loading. | 02, 06 |
| **He (Kaiming) Initialization** | Weight initialization with variance $\mathrm{Var}[W] = 2 / n_{\mathrm{in}}$ designed specifically for rectified activations (ReLU/LeakyReLU) to preserve activation and gradient variance across deep layers. | 03 |
| **RMSNorm** | Root Mean Square Normalization: simplifies LayerNorm by enforcing scale invariance without centering by mean: $\bar{a}_i = \frac{a_i}{\sqrt{\frac{1}{d}\sum a_k^2 + \epsilon}} \gamma_i$. Delivers equivalent gradient stabilization with 7% lower compute overhead. | 03 |
| **`im2col`** | Image-to-column memory transformation that unrolls sliding receptive field patches into columns of a 2D matrix, transforming 2D convolutions into highly optimized BLAS GEMM matrix multiplications. | 04 |
| **Linear Probing** | Transfer learning methodology where pretrained feature extractors are kept strictly frozen, and only a lightweight linear classification head is trained on downstream task features. | 04 |
| **ELBO (Evidence Lower Bound)** | Variational objective for training VAEs: $\mathcal{L}_{\mathrm{ELBO}} = \mathbb{E}_{q_\phi(z \mid x)}[\log p_\theta(x \mid z)] - D_{\mathrm{KL}}(q_\phi(z \mid x) \Vert p(z))$. Maximizing ELBO maximizes the lower bound on data log-likelihood. | 05 |
| **Posterior Collapse** | Failure mode in VAE training where the latent representation collapses to the uninformative prior ($D_{\mathrm{KL}} \to 0$), causing the decoder to ignore the latent code $z$ entirely. | 05 |
| **ONNX Runtime** | High-performance cross-platform inference engine that executes Open Neural Network Exchange computation graphs with optimized operator kernels, graph simplifications, and constant folding. | 06 |

## Common Misconceptions

- ❌ **"Batch Normalization and Layer Normalization compute identical statistics."**
  → ✅ BatchNorm normalizes across the mini-batch dimension for each individual feature channel, making activations dependent on batch size and other samples in the batch. LayerNorm normalizes across the feature/channel dimensions independently for each individual sample, making it invariant to batch size and ideal for sequence models and small batch sizes (proven in Notebook 03).
- ❌ **"Pretrained backbones should immediately be fine-tuned end-to-end with standard learning rates."**
  → ✅ Applying large learning rates directly to a pretrained backbone destroys learned representations in early layers before the randomly initialized classification head can align ("catastrophic forgetting"). Best practice is to train a frozen linear probe first, or use calibrated low learning rates ($\approx 10^{-4}$ or differential layerwise learning rates, proven in Notebook 04).
- ❌ **"Exporting a PyTorch model to ONNX automatically supports variable batch sizes in production."**
  → ✅ By default, tracing-based exports freeze the batch size of the example dummy tensor into fixed graph dimensions. Attempting to run inference on a different batch size causes runtime dimension rejection errors. Production exports require explicit `dynamic_shapes` (or `dynamic_axes`) configuration (proven in Notebook 06).

## Data and model licenses

| Asset | Source | License |
| :--- | :--- | :--- |
| **Fashion-MNIST** | Xiao, Rasul, & Vollgraf (Zalando Research) | MIT License |
| **Two Moons & Spirals** | Scikit-Learn synthetic data generators | BSD 3-Clause |
| **Hymenoptera (Ants & Bees)** | PyTorch vision tutorial dataset | Creative Commons / Public Domain |
| **MobileNetV3-Small** | Howard et al. (PyTorch Torchvision Models) | Apache License 2.0 |

## Official Documentation Links

| Topic | Official Documentation |
| :--- | :--- |
| **PyTorch Core & `torch.nn`** | [PyTorch Documentation](https://pytorch.org/docs/stable/nn.html) · Modules, layers, activations, loss functions, and sequential containers |
| **PyTorch Autograd Engine** | [PyTorch Autograd Mechanics](https://pytorch.org/docs/stable/notes/autograd.html) · Computation graphs, backward hooks, and gradient accumulation |
| **Safetensors** | [HuggingFace Safetensors Documentation](https://huggingface.co/docs/safetensors/) · Fast, safe cross-framework tensor serialization |
| **Keras 3 Multi-Backend** | [Keras 3 Documentation](https://keras.io/) · Multi-backend deep learning across PyTorch, JAX, and TensorFlow |
| **Flax NNX** | [Flax NNX Documentation](https://flax.readthedocs.io/en/latest/nnx_basics.html) · Object-oriented neural network library for JAX |
| **ONNX & ONNX Runtime** | [ONNX Runtime Documentation](https://onnxruntime.ai/docs/) · High-performance cross-platform machine learning inference |
| **PyTorch ONNX Exporter** | [PyTorch ONNX Documentation](https://pytorch.org/docs/stable/onnx.html) · `torch.onnx.export` with TorchDynamo and dynamic shapes |
| **Google Cloud Vertex AI Custom Training** | [Vertex AI Custom Training Documentation](https://cloud.google.com/vertex-ai/docs/training/overview) · Distributed custom training jobs, containers, and pipelines |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| **Tier 1** | Installed Library Source & APIs | Exact method signatures and behaviors for PyTorch 2.14.1 (`torch.nn`, `torch.autograd`, `torch.onnx`), Keras 3.12.0, Flax NNX 0.12.10, safetensors 0.5.3, ONNX Runtime 1.20.1, and Scikit-Learn 1.9.1 |
| **Tier 2** | Official Docs & Primary Papers | PyTorch official documentation, ONNX runtime specification, Vertex AI custom training guides, He et al. (Kaiming init & ResNet), Zhang & Sennrich (RMSNorm), Kingma & Welling (VAE) |
| **Tier 3** | Pre-training Memory | Pedagogical visual styling, instructional explanation hierarchy, and standard software engineering glue code |

## Go deeper in this repository

- [`learning/04-gradient-descent/`](../04-gradient-descent/) — Foundational gradient descent dynamics, custom reverse-mode autograd engines, and the modern Optimizer Zoo (AdamW, Lion, Muon).
- [`workshops/machine-learning/`](../../workshops/machine-learning/) — Applied machine learning workflows, leakage-free pipelines, and Scikit-Learn 1.9 standards.
- [`workshops/agent-platform-mlops/`](../../workshops/agent-platform-mlops/) — Production MLOps on Google Cloud: model registries, automated evaluation, and deployment.
