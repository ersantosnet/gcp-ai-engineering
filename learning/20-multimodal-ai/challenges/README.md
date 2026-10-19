# Folder 20 Challenges: Multimodal AI

This directory contains practical coding challenges extending the vision, document understanding, speech processing, and cross-modal retrieval architectures built across Folder 20. Reference solutions for the advanced challenges and the comprehensive Mini-Project are located in [`solutions/`](solutions/).

---

## Notebook 01: Images as Tokens

- 🧩 **Challenge 1 (2D Sinusoidal Positional Embeddings):**
  Implement 2D sinusoidal positional embeddings (`sin`/`cos` over normalized row and column grids) that allow a Vision Transformer (ViT) architecture to preserve spatial distances and extrapolate across resolutions.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

- 🧩 **Challenge 2 (SigLIP Pairwise Sigmoid Contrastive Loss):**
  Implement SigLIP pairwise sigmoid contrastive loss, demonstrating batch-size decoupling and numerical stability at micro-batch sizes ($B=2$) compared to softmax InfoNCE.
  *Solution:* [`solutions/01_solutions.py`](solutions/01_solutions.py)

---

## Notebook 02: Vision-Language Models

- 🧩 **Challenge 1 (Perceiver Cross-Attention Token Resampler):**
  Implement a Perceiver-style cross-attention resampler that compresses variable-length visual patch sequences into a fixed small number of latent query tokens ($8\times$ visual token compression).
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

- 🧩 **Challenge 2 (Vectorized Masked Sequence Loss):**
  Implement causal logit-label shifting and prompt/visual prefix masking (`ignore_index=-100`) for multimodal instruction tuning, verifying exact parity with `torch.nn.CrossEntropyLoss`.
  *Solution:* [`solutions/02_solutions.py`](solutions/02_solutions.py)

---

## Notebook 03: Document Understanding

- 🧩 **Challenge 1 (Layout-Aware Reading Order with Footnote & Margin Deferral):**
  Build a spatial layout parser that separates main-body multi-column blocks from floating margin notes and bottom footnotes, recovering the clean reading sequence.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

- 🧩 **Challenge 2 (Dynamic Aspect-Ratio Preserving Tiling Grid Optimizer):**
  Implement an adaptive high-resolution document page tiling optimizer that selects the best $(R \times C)$ tile grid under a hard tile budget while minimizing aspect-ratio distortion.
  *Solution:* [`solutions/03_solutions.py`](solutions/03_solutions.py)

---

## Notebook 04: Audio and Speech

- 🧩 **Challenge 1 (Dynamic Time Warping [DTW] on Spectrograms):**
  Implement DTW alignment between two speech recordings of different durations spoken at different tempos, computing the cumulative cost matrix and extracting the optimal warping path.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

- 🧩 **Challenge 2 (SpecAugment Acoustic Data Augmentation):**
  Implement Google Brain's SpecAugment frequency masking and time masking operations directly on 80-channel log-Mel spectrograms to prevent acoustic models from overfitting to narrow speaker formants.
  *Solution:* [`solutions/04_solutions.py`](solutions/04_solutions.py)

---

## Notebook 05: Multimodal Embeddings and Search

- 🧩 **Challenge 1 (Int8 Scalar Quantization for ColPali MaxSim):**
  Implement symmetric int8 quantization with per-vector dynamic scaling on visual patch embeddings, proving that ColPali late-interaction `MaxSim` ranking order and Top-1 recall are preserved with a $4\times$ memory reduction.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

- 🧩 **Challenge 2 (Two-Stage Cascaded Multimodal Retriever):**
  Construct a high-throughput 2-stage retrieval pipeline: Stage 1 uses fast single-vector cosine similarity on mean-pooled embeddings to prune the corpus to the Top-10 candidates, and Stage 2 runs ColPali multi-vector `MaxSim` late-interaction reranking on the candidate pool.
  *Solution:* [`solutions/05_solutions.py`](solutions/05_solutions.py)

---

## Mini-Project: Enterprise Multimodal Search & Audio Intelligence Studio

- 🏆 **The Enterprise Multimodal Studio:**
  An end-to-end, production-grade multimodal intelligence platform integrating:
  1. **Audio ASR & Feature Extraction:** Log-Mel spectrogram generation (80 channels) and CTC decoding for spoken queries.
  2. **Unified Multimodal Bi-Encoder & Centering:** Shared L2-normalized embedding space with empirical mean centering to eliminate the modality gap.
  3. **ColPali Late-Interaction Engine:** Multi-vector patch matching (`MaxSim`) with int8 scalar quantization.
  4. **Composed Multimodal Retrieval:** Steerable visual queries combining image references with corrective text modifiers.
  5. **Production FinOps Token Accounting:** Exact cost calculations across text, images (standard vs low-res), audio (32 tok/s), and video (263 tok/s).
  *Reference Solution:* [`solutions/mini_project_reference.py`](solutions/mini_project_reference.py)
