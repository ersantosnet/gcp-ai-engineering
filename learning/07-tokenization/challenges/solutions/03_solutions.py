"""Folder 07 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 07-tokenization/challenges/solutions/03_solutions.py

- Challenge 1 — Subword Mechanics: WordPiece Likelihood Scorer, Unigram Viterbi & HF ByteLevel BPE:
  Implement WordPiece likelihood-ratio merge scoring and greedy longest-match tokenizer;
  implement Unigram LM Viterbi dynamic programming segmenter; and verify Hugging Face
  `ByteLevel` BPE round-trip lossless reconstruction across 1,000 random Unicode strings.
- Challenge 2 — Cross-Tokenizer Zoo Benchmark & Megatron-LM Parameter/FLOP Scaling:
  Benchmark fertility, bytes-per-token, and compression across 6 production tokenizers
  (`gpt2`, `bert-base-uncased`, `t5-small`, `xlm-roberta-base`, `Qwen2.5-0.5B-Instruct`,
  and `o200k_base`) on English, multilingual, and code text; calculate embedding parameter
  and LM-head FLOP scaling across vocabulary sizes.
"""

import learnkit  # noqa: I001 (deliberately first: points caches at learning/.cache)

import math
import random
import matplotlib
import tiktoken
from tokenizers import Tokenizer, decoders, models, pre_tokenizers, trainers

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: WordPiece Likelihood Scorer, Unigram Viterbi & HF ByteLevel BPE
# ---------------------------------------------------------------------------------------------------------------------
def wordpiece_score(pair: tuple[str, str], pair_count: int, count_a: int, count_b: int) -> float:
    """WordPiece likelihood-ratio score: count(AB) / (count(A) * count(B))."""
    if count_a <= 0 or count_b <= 0:
        return 0.0
    return float(pair_count) / (float(count_a) * float(count_b))


def wordpiece_tokenize_word(
    word: str, vocab: set[str], unk_token: str = "[UNK]"  # noqa: S107
) -> list[str]:
    """Greedy longest-match-first WordPiece tokenizer for a single word."""
    if not word:
        return []
    tokens: list[str] = []
    start = 0
    while start < len(word):
        end = len(word)
        matched = None
        while end > start:
            sub = word[start:end]
            token = sub if start == 0 else f"##{sub}"
            if token in vocab:
                matched = token
                break
            end -= 1
        if matched is None:
            return [unk_token]
        tokens.append(matched)
        start = end
    return tokens


def unigram_viterbi_segment(text: str, log_probs: dict[str, float], unk_penalty: float = -20.0) -> list[str]:
    """Segment a word into unigram subwords using Viterbi dynamic programming."""
    n = len(text)
    # dp[j] holds max log-probability for prefix text[:j]
    dp = [-float("inf")] * (n + 1)
    dp[0] = 0.0
    best_prev = [-1] * (n + 1)

    for i in range(n):
        if dp[i] == -float("inf"):
            continue
        for j in range(i + 1, n + 1):
            sub = text[i:j]
            score = log_probs.get(sub, unk_penalty)
            cand = dp[i] + score
            if cand > dp[j]:
                dp[j] = cand
                best_prev[j] = i

    # Backtrack path
    tokens = []
    curr = n
    while curr > 0:
        prev = best_prev[curr]
        if prev == -1:
            tokens.append(text[:curr])
            break
        tokens.append(text[prev:curr])
        curr = prev
    tokens.reverse()
    return tokens


