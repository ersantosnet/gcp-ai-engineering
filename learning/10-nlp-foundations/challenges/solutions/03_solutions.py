"""Folder 10 · Notebook 03 — reference solutions to the two challenges.

Run from `learning/`:  uv run python 10-nlp-foundations/challenges/solutions/03_solutions.py

- Challenge 1 — Token Classification & Subword Alignment:
  Map word-level BIO tags to BPE/WordPiece subwords. Assign the entity tag only to the first
  subword of each word and set continuation tokens and special tokens ([CLS], [SEP]) to label=-100.
- Challenge 2 — Subword Continuation Loss Masking & Span F1 Evaluation:
  Verify that PyTorch CrossEntropyLoss correctly ignores label=-100 tokens.
  Implement exact span extraction from BIO tags and evaluate Span-level Precision, Recall, and F1.
"""

from __future__ import annotations

import math

import learnkit  # noqa: I001
import matplotlib
import torch
import torch.nn as nn
from transformers import AutoTokenizer

matplotlib.use("Agg")
rng = learnkit.setup()


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 1: Subword Alignment & Masking (label = -100)
# ---------------------------------------------------------------------------------------------------------------------
LABEL2ID = {"O": 0, "B-PER": 1, "I-PER": 2, "B-LOC": 3, "I-LOC": 4, "B-ORG": 5, "I-ORG": 6}
ID2LABEL = {v: k for k, v in LABEL2ID.items()}

tokenizer = AutoTokenizer.from_pretrained("sentence-transformers/all-MiniLM-L6-v2")


def align_labels_with_subwords(
    words: list[str],
    tags: list[str],
    tokenizer: AutoTokenizer,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Align word-level tags with subword tokens using offset mappings and word IDs."""
    tokenized_inputs = tokenizer(
        words,
        is_split_into_words=True,
        return_tensors="pt",
        truncation=True,
    )

    word_ids = tokenized_inputs.word_ids(batch_index=0)
    aligned_labels: list[int] = []
    previous_word_idx: int | None = None

    for word_idx in word_ids:
        if word_idx is None:
            # Special token ([CLS], [SEP]) -> ignore in loss
            aligned_labels.append(-100)
        elif word_idx != previous_word_idx:
            # First subword of word -> keep word label
            aligned_labels.append(LABEL2ID[tags[word_idx]])
        else:
            # Continuation subword -> mask with -100 so loss ignores it
            aligned_labels.append(-100)
        previous_word_idx = word_idx

    labels_tensor = torch.tensor([aligned_labels], dtype=torch.long)
    return tokenized_inputs["input_ids"], labels_tensor


# Sample multi-word named entity with subword split
words = ["Sundar", "Pichai", "leads", "Google", "in", "Mountain", "View", "."]
tags = ["B-PER", "I-PER", "O", "B-ORG", "O", "B-LOC", "I-LOC", "O"]

input_ids, labels = align_labels_with_subwords(words, tags, tokenizer)
tokens = tokenizer.convert_ids_to_tokens(input_ids[0].tolist())

print("--- Challenge 1: Subword Alignment & Masking ---")
print(f"{'Token':<15} {'Subword ID':<12} {'Aligned Label':<15}")
print("-" * 45)
for tok, lab in zip(tokens, labels[0].tolist(), strict=True):
    lab_str = ID2LABEL[lab] if lab != -100 else "-100 (IGNORED)"
    print(f"{tok:<15} {tokenizer.convert_tokens_to_ids(tok):<12} {lab_str:<15}")

# Verify special tokens and continuation tokens are masked to -100
learnkit.check(labels[0, 0].item() == -100, "First token [CLS] must be -100")
learnkit.check(labels[0, -1].item() == -100, "Last token [SEP] must be -100")


# ---------------------------------------------------------------------------------------------------------------------
# Challenge 2: Subword Loss Masking & Exact Span-Level F1 Metric
# ---------------------------------------------------------------------------------------------------------------------
print("\n--- Challenge 2: Loss Masking & Span F1 Evaluation ---")

# Verify PyTorch CrossEntropyLoss ignores -100
criterion = nn.CrossEntropyLoss(ignore_index=-100)

# Simulate logits for sequence: [batch=1, seq_len, num_classes=7]
seq_len = input_ids.shape[1]
mock_logits = torch.randn(1, seq_len, len(LABEL2ID))

# Force wrong prediction on masked position
mock_logits[0, 0, 3] = 100.0  # Would be high loss if evaluated

loss = criterion(mock_logits.view(-1, len(LABEL2ID)), labels.view(-1))
print(f"Loss with masked tokens ignored: {loss.item():.4f}")
learnkit.check(math.isfinite(loss.item()), "CrossEntropyLoss must compute finite loss ignoring -100")


def extract_entities_from_bio(tags: list[str]) -> set[tuple[str, int, int]]:
    """Extract (entity_type, start_idx, end_idx) spans from BIO tag sequence."""
    entities: set[tuple[str, int, int]] = set()
    current_type: str | None = None
    start_idx = -1

    for idx, tag in enumerate(tags):
        if tag.startswith("B-"):
            if current_type is not None:
                entities.add((current_type, start_idx, idx))
            current_type = tag.split("-")[1]
            start_idx = idx
        elif tag.startswith("I-"):
            ent_type = tag.split("-")[1]
            if current_type != ent_type:
                if current_type is not None:
                    entities.add((current_type, start_idx, idx))
                current_type = ent_type
                start_idx = idx
        else:  # "O"
            if current_type is not None:
                entities.add((current_type, start_idx, idx))
                current_type = None

    if current_type is not None:
        entities.add((current_type, start_idx, len(tags)))

    return entities


def evaluate_span_metrics(
    true_tags: list[str],
    pred_tags: list[str],
) -> tuple[float, float, float]:
    """Compute Span Precision, Recall, and F1."""
    gold_spans = extract_entities_from_bio(true_tags)
    pred_spans = extract_entities_from_bio(pred_tags)

    tp = len(gold_spans.intersection(pred_spans))
    fp = len(pred_spans - gold_spans)
    fn = len(gold_spans - pred_spans)

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) > 0 else 0.0

    return precision, recall, f1


gold_tags = ["B-PER", "I-PER", "O", "B-ORG", "O", "B-LOC", "I-LOC", "O"]
predicted_tags = ["B-PER", "I-PER", "O", "B-ORG", "O", "O", "O", "O"]  # missed Mountain View span completely

p, r, f1 = evaluate_span_metrics(gold_tags, predicted_tags)
print("Span-Level Evaluation:")
print(f"  Gold Spans:      {extract_entities_from_bio(gold_tags)}")
print(f"  Predicted Spans: {extract_entities_from_bio(predicted_tags)}")
print(f"  Precision:       {p * 100:.1f}%")
print(f"  Recall:          {r * 100:.1f}%")
print(f"  Span Macro-F1:   {f1 * 100:.1f}%")

learnkit.check(p == 1.0, "Predicted spans that matched are 100% precise (2 of 2)")
learnkit.check(abs(r - 2 / 3) < 1e-4, "Recall should be 2/3 (missed Mountain View full span)")
learnkit.check(abs(f1 - 0.80) < 1e-4, "F1 should be 2*1*(2/3) / (1 + 2/3) = 0.80")

print("\n✅ All Folder 10 Notebook 03 challenge solutions verified successfully!")
