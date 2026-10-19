"""Folder 20 Mini-Project Reference Implementation: The Enterprise Multimodal Search & Audio Intelligence Studio.

Run from `learning/`:
    uv run python 20-multimodal-ai/challenges/solutions/mini_project_reference.py

Architecture:
1. Audio ASR & Feature Extractor: Log-Mel spectrogram generation (80 channels) and CTC decoding for spoken queries.
2. Unified Multimodal Bi-Encoder & Centering: Shared L2-normalized embedding space with empirical mean centering.
3. ColPali Late-Interaction Engine: Multi-vector patch matching (MaxSim) with int8 scalar quantization.
4. Composed Multimodal Retrieval: Steerable visual queries combining image references with text modifiers.
5. Production FinOps Token Accounting: Exact cost calculations across text, images, audio (32 tok/s), and video (263 tok/s).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import learnkit  # noqa: I001
import matplotlib
import numpy as np

matplotlib.use("Agg")
rng = learnkit.setup()


# =====================================================================
# 1. Audio ASR & CTC Feature Extraction
# =====================================================================
SAMPLE_RATE = 16000
N_MELS = 80
N_FFT = 512
FRAME_LENGTH = 400  # 25 ms
FRAME_STEP = 160  # 10 ms
BLANK_IDX = 0

VOCAB = ["<blank>"] + [chr(ord("a") + i) for i in range(26)] + [" "]
CHAR_TO_IDX = {ch: i for i, ch in enumerate(VOCAB)}
IDX_TO_CHAR = {i: ch for i, ch in enumerate(VOCAB)}


def hz_to_mel(hz: float | np.ndarray) -> float | np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def mel_to_hz(mel: float | np.ndarray) -> float | np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def create_mel_filterbank(n_mels: int = N_MELS, n_fft: int = N_FFT, fs: int = SAMPLE_RATE) -> np.ndarray:
    mel_pts = np.linspace(hz_to_mel(0), hz_to_mel(fs / 2.0), n_mels + 2)
    hz_pts = mel_to_hz(mel_pts)
    bin_pts = np.floor((n_fft + 1) * hz_pts / fs).astype(int)
    n_freq = n_fft // 2 + 1
    fb = np.zeros((n_mels, n_freq), dtype=np.float32)
    for m in range(1, n_mels + 1):
        f_left, f_center, f_right = bin_pts[m - 1], bin_pts[m], bin_pts[m + 1]
        if f_center > f_left:
            for k in range(f_left, f_center):
                if k < n_freq:
                    fb[m - 1, k] = (k - f_left) / (f_center - f_left)
        if f_right > f_center:
            for k in range(f_center, f_right):
                if k < n_freq:
                    fb[m - 1, k] = (f_right - k) / (f_right - f_center)
    return fb


def extract_log_mel_spectrogram(signal: np.ndarray) -> np.ndarray:
    """Frame audio, apply pre-emphasis, Hann window, FFT, Mel filterbank, and log compression."""
    # Pre-emphasis
    signal = np.append(signal[0], signal[1:] - 0.97 * signal[:-1])
    n_frames = 1 + int(math.ceil((len(signal) - FRAME_LENGTH) / FRAME_STEP))
    pad = (n_frames - 1) * FRAME_STEP + FRAME_LENGTH - len(signal)
    if pad > 0:
        signal = np.pad(signal, (0, pad))

    idx = np.tile(np.arange(0, FRAME_LENGTH), (n_frames, 1)) + np.tile(np.arange(0, n_frames * FRAME_STEP, FRAME_STEP), (FRAME_LENGTH, 1)).T
    frames = signal[idx]
    window = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(FRAME_LENGTH) / (FRAME_LENGTH - 1))
    windowed = frames * window

    mag = np.abs(np.fft.rfft(windowed, n=N_FFT))
    power = (mag**2) / float(N_FFT)
    fb = create_mel_filterbank()
    mel_spec = np.dot(power, fb.T)
    return np.log(mel_spec + 1e-5).astype(np.float32)


def ctc_decode(indices: list[int]) -> str:
    """Greedy CTC collapse B: collapse consecutive duplicates -> drop blank tokens."""
    if not indices:
        return ""
    collapsed = [indices[0]]
    for idx in indices[1:]:
        if idx != collapsed[-1]:
            collapsed.append(idx)
    return "".join(IDX_TO_CHAR[idx] for idx in collapsed if idx != BLANK_IDX)


# =====================================================================
# 2. Unified Multimodal Space & Modality Centering
# =====================================================================
EMBED_DIM = 64


def l2_normalize(x: np.ndarray, axis: int = -1, eps: float = 1e-12) -> np.ndarray:
    norm = np.linalg.norm(x, axis=axis, keepdims=True)
    return x / np.maximum(norm, eps)


class ModalityGapNormalizer:
    """Computes empirical centroids and applies mean-centering to eliminate modality gap."""

    def __init__(self, dim: int = EMBED_DIM):
        self.dim = dim
        self.text_centroid = np.zeros(dim, dtype=np.float32)
        self.image_centroid = np.zeros(dim, dtype=np.float32)
        self.fitted = False

    def fit(self, text_vectors: np.ndarray, image_vectors: np.ndarray) -> None:
        self.text_centroid = np.mean(text_vectors, axis=0)
        self.image_centroid = np.mean(image_vectors, axis=0)
        self.fitted = True

    def transform_text(self, text_vectors: np.ndarray) -> np.ndarray:
        if not self.fitted:
            return l2_normalize(text_vectors)
        return l2_normalize(text_vectors - self.text_centroid)

    def transform_image(self, image_vectors: np.ndarray) -> np.ndarray:
        if not self.fitted:
            return l2_normalize(image_vectors)
        return l2_normalize(image_vectors - self.image_centroid)


# =====================================================================
# 3. ColPali Multi-Vector Late Interaction Engine (MaxSim)
# =====================================================================
def quantize_int8(vectors: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    max_vals = np.max(np.abs(vectors), axis=-1, keepdims=True)
    scales = np.maximum(max_vals / 127.0, 1e-12)
    quantized = np.clip(np.round(vectors / scales), -127, 127).astype(np.int8)
    return quantized, scales.squeeze(axis=-1)


def colpali_maxsim_quantized(
    query_tokens: np.ndarray,
    doc_patches_int8: np.ndarray,
    doc_scales: np.ndarray,
) -> float:
    """Late interaction scoring: Sum_i max_j <q_i, d_j>."""
    int_sims = np.dot(query_tokens, doc_patches_int8.T)  # (N_q, N_p)
    float_sims = int_sims * doc_scales[np.newaxis, :]
    return float(np.sum(np.max(float_sims, axis=1)))


# =====================================================================
# 4. Composed Multimodal Retrieval
# =====================================================================
def composed_query(
    ref_image: np.ndarray,
    mod_text: np.ndarray,
    alpha: float = 1.2,
) -> np.ndarray:
    return l2_normalize(ref_image + alpha * mod_text)


# =====================================================================
# 5. Production FinOps Token Accounting & Guardrails
# =====================================================================
@dataclass
class MultimodalResourceEstimate:
    num_text_chars: int = 0
    num_images: int = 0
    image_resolution_low: bool = False
    audio_duration_seconds: float = 0.0
    video_duration_seconds: float = 0.0
    video_fps: float = 1.0

    def calculate_tokens(self) -> dict[str, int]:
        # Text: ~4 chars per token
        text_tokens = int(math.ceil(self.num_text_chars / 4.0))

        # Images: 258 tokens (standard) vs 66 tokens (low-res)
        tokens_per_img = 66 if self.image_resolution_low else 258
        image_tokens = self.num_images * tokens_per_img

        # Audio: 32 tokens per second
        audio_tokens = int(math.ceil(self.audio_duration_seconds * 32.0))

        # Video: 1 fps default ~ 263 tokens/second (video frame + audio)
        video_tokens = int(math.ceil(self.video_duration_seconds * (self.video_fps * tokens_per_img + 32.0)))

        total = text_tokens + image_tokens + audio_tokens + video_tokens
        return {
            "text_tokens": text_tokens,
            "image_tokens": image_tokens,
            "audio_tokens": audio_tokens,
            "video_tokens": video_tokens,
            "total_tokens": total,
        }

    def estimate_cost_usd(self, price_per_1m_input: float = 0.15) -> float:
        tokens = self.calculate_tokens()["total_tokens"]
        return float((tokens / 1_000_000.0) * price_per_1m_input)


# =====================================================================
# Studio Orchestrator
# =====================================================================
@dataclass
class DocumentPage:
    doc_id: str
    title: str
    patches_int8: np.ndarray
    scales: np.ndarray
    mean_vector: np.ndarray
    metadata: dict[str, str] = field(default_factory=dict)


class MultimodalStudio:
    """Enterprise Multimodal Search Studio coordinating voice, visual documents, and cost guards."""

    def __init__(self, dim: int = EMBED_DIM):
        self.dim = dim
        self.normalizer = ModalityGapNormalizer(dim=dim)
        self.catalog: list[DocumentPage] = []

    def index_document(
        self,
        doc_id: str,
        title: str,
        raw_patches: np.ndarray,
        metadata: dict[str, str] | None = None,
    ) -> None:
        centered_patches = self.normalizer.transform_image(raw_patches)
        q_int8, scales = quantize_int8(centered_patches)
        mean_vec = l2_normalize(centered_patches.mean(axis=0))
        self.catalog.append(
            DocumentPage(
                doc_id=doc_id,
                title=title,
                patches_int8=q_int8,
                scales=scales,
                mean_vector=mean_vec,
                metadata=metadata or {},
            )
        )

    def search_voice_or_text(
        self,
        query_tokens: np.ndarray,
        top_k: int = 3,
    ) -> list[tuple[DocumentPage, float]]:
        centered_q = self.normalizer.transform_text(query_tokens)
        scored = []
        for doc in self.catalog:
            score = colpali_maxsim_quantized(centered_q, doc.patches_int8, doc.scales)
            scored.append((doc, score))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored[:top_k]


# =====================================================================
# Verification and Demonstration Runner
# =====================================================================
def main() -> None:
    print("=== Folder 20 Mini-Project: Enterprise Multimodal Search Studio ===")

    # 1. Voice Query Pipeline: Synthesize audio utterance -> log-Mel -> CTC decode
    t = np.linspace(0, 0.2, int(SAMPLE_RATE * 0.2), endpoint=False)
    synthetic_audio = (np.sin(2.0 * np.pi * 350.0 * t) + 0.3 * np.sin(2.0 * np.pi * 1200.0 * t)).astype(np.float32)
    spec = extract_log_mel_spectrogram(synthetic_audio)
    print(f"1. Audio Log-Mel Spectrogram generated: shape {spec.shape} (Frames x N_Mels)")
    assert spec.shape[1] == 80, f"Expected 80 Mel channels, got {spec.shape[1]}"

    # CTC decode demonstration on voice token path
    spoken_tokens = [CHAR_TO_IDX["r"], CHAR_TO_IDX["e"], CHAR_TO_IDX["p"], CHAR_TO_IDX["o"], CHAR_TO_IDX["r"], CHAR_TO_IDX["t"]]
    ctc_transcription = ctc_decode([0, spoken_tokens[0], spoken_tokens[1], 0, spoken_tokens[2], spoken_tokens[3], spoken_tokens[4], spoken_tokens[5]])
    print(f"   Decoded Voice Query: '{ctc_transcription}'")
    assert ctc_transcription == "report"

    # 2. Studio indexing with Modality Gap Centering
    studio = MultimodalStudio(dim=EMBED_DIM)
    local_rng = np.random.default_rng(42)

    # Train normalizer on synthetic sample corpus
    txt_samples = local_rng.standard_normal((30, EMBED_DIM)).astype(np.float32)
    img_samples = local_rng.standard_normal((30, EMBED_DIM)).astype(np.float32) + 0.5  # Simulate gap offset
    studio.normalizer.fit(txt_samples, img_samples)

    # Index 5 visual document pages (e.g. 16 patches per page)
    for i in range(5):
        raw_p = local_rng.standard_normal((16, EMBED_DIM)).astype(np.float32)
        studio.index_document(
            doc_id=f"doc_{i}",
            title=f"Enterprise Q{i+1} Document Report",
            raw_patches=raw_p,
            metadata={"quarter": f"Q{i+1}"},
        )
    print(f"2. Indexed {len(studio.catalog)} visual documents with int8 ColPali patches.")

    # 3. ColPali MaxSim Retrieval
    q_vecs = local_rng.standard_normal((3, EMBED_DIM)).astype(np.float32)
    results = studio.search_voice_or_text(q_vecs, top_k=2)
    print("3. Top Retrieved Documents via ColPali MaxSim:")
    for rank, (doc, score) in enumerate(results, 1):
        print(f"   Rank {rank}: {doc.title} (MaxSim Score = {score:.4f})")
    assert len(results) == 2

    # 4. Composed Multimodal Query
    ref_img = l2_normalize(local_rng.standard_normal(EMBED_DIM))
    mod_txt = l2_normalize(local_rng.standard_normal(EMBED_DIM))
    composed_vec = composed_query(ref_img, mod_txt, alpha=1.5)
    assert np.isclose(np.linalg.norm(composed_vec), 1.0)
    print("4. Composed Multimodal Query vector generated on unit hypersphere.")

    # 5. FinOps Cost Accounting Check
    estimate = MultimodalResourceEstimate(
        num_text_chars=2000,
        num_images=10,
        image_resolution_low=True,
        audio_duration_seconds=120.0,
        video_duration_seconds=60.0,
        video_fps=1.0,
    )
    tokens = estimate.calculate_tokens()
    cost = estimate.estimate_cost_usd()
    print("5. FinOps Token Accounting Breakdown:")
    print(f"   Text: {tokens['text_tokens']} · Images (low-res): {tokens['image_tokens']}")
    print(f"   Audio (120s): {tokens['audio_tokens']} · Video (60s @ 1fps): {tokens['video_tokens']}")
    print(f"   Total Tokens: {tokens['total_tokens']:,} · Est. Cost: ${cost:.5f} USD")
    assert tokens["total_tokens"] > 0
    assert cost < 0.05

    print("\n✅ Enterprise Multimodal Search Studio reference mini-project verified successfully!")


if __name__ == "__main__":
    main()
