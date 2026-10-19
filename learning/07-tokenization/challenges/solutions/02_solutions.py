"""Folder 07 · Notebook 02 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 07-tokenization/challenges/solutions/02_solutions.py

- Challenge 1 — From-Scratch Byte-Level BPE with Lossless Unicode Round-Trip Guarantee:
  Implement byte-level BPE trainer, encoder, and decoder with GPT-style regex pre-tokenization.
  Verify the 0-merge UTF-8 byte identity and prove lossless reconstruction across 1,000 seeded
  random Unicode strings spanning ASCII, accents, CJK, emoji, ZWJ sequences, and zero-width chars.
- Challenge 2 — Merge-Count Compression Monotonicity & Multilingual/Code Fertility Explosion:
  Verify that held-out bytes-per-token is monotonically non-decreasing as merge count increases.
  Demonstrate how training on English prose causes fertility to explode on Portuguese text
  and Python source code.
"""

import learnkit  # noqa: I001 (deliberately first: points caches at learning/.cache)

import random
import matplotlib
import regex
import tiktoken

matplotlib.use("Agg")
learnkit.seed_everything(42)

GPT_SPLIT_REGEX = regex.compile(
    r"""'s|'t|'re|'ve|'m|'ll|'d| ?\p{L}+| ?\p{N}+| ?[^\s\p{L}\p{N}]+|\s+(?!\S)|\s+"""
)


class ByteLevelBPE:
    """From-scratch byte-level Byte Pair Encoding tokenizer with regex pre-tokenization."""

    def __init__(self) -> None:
        # Initial 256 byte vocabulary
        self.vocab: dict[int, bytes] = {i: bytes([i]) for i in range(256)}
        # Merges map: (parent_id_1, parent_id_2) -> new_token_id
        self.merges: dict[tuple[int, int], int] = {}
        self.inverse_merges: dict[int, tuple[int, int]] = {}

    def train(self, text: str, num_merges: int = 100) -> None:
        """Train BPE merges sequentially by greedily merging the most frequent pair."""
        chunks = GPT_SPLIT_REGEX.findall(text)
        tokenized_chunks = [list(c.encode("utf-8")) for c in chunks]

        for i in range(num_merges):
            pair_counts: dict[tuple[int, int], int] = {}
            for chunk in tokenized_chunks:
                for j in range(len(chunk) - 1):
                    pair = (chunk[j], chunk[j + 1])
                    pair_counts[pair] = pair_counts.get(pair, 0) + 1

            if not pair_counts:
                break
            best_pair = max(pair_counts, key=pair_counts.get)
            if pair_counts[best_pair] < 2:
                # No pairs with frequency >= 2 left to merge
                break

            new_id = 256 + i
            self.merges[best_pair] = new_id
            self.inverse_merges[new_id] = best_pair
            self.vocab[new_id] = self.vocab[best_pair[0]] + self.vocab[best_pair[1]]

            # Substitute best_pair in each chunk
            new_chunks = []
            for chunk in tokenized_chunks:
                new_c = []
                j = 0
                while j < len(chunk):
                    if j < len(chunk) - 1 and (chunk[j], chunk[j + 1]) == best_pair:
                        new_c.append(new_id)
                        j += 2
                    else:
                        new_c.append(chunk[j])
                        j += 1
                new_chunks.append(new_c)
            tokenized_chunks = new_chunks

    def encode(self, text: str) -> list[int]:
        """Encode text into token IDs using regex pre-tokenization and learned merges."""
        chunks = GPT_SPLIT_REGEX.findall(text)
        all_tokens: list[int] = []

        for c in chunks:
            tokens = list(c.encode("utf-8"))
            while len(tokens) >= 2:
                pairs = [(tokens[i], tokens[i + 1]) for i in range(len(tokens) - 1)]
                # Find pair that was merged earliest (lowest new_id)
                mergeable = [
                    (self.merges[p], p, i) for i, p in enumerate(pairs) if p in self.merges
                ]
                if not mergeable:
                    break
                _, best_pair, _ = min(mergeable)
                new_id = self.merges[best_pair]

                new_tokens = []
                j = 0
                while j < len(tokens):
                    if j < len(tokens) - 1 and (tokens[j], tokens[j + 1]) == best_pair:
                        new_tokens.append(new_id)
                        j += 2
                    else:
                        new_tokens.append(tokens[j])
                        j += 1
                tokens = new_tokens
            all_tokens.extend(tokens)
        return all_tokens

    def decode(self, tokens: list[int]) -> str:
        """Decode token IDs back to a valid UTF-8 string."""
        raw_bytes = b"".join(self.vocab[t] for t in tokens)
        return raw_bytes.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: From-Scratch Byte-Level BPE & 1,000-String Unicode Round-Trip Verification