def challenge_1() -> None:
    print("\n--- Challenge 1: Subword Mechanics (WordPiece, Unigram & HF ByteLevel BPE) ---")

    # 1. WordPiece Likelihood Scorer test
    # Common pair "th" in corpus vs rare pair "qx"
    score_th = wordpiece_score(("t", "h"), pair_count=1000, count_a=2000, count_b=1500)
    score_uncommon = wordpiece_score(("a", "b"), pair_count=10, count_a=5000, count_b=5000)
    print(f"WordPiece score ('t', 'h'): {score_th:.6f} | ('a', 'b'): {score_uncommon:.8f}")
    learnkit.check(score_th > score_uncommon, "WordPiece prioritizes high collocations over low collocations")

    # WordPiece Greedy Tokenizer test
    wp_vocab = {"un", "##believ", "##able", "token", "##ization", "pre", "##train", "##ing", "cat", "s"}
    toks_wp = wordpiece_tokenize_word("unbelievable", wp_vocab)
    print(f"WordPiece tokenized 'unbelievable': {toks_wp}")
    learnkit.check(toks_wp == ["un", "##believ", "##able"], "WordPiece segmented 'unbelievable' correctly")

    # 2. Unigram LM Viterbi test
    unigram_probs = {
        "un": math.log(0.15),
        "believ": math.log(0.08),
        "able": math.log(0.12),
        "unbeliev": math.log(0.01),  # rare full prefix
        "token": math.log(0.20),
        "ization": math.log(0.10),
    }
    toks_unigram = unigram_viterbi_segment("unbelievable", unigram_probs)
    print(f"Unigram Viterbi tokenized 'unbelievable': {toks_unigram}")
    learnkit.check(toks_unigram == ["un", "believ", "able"], "Unigram Viterbi found optimal segmentation")

    # 3. Hugging Face ByteLevel BPE Round-Trip Verification on 1,000 Unicode Strings
    print("\nTraining Hugging Face ByteLevel BPE tokenizer...")
    tok = Tokenizer(models.BPE())
    tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    tok.decoder = decoders.ByteLevel()
    trainer = trainers.BpeTrainer(
        vocab_size=400,
        initial_alphabet=pre_tokenizers.ByteLevel.alphabet(),
        show_progress=False,
    )
    training_sample = learnkit.data.load_tiny_shakespeare()[:20_000]
    tok.train_from_iterator([training_sample], trainer)

    rng = random.Random(42)  # noqa: S311
    chars = (
        [chr(i) for i in range(32, 127)]
        + ["\n", "\t", " "]
        + [chr(i) for i in range(0x00C0, 0x00FF)]
        + [chr(i) for i in range(0x4E00, 0x4E40)]
        + ["😀", "🚀", "🔥", "🎉", "🧠", "👨‍👩‍👧‍👦", "🏳️‍🌈"]
        + ["\u0300", "\u0301", "\u0302"]
        + ["\u200B", "\u200C", "\u200D", "\uFEFF"]
    )

    failures = 0
    for _ in range(1000):
        length = rng.randint(1, 25)
        probe = "".join(rng.choice(chars) for _ in range(length))
        enc = tok.encode(probe)
        dec = tok.decode(enc.ids)
        if dec != probe:
            failures += 1

    learnkit.check(
        failures == 0,
        "Hugging Face ByteLevel BPE round-trips 1,000 random Unicode strings with 0 errors",
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Cross-Tokenizer Zoo Benchmark & Megatron-LM Scaling
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    print("\n--- Challenge 2: Cross-Tokenizer Zoo Benchmark & Scaling Calculator ---")

    # Load Zoo tokenizers
    zoo: dict[str, dict] = {
        "gpt2": {"type": "tiktoken", "tok": tiktoken.get_encoding("gpt2"), "n_vocab": 50_257},
        "cl100k_base": {"type": "tiktoken", "tok": tiktoken.get_encoding("cl100k_base"), "n_vocab": 100_277},
        "o200k_base": {"type": "tiktoken", "tok": tiktoken.get_encoding("o200k_base"), "n_vocab": 200_019},
        "bert-base-uncased": {
            "type": "hf",
            "tok": learnkit.data.load_hf_tokenizer("google-bert/bert-base-uncased"),
            "n_vocab": 30_522,
        },
        "t5-small": {
            "type": "hf",
            "tok": learnkit.data.load_hf_tokenizer("google-t5/t5-small"),
            "n_vocab": 32_100,
        },
        "xlm-roberta-base": {
            "type": "hf",
            "tok": learnkit.data.load_hf_tokenizer("FacebookAI/xlm-roberta-base"),
            "n_vocab": 250_002,
        },
        "Qwen2.5-0.5B-Instruct": {
            "type": "hf",
            "tok": learnkit.data.load_hf_tokenizer("Qwen/Qwen2.5-0.5B-Instruct"),
            "n_vocab": 151_665,
        },
    }

    # Parallel multilingual sentence: English vs Portuguese vs Japanese
    samples = {
        "English": "Explain the difference between byte-level BPE, WordPiece, and SentencePiece Unigram tokenization.",
        "Portuguese": "Explique a diferença entre a tokenização byte-level BPE, WordPiece e SentencePiece Unigram.",
        "Japanese": "バイトレベルBPE、WordPiece、SentencePiece Unigramトークン化の違いを説明してください。",
        "Python Code": "def calculate_loss(logits: torch.Tensor, targets: torch.Tensor) -> float:\n    return F.cross_entropy(logits, targets).item()",
    }

    def count_tokens(tok_entry: dict, text: str) -> int:
        if tok_entry["type"] == "tiktoken":
            return len(tok_entry["tok"].encode(text, disallowed_special=()))
        return len(tok_entry["tok"].encode(text, add_special_tokens=False))

    print("\nZoo Benchmark: Token Counts Across Domains:")
    print(f"{'Tokenizer':<22} | {'Vocab':>8} | {'English':>8} | {'Portuguese':>10} | {'Japanese':>8} | {'Code':>8}")
    print("-" * 76)

    fertility_pt_vs_en: dict[str, float] = {}
    for name, entry in zoo.items():
        c_en = count_tokens(entry, samples["English"])
        c_pt = count_tokens(entry, samples["Portuguese"])
        c_ja = count_tokens(entry, samples["Japanese"])
        c_py = count_tokens(entry, samples["Python Code"])
        fertility_pt_vs_en[name] = c_pt / max(1, c_en)
        print(f"{name:<22} | {entry['n_vocab']:8,d} | {c_en:8d} | {c_pt:10d} | {c_ja:8d} | {c_py:8d}")

    # High-vocabulary modern tokenizers (o200k, XLM-R, Qwen) have significantly lower Portuguese/Japanese tax
    # than older English-centric GPT-2
    tax_gpt2 = fertility_pt_vs_en["gpt2"]
    tax_o200k = fertility_pt_vs_en["o200k_base"]
    print(f"\nPortuguese token tax vs English: GPT-2={tax_gpt2:.2f}x | o200k={tax_o200k:.2f}x")
    learnkit.check(
        tax_o200k < tax_gpt2,
        f"o200k_base Portuguese token tax ({tax_o200k:.2f}x) is lower than GPT-2 ({tax_gpt2:.2f}x)",
    )

    # 3. Vocabulary Parameter & FLOP Scaling Calculator
    print("\nVocabulary Scaling Analysis (d_model=2048, batch=4, seq_len=4096):")
    d_model = 2048
    b_size = 4
    s_len = 4096
    h_dim = d_model

    vocab_sizes = [32_000, 50_257, 51_200, 100_000, 200_000, 256_000]
    print(f"{'Vocab Size':>12} | {'Embed Params':>14} | {'LM Head FLOPs/Step':>20} | {'Megatron Padding':>18}")
    print("-" * 72)

    for v in vocab_sizes:
        # Embedding params = V * d_model
        embed_params = v * d_model
        # Tier 1 q12 Megatron formula: LM-head logits FLOPs = 6 * B * s * h * V
        lm_head_flops = 6.0 * b_size * s_len * h_dim * v
        # Megatron padding: pad V to next multiple of 1024
        padded_v = math.ceil(v / 1024) * 1024
        pad_note = f"{v} -> {padded_v}" if v != padded_v else f"{v} (Aligned)"
        print(f"{v:12,d} | {embed_params:14,d} | {lm_head_flops:20.3e} | {pad_note:>18}")

    # Verify Megatron padding on GPT-2 50,257 -> 51,200 (multiple of 1,024)
    gpt2_v = 50_257
    padded_gpt2 = math.ceil(gpt2_v / 1024) * 1024
    learnkit.check(padded_gpt2 == 51_200, "Megatron pads 50,257 to 51,200 for GEMM tensor-core efficiency")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 03 challenge solutions passed successfully.")
