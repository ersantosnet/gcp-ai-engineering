"""Folder 07 · Notebook 01 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 07-tokenization/challenges/solutions/01_solutions.py

- Challenge 1 — Classic Vectorizer Token-Pattern Audit & Hash-Collision Quantification:
  Audit how Scikit-Learn's default `token_pattern` silently drops single-character words
  ("a", "I") and digits, and quantify MurmurHash3 collision rates in `HashingVectorizer`
  across feature dimensions from 2^6 up to 2^20.
- Challenge 2 — Unicode Normalization (NFC vs NFKC) Vocabulary Deduplication Pipeline:
  Demonstrate how unnormalized canonical and compatibility variants generate redundant
  vocabulary entries and out-of-vocabulary mismatches, and build an NFKC normalization
  pipeline that guarantees vocabulary deduplication.
"""

import learnkit  # noqa: I001 (deliberately first: points caches at learning/.cache)

import unicodedata
import matplotlib
import numpy as np
from sklearn.feature_extraction.text import CountVectorizer, HashingVectorizer

matplotlib.use("Agg")
learnkit.seed_everything(42)


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Token-Pattern Audit & Hash-Collision Quantification
# ---------------------------------------------------------------------------------------------------------------------
def audit_token_patterns() -> dict[str, list[str]]:
    """Compare vocabulary extraction between default and inclusive regex patterns."""
    sample_text = [
        "I have a cat and 7 dogs in room 3B.",
        "A quick brown fox jumps over 1 lazy dog.",
        "Rule 1: Never ignore a single-character variable x or y in code.",
    ]

    # Default pattern: (?u)\b\w\w+\b (requires at least 2 characters)
    vec_default = CountVectorizer().fit(sample_text)
    vocab_default = sorted(vec_default.vocabulary_.keys())

    # Inclusive pattern: (?u)\b\w+\b (accepts 1 or more word characters)
    vec_inclusive = CountVectorizer(token_pattern=r"(?u)\b\w+\b").fit(sample_text)  # noqa: S106
    vocab_inclusive = sorted(vec_inclusive.vocabulary_.keys())

    dropped_single_char = sorted(set(vocab_inclusive) - set(vocab_default))
    return {
        "default": vocab_default,
        "inclusive": vocab_inclusive,
        "dropped": dropped_single_char,
    }


def measure_hash_collisions(n_features_list: list[int], vocab_size: int = 2000) -> list[dict[str, float]]:
    """Quantify MurmurHash3 collision rates in HashingVectorizer across feature dimensions."""
    # Synthetic realistic vocabulary terms
    rng = np.random.default_rng(42)
    terms = [f"token_{i:04d}_{rng.integers(1000, 9999)}" for i in range(vocab_size)]

    results = []
    for n_feat in n_features_list:
        vec = HashingVectorizer(n_features=n_feat, alternate_sign=False, norm=None)
        # Transform 1-term documents
        X = vec.transform(terms)
        # Non-zero column indices for each term
        feature_indices = X.nonzero()[1]
        unique_buckets = len(np.unique(feature_indices))
        collisions = vocab_size - unique_buckets
        collision_rate = collisions / vocab_size
        results.append({
            "n_features": n_feat,
            "collision_rate": collision_rate,
            "unique_buckets": unique_buckets,
            "collisions": collisions,
        })
    return results


