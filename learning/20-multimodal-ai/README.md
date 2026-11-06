# 20 · Multimodal AI

> **Core question:** *How do models see, hear, and read documents — and how do we architect end-to-end multimodal systems in production?*

**Status:** ⚡ Express Verified · last verified 2026-10-19 · [roadmap §20](../roadmap.md#suggested-folder-20-multimodal-ai-priority-c)

> [!NOTE]
> **Source Attribution & Grounding:** Grounded in Tier 1 (*BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames* `12841aa1-4b61-4955-9146-ed32fafadf02` and *Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference* `52c2b8dc-d9f0-430a-8db2-00cf11c6a825`), Tier 2 (ColPali late-interaction visual document retrieval, Connectionist Temporal Classification [Graves et al.], OpenAI Whisper architecture, and Liang et al. Modality Gap analysis), and Tier 3 (pre-training memory verified by offline executable unit tests).

---

## The idea in 60 seconds

Building enterprise-grade Multimodal AI applications requires moving beyond naive text prompting to a **unified perceptual architecture across vision, audio, documents, and scale**:

1. **Images as Tokens (Vision Transformers & CLIP):** Images are split into grids of non-overlapping patches (e.g., $16 \times 16$), linearly projected into token embeddings, and combined with 2D spatial position embeddings. Contrastive InfoNCE loss aligns visual tokens with text tokens in a shared hypersphere.
2. **Vision-Language Models (VLMs & LLaVA):** Connecting vision encoders to autoregressive LLMs using lightweight projection adapters (two-layer MLP with GELU) that project visual patch tokens directly into the LLM's input embedding space, enabling visual question answering and scene description.
3. **Document Understanding & Layout Parsing:** Extracting structured value from complex visual PDFs, financial reports, and multi-column invoices by combining spatial bounding-box geometry, hierarchical layout trees, and OCR-free native document reading.
4. **Audio & Speech Processing (STFT, Mel Spectrograms, CTC):** Transforming continuous 16 kHz acoustic waveforms via framing, Hann windowing, and 80-channel triangular Mel filterbanks into log-Mel spectrograms. Connectionist Temporal Classification (CTC) solves the time-alignment dilemma via the collapse operator $\mathcal{B}$, while modern LLMs ingest native audio at 32 tokens/second.
5. **Multimodal Embeddings & ColPali Late Interaction:** Diagnosing and repairing the geometric **Modality Gap** ($\Vert\bar{\mu}_{\text{img}} - \bar{\mu}_{\text{txt}}\Vert > 0.5$) with mean centering. Moving beyond single-vector global average pooling to **ColPali late-interaction (`MaxSim`)** over visual document patches, enabling fine-grained search over multi-quadrant tables and infographics.
6. **Enterprise Cloud Scale on GCP:** Leveraging the `google-genai` SDK for multi-modal context streaming, configuring `media_resolution` controls to cut token costs by up to 74%, and executing SQL-native analytics over Cloud Storage unstructured assets using **BigQuery Object Tables** and `AI.GENERATE`.

---

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ Images as Tokens<br/>(Patches, ViT, CLIP InfoNCE)"] --> B["02 Vision-Language Models<br/>(LLaVA Adapter, VQA, Grounding)"]
    B --> C["03 ⚡ Document Understanding<br/>(Layout Trees, Tables, Native PDF)"]
    C --> D["04 Audio & Speech<br/>(STFT, 80-Mel Filterbank, CTC Decode)"]
    D --> E["05 ⚡ Multimodal Embeddings & Search<br/>(Modality Gap, ColPali MaxSim)"]
    E --> F["06 ☁️ Scale on GCP: Gemini Multimodal<br/>(Media Resolution, Object Tables, AI.GENERATE)"]
```

---

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_images_as_tokens.ipynb`](01_images_as_tokens.ipynb) | Vision Transformer patch projection from scratch; 2D spatial position embeddings; CLIP-style contrastive image-text dual encoder with InfoNCE loss | 45 min | ≈ 4 s | Folder 08 |
| 2 | [`02_vision_language_models.ipynb`](02_vision_language_models.ipynb) | LLaVA-style multi-modal projection adapter mapping frozen ViT patches into LLM token space; captioning and visual question answering | 50 min | ≈ 5 s | Notebook 01, Folder 06 |
| 3 ⚡ | [`03_document_understanding.ipynb`](03_document_understanding.ipynb) | Native visual document parsing; bounding-box spatial layout hierarchies, reading order reconstruction, and table-to-JSON extraction | 45 min | ≈ 4 s | Notebook 01 |
| 4 | [`04_audio_and_speech.ipynb`](04_audio_and_speech.ipynb) | Audio feature extraction and CTC speech-to-text pipeline; pre-emphasis, framing, Hann window, 80-channel Mel filterbank, and CTC greedy/prefix decoding | 45 min | ≈ 12 s | Folder 05, Folder 07 |
| 5 ⚡ | [`05_multimodal_embeddings_and_search.ipynb`](05_multimodal_embeddings_and_search.ipynb) | Cross-modal retrieval engine; modality gap diagnosis and centering fix; composed multimodal retrieval; ColPali-style multi-vector late interaction (`MaxSim`) | 45 min | ≈ 8 s | Folder 08, Notebook 01 |
| 6 ☁️ | [`06_scale_on_gcp_gemini_multimodal.ipynb`](06_scale_on_gcp_gemini_multimodal.ipynb) | Enterprise GCP multimodal architecture; `google-genai` media resolution controls; cross-modal embeddings; BigQuery Object Tables and `AI.GENERATE` | 45 min | Dry-run | Notebooks 01–05 |