# ---------------------------------------------------------------------------------------------------------------------
def challenge_1() -> None:
    print("\n--- Challenge 1: Byte-Level BPE & 1,000 Unicode Strings Round-Trip ---")

    # 1. Verify 0-merge identity
    bpe_zero = ByteLevelBPE()
    test_str = "Hello 🌍! São Paulo — 日本語 & \u200b zero-width"
    tokens_zero = bpe_zero.encode(test_str)
    expected_bytes = list(test_str.encode("utf-8"))
    learnkit.check(
        tokens_zero == expected_bytes,
        f"0-merge tokens ({len(tokens_zero)}) exactly match UTF-8 byte stream ({len(expected_bytes)})",
    )
    learnkit.check(
        bpe_zero.decode(tokens_zero) == test_str,
        "0-merge decoder perfectly reconstructs original string",
    )

    # 2. Train BPE on representative text slice (Tiny Shakespeare or docs)
    corpus = learnkit.data.load_tiny_shakespeare()[:30_000]
    bpe = ByteLevelBPE()
    bpe.train(corpus, num_merges=150)
    print(f"Trained BPE with {len(bpe.merges)} learned merges (vocab size {len(bpe.vocab)})")

    # 3. 1,000 Seeded Random Unicode String Round-Trip Property Test
    rng = random.Random(42)  # noqa: S311
    chars = (
        [chr(i) for i in range(32, 127)]  # ASCII
        + ["\n", "\t", " "]
        + [chr(i) for i in range(0x00C0, 0x00FF)]  # Latin accents
        + [chr(i) for i in range(0x4E00, 0x4E40)]  # CJK ideographs
        + ["😀", "🚀", "🔥", "🎉", "🧠", "👨‍👩‍👧‍👦", "🏳️‍🌈"]  # Single & ZWJ emoji
        + ["\u0300", "\u0301", "\u0302"]  # Combining diacritics
        + ["\u200B", "\u200C", "\u200D", "\uFEFF"]  # Zero-width spaces & joiners
    )

    round_trip_failures = 0
    for _ in range(1000):
        length = rng.randint(1, 25)
        probe = "".join(rng.choice(chars) for _ in range(length))
        enc = bpe.encode(probe)
        dec = bpe.decode(enc)
        if dec != probe:
            round_trip_failures += 1

    learnkit.check(
        round_trip_failures == 0,
        "Lossless round-trip verified on 1,000 random Unicode strings (0 failures / 1,000 trials)",
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Compression Monotonicity & English-Only Fertility Explosion
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    print("\n--- Challenge 2: Merge Compression Monotonicity & Fertility Explosion ---")

    # Load corpus
    full_corpus = learnkit.data.load_tiny_shakespeare()
    train_corpus = full_corpus[:25_000]
    held_out_text = full_corpus[25_000:35_000]
    held_out_bytes = len(held_out_text.encode("utf-8"))

    # Sweep merge counts
    merge_counts = [0, 20, 50, 100, 150]
    bytes_per_token_history = []

    print(f"Held-out test text: {held_out_bytes:,} bytes")
    print(f"{'Merges':>8} | {'Vocab':>8} | {'Tokens':>10} | {'Bytes/Token':>14} | {'Compression vs Raw':>18}")
    print("-" * 68)

    for n_m in merge_counts:
        bpe = ByteLevelBPE()
        if n_m > 0:
            bpe.train(train_corpus, num_merges=n_m)
        enc = bpe.encode(held_out_text)
        n_tok = len(enc)
        bpt = held_out_bytes / n_tok
        bytes_per_token_history.append(bpt)
        comp_ratio = held_out_bytes / n_tok
        print(f"{n_m:8d} | {len(bpe.vocab):8d} | {n_tok:10d} | {bpt:14.3f} | {comp_ratio:17.2f}x")

    # Monotonicity assertion: held-out bytes-per-token never decreases as merges are added
    for k in range(len(bytes_per_token_history) - 1):
        prev_bpt = bytes_per_token_history[k]
        next_bpt = bytes_per_token_history[k + 1]
        learnkit.check(
            next_bpt >= prev_bpt - 1e-6,
            f"Bytes-per-token must be monotonic non-decreasing ({prev_bpt:.3f} -> {next_bpt:.3f})",
        )

    # Compare with o200k_base
    enc_o200k = tiktoken.get_encoding("o200k_base")
    o200k_tokens = len(enc_o200k.encode(held_out_text, disallowed_special=()))
    o200k_bpt = held_out_bytes / o200k_tokens
    print(f"\nProduction tiktoken o200k_base: {o200k_tokens:,} tokens | {o200k_bpt:.3f} bytes/token")

    # Fertility comparison across domains
    # BPE trained only on English literature (Tiny Shakespeare)
    bpe_trained = ByteLevelBPE()
    bpe_trained.train(train_corpus, num_merges=120)

    # 1. English prose
    en_sample = "To be, or not to be, that is the question whether tis nobler in the mind to suffer."
    # 2. Portuguese technical sentence
    pt_sample = "Como configuro o cache explícito de contexto no Google ADK para instruções de sistema longas?"
    # 3. Python code snippet from repo
    py_sample = "def compute_attention(q: torch.Tensor, k: torch.Tensor) -> torch.Tensor:\n    return q @ k.T"

    def compute_fertility(text: str, tokenizer: ByteLevelBPE) -> tuple[float, float]:
        n_words = len(text.split())
        tokens = tokenizer.encode(text)
        fertility = len(tokens) / n_words
        bytes_per_token = len(text.encode("utf-8")) / len(tokens)
        return fertility, bytes_per_token

    fert_en, bpt_en = compute_fertility(en_sample, bpe_trained)
    fert_pt, bpt_pt = compute_fertility(pt_sample, bpe_trained)
    fert_py, bpt_py = compute_fertility(py_sample, bpe_trained)

    print("\nDomain Fertility Explosion Analysis (English-trained BPE, 120 merges):")
    print(f"English Prose:    Fertility = {fert_en:.2f} tokens/word | {bpt_en:.2f} bytes/token")
    print(f"Portuguese Text:  Fertility = {fert_pt:.2f} tokens/word | {bpt_pt:.2f} bytes/token")
    print(f"Python Code:      Fertility = {fert_py:.2f} tokens/word | {bpt_py:.2f} bytes/token")

    # Portuguese text and code have significantly higher fertility rates due to missing subword collocations
    learnkit.check(
        fert_pt > fert_en,
        f"Portuguese fertility ({fert_pt:.2f}) must be higher than English fertility ({fert_en:.2f})",
    )
    learnkit.check(
        fert_py > fert_en,
        f"Python code fertility ({fert_py:.2f}) must be higher than English fertility ({fert_en:.2f})",
    )


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 02 challenge solutions passed successfully.")