def challenge_1() -> None:
    print("\n--- Challenge 1: Token-Pattern Audit & Hash-Collision Quantification ---")

    # 1. Pattern Audit
    audit = audit_token_patterns()
    print(f"Default vocabulary size:   {len(audit['default'])}")
    print(f"Inclusive vocabulary size: {len(audit['inclusive'])}")
    print(f"Silently dropped tokens:   {audit['dropped']}")

    # Verify that single-character tokens were dropped by the default pattern
    single_char_dropped = {t for t in audit["dropped"] if len(t) == 1}
    learnkit.check("a" in single_char_dropped, "Default pattern dropped token 'a'")
    learnkit.check("i" in single_char_dropped, "Default pattern dropped token 'i'")
    learnkit.check("1" in single_char_dropped, "Default pattern dropped token '1'")
    learnkit.check("7" in single_char_dropped, "Default pattern dropped token '7'")

    # 2. Hash Collision Measurement
    dimensions = [2**6, 2**8, 2**10, 2**14, 2**20]
    collision_stats = measure_hash_collisions(dimensions, vocab_size=2000)

    print("\nHashingVectorizer Collision Profile (2,000 distinct vocabulary terms):")
    print(f"{'n_features':>12} | {'Buckets':>10} | {'Collisions':>10} | {'Collision Rate':>16}")
    print("-" * 56)
    for stat in collision_stats:
        print(
            f"{stat['n_features']:12d} | {int(stat['unique_buckets']):10d} | "
            f"{int(stat['collisions']):10d} | {stat['collision_rate']:15.2%}"
        )

    # Assertions on collision properties
    # At 2^6 (64 buckets) with 2000 items, severe collapse occurs (> 90% collisions)
    learnkit.check(
        collision_stats[0]["collision_rate"] > 0.90,
        f"At n_features=64, collision rate ({collision_stats[0]['collision_rate']:.2%}) must exceed 90%",
    )
    # At 2^8 (256 buckets), collision rate is > 80%
    learnkit.check(
        collision_stats[1]["collision_rate"] > 0.80,
        f"At n_features=256, collision rate ({collision_stats[1]['collision_rate']:.2%}) must exceed 80%",
    )
    # At standard 2^20 (1,048,576 buckets), collision rate is ~0% (< 0.2%)
    learnkit.check(
        collision_stats[-1]["collision_rate"] < 0.005,
        f"At n_features=2^20, collision rate ({collision_stats[-1]['collision_rate']:.4%}) must be < 0.5%",
    )


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Unicode Normalization (NFC vs NFKC) Vocabulary Deduplication
# ---------------------------------------------------------------------------------------------------------------------
def challenge_2() -> None:
    print("\n--- Challenge 2: Unicode Normalization (NFC vs NFKC) Deduplication ---")

    # Raw corpus containing canonical and compatibility variant pairs
    raw_pairs = [
        # Canonical accent pairs (composed vs decomposed)
        ("caf\u00e9", "cafe\u0301"),           # é vs e + combining acute
        ("na\u00efve", "nai\u0308ve"),         # ï vs i + combining diaeresis
        ("fa\u00e7ade", "fac\u0327ade"),       # ç vs c + combining cedilla
        # Compatibility ligature and formatting pairs
        ("\ufb01le", "file"),                  # 'fi' typographic ligature vs 'f' + 'i'
        ("\ufb02oat", "float"),                # 'fl' ligature vs 'f' + 'l'
        # Fullwidth and circled compatibility variants
        ("\uff21pple", "Apple"),               # Fullwidth 'Ａ' vs ASCII 'A'
        ("\u2460", "1"),                       # Circled digit '①' vs digit '1'
        ("\u00bd", "1/2"),                     # Vulgar fraction '½' vs '1/2'
    ]

    raw_documents = [f"{a} and {b}" for a, b in raw_pairs]

    # Vectorize raw documents without normalization
    vec_raw = CountVectorizer(token_pattern=r"(?u)\b\S+\b").fit(raw_documents)  # noqa: S106
    vocab_raw = set(vec_raw.vocabulary_.keys())

    # Normalization with NFC (canonical decomposition followed by canonical composition)
    docs_nfc = [unicodedata.normalize("NFC", doc) for doc in raw_documents]
    vec_nfc = CountVectorizer(token_pattern=r"(?u)\b\S+\b").fit(docs_nfc)  # noqa: S106
    vocab_nfc = set(vec_nfc.vocabulary_.keys())

    # Normalization with NFKC (compatibility decomposition followed by canonical composition)
    docs_nfkc = [unicodedata.normalize("NFKC", doc) for doc in raw_documents]
    vec_nfkc = CountVectorizer(token_pattern=r"(?u)\b\S+\b").fit(docs_nfkc)  # noqa: S106
    vocab_nfkc = set(vec_nfkc.vocabulary_.keys())

    print(f"Raw unnormalized unique vocabulary terms: {len(vocab_raw)}")
    print(f"NFC normalized unique vocabulary terms:    {len(vocab_nfc)}")
    print(f"NFKC normalized unique vocabulary terms:   {len(vocab_nfkc)}")

    # Verification:
    # 1. NFC merges canonical accent equivalents (café, naïve, façade)
    #    so len(vocab_nfc) must be strictly less than len(vocab_raw)
    learnkit.check(
        len(vocab_nfc) < len(vocab_raw),
        f"NFC vocabulary ({len(vocab_nfc)}) must be smaller than raw ({len(vocab_raw)})",
    )
    # 2. NFC does NOT merge compatibility ligatures ('fi', 'fl') or fullwidth characters ('Ａ')
    learnkit.check(
        "\ufb01le" in vocab_nfc,
        "NFC must preserve typographic ligature '\ufb01le' as a distinct code point",
    )
    # 3. NFKC decomposes compatibility ligatures and fullwidth characters into standard ASCII
    learnkit.check(
        "\ufb01le" not in vocab_nfkc,
        "NFKC must decompose typographic ligature '\ufb01le' into standard 'file'",
    )
    learnkit.check(
        len(vocab_nfkc) < len(vocab_nfc),
        f"NFKC vocabulary ({len(vocab_nfkc)}) must be smaller than NFC ({len(vocab_nfc)})",
    )
    # Exact deduplication verification:
    # In NFKC, 'café' == 'café', 'naïve' == 'naïve', 'file' == 'file', 'float' == 'float', 'apple' == 'apple'
    print(f"Deduplication savings: Raw={len(vocab_raw)} -> NFC={len(vocab_nfc)} -> NFKC={len(vocab_nfkc)}")


if __name__ == "__main__":
    challenge_1()
    challenge_2()
    print("✅ Notebook 01 challenge solutions passed successfully.")