---

## How to run

From the repository root:

```bash
cd learning
uv sync
uv run python shared/tools/execute_notebooks.py 20-multimodal-ai/*.ipynb
```

---

## Official Documentation Links

| Topic | Official Documentation | Key Concepts & APIs Covered |
| :--- | :--- | :--- |
| **BigQuery Object Tables** | [BigQuery Object Tables Guide](https://cloud.google.com/bigquery/docs/object-tables) | External tables over GCS unstructured files, Cloud Resource Connections, `object_metadata='SIMPLE'` |
| **BigQuery Vector Search** | [BigQuery Vector Search Guide](https://cloud.google.com/bigquery/docs/vector-search) | `VECTOR_SEARCH`, `COSINE` distance metric, IVFFlat indexing, embedding storage |
| **Google GenAI Multimodal** | [Gemini Multimodal Prompting Guide](https://ai.google.dev/gemini-api/docs/multimodal) | Native images, audio (32 tok/s), video (~263 tok/s), and PDF token accounting |
| **ColPali Document Retrieval** | [ColPali: Efficient Document Retrieval with VLMs](https://huggingface.co/blog/colpali) | Multi-vector patch embeddings, `MaxSim` late-interaction scoring, visual document RAG |
| **PyTorch CTCLoss** | [PyTorch CTCLoss Documentation](https://pytorch.org/docs/stable/generated/torch.nn.CTCLoss.html) | Connectionist Temporal Classification loss, blank token handling, `zero_infinity` |
| **OpenAI Whisper** | [Whisper Open Source Architecture](https://github.com/openai/whisper) | 80-channel log-Mel feature extractor, 2x convolutional subsampling, audio encoder |
| **The Modality Gap** | [Mind the Gap: Modality Gap in Multimodal Learning](https://arxiv.org/abs/2203.02053) | Cone effect, cross-modal vs intramodal cosine similarity, centering repairs |
| **ColBERT & PLAID** | [ColBERT Late Interaction Engine](https://github.com/stanford-futuredata/ColBERT) | Late interaction indexing, pruned token candidate filtering, scalar quantization |

---

## Source Attribution & Grounding

This curriculum is grounded in:
1. **Tier 1 (GCP & Agent Platform):** Grounded in *BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames* (`12841aa1-4b61-4955-9146-ed32fafadf02`) and *Gemini Enterprise Agent Platform — P1: Guides, Runtime, Governance & MCP Reference* (`52c2b8dc-d9f0-430a-8db2-00cf11c6a825`).
2. **Tier 2 (Official Documentation & Research):** Grounded in official specifications for ColPali (Faysse et al., 2024), PyTorch CTC Loss (Graves et al., 2006), OpenAI Whisper audio processing, and NeurIPS research on the Modality Gap (Liang et al., 2022).
3. **Tier 3 (Pre-Training Memory):** Mathematical proofs and helper algorithms verified by automated unit tests and offline executable python scripts.
