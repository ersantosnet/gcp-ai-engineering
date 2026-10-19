"""Tests for learnkit.data: synthetic generators are deterministic and only use reserved ranges."""

from __future__ import annotations

import re

import learnkit
import pandas as pd
import pytest
from learnkit import data

PHONE_RE = re.compile(r"\(\d{3}\) 555-01\d{2}")


def test_support_tickets_are_deterministic_and_well_formed():
    a = data.make_support_tickets(300, seed=1)
    b = data.make_support_tickets(300, seed=1)
    pd.testing.assert_frame_equal(a, b)
    assert len(a) == 300
    expected = {"ticket_id", "created_at", "customer_id", "channel", "product", "plan", "text", "intent",
                "complexity", "priority", "sentiment", "resolution_minutes", "escalated", "contains_pii"}
    assert expected <= set(a.columns)
    assert a["intent"].nunique() == 8
    assert set(a["complexity"]) == {"simple", "moderate", "complex"}
    assert a["ticket_id"].is_unique
    assert a["customer_id"].value_counts().max() > 1  # repeat customers → group leakage lessons
    assert a["created_at"].is_monotonic_increasing
    assert not data.make_support_tickets(300, seed=2)["text"].equals(a["text"])


def test_support_ticket_pii_only_uses_reserved_ranges():
    df = data.make_support_tickets(400, seed=3, pii_rate=1.0, typo_rate=0.0)
    assert df["contains_pii"].all()
    text = " ".join(df["text"])
    domains = re.findall(r"[\w.]+@([\w.]+)", text)
    assert domains
    assert all(d.startswith("example.") for d in domains)
    assert PHONE_RE.search(text)


def test_pii_spans_point_at_the_right_text():
    samples = data.make_pii_samples(200, seed=0)
    labels = set()
    for sample in samples:
        for start, end, label in sample["spans"]:
            fragment = sample["text"][start:end]
            labels.add(label)
            if label == "EMAIL":
                assert "@example." in fragment
            elif label == "CREDIT_CARD":
                assert data.luhn_valid(fragment)
            elif label == "IP_ADDRESS":
                assert fragment.startswith(("192.0.2.", "198.51.100.", "203.0.113."))
            elif label == "PHONE":
                assert PHONE_RE.fullmatch(fragment)
            elif label == "PERSON":
                assert fragment.istitle()
    assert labels == {"PERSON", "EMAIL", "PHONE", "CREDIT_CARD", "IP_ADDRESS"}
    assert any(not s["spans"] for s in samples)  # hard negatives exist


def test_luhn_checksum():
    assert data.luhn_valid("4111 1111 1111 1111")
    assert data.luhn_valid("3782-822463-10005")
    assert not data.luhn_valid("4111 1111 1111 1112")
    assert not data.luhn_valid("1234")


def test_web_corpus_has_scorable_ground_truth():
    df = data.make_web_corpus(600, seed=0)
    assert len(df) == 600
    assert df["doc_id"].is_unique
    kinds = {"clean", "near_duplicate", "exact_duplicate", "boilerplate_heavy", "spam", "code", "foreign",
             "too_short", "pii_leak"}
    assert set(df["kind"]) == kinds
    duplicated = df["text"].duplicated(keep=False)
    assert duplicated[df["kind"] == "exact_duplicate"].all()
    assert (df.loc[df["kind"] == "foreign", "lang"] != "en").all()
    pd.testing.assert_frame_equal(df, data.make_web_corpus(600, seed=0))


def test_download_rejects_non_https_urls():
    with pytest.raises(ValueError, match="https"):
        data.download("http://example.com/file.txt")
    with pytest.raises(ValueError, match="https"):
        data.download("file:///etc/hostname")


def test_download_reuses_cached_files_and_verifies_checksums(tmp_path, monkeypatch):
    monkeypatch.setattr(learnkit.paths, "DOWNLOADS_DIR", tmp_path)
    target = tmp_path / "files" / "x.txt"
    target.parent.mkdir(parents=True)
    target.write_text("hello", encoding="utf-8")
    # A cached file is returned without touching the network (.invalid never resolves).
    assert data.download("https://example.invalid/x.txt") == target
    assert data.download("https://example.invalid/x.txt", sha256=data.sha256_file(target)) == target
    # A checksum mismatch forces a re-download, which fails cleanly offline.
    with pytest.raises(RuntimeError, match="place the file"):
        data.download("https://example.invalid/x.txt", sha256="0" * 64)
    assert not (tmp_path / "files" / "x.txt.part").exists()


def test_hf_cached_is_false_for_unknown_repo_and_never_needs_network():
    assert data.hf_cached("learnkit-tests/definitely-not-a-real-repo") is False


@pytest.mark.skipif(not data.hf_cached("sentence-transformers/all-MiniLM-L6-v2"),
                    reason="MiniLM not prefetched (run shared/tools/prefetch.py --folders 03)")
def test_sentence_encoder_loads_offline_and_normalizes():
    model = data.load_sentence_encoder()
    emb = model.encode(["refund my order", "I want my money back"], normalize_embeddings=True)
    assert emb.shape == (2, 384)
    assert abs(float((emb[0] ** 2).sum()) - 1.0) < 1e-5


def _fake_archive(path, members):
    import zipfile

    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as zf:
        for name in members:
            zf.writestr(name, b"jpeg bytes")


def test_load_hymenoptera_extracts_once_into_place(tmp_path, monkeypatch):
    monkeypatch.setattr(learnkit.paths, "DOWNLOADS_DIR", tmp_path)
    _fake_archive(tmp_path / "images" / "hymenoptera_data.zip",
                  ["hymenoptera_data/train/ants/a.jpg", "hymenoptera_data/train/bees/b.jpg",
                   "hymenoptera_data/val/ants/c.jpg", "hymenoptera_data/val/bees/d.jpg"])
    root = data.load_hymenoptera()
    assert root == tmp_path / "images" / "hymenoptera_data"
    assert sorted(p.name for p in (root / "train").iterdir()) == ["ants", "bees"]
    assert data.load_hymenoptera() == root  # second call: already extracted
    assert [p.name for p in (tmp_path / "images").iterdir() if p.name.startswith(".hymenoptera-")] == []


def test_load_hymenoptera_rejects_path_traversal(tmp_path, monkeypatch):
    monkeypatch.setattr(learnkit.paths, "DOWNLOADS_DIR", tmp_path)
    _fake_archive(tmp_path / "images" / "hymenoptera_data.zip", ["hymenoptera_data/train/a.jpg", "../evil.txt"])
    with pytest.raises(ValueError, match="Unsafe path"):
        data.load_hymenoptera()
    assert not (tmp_path / "evil.txt").exists()


def test_repo_corpus_snapshot_is_consistent_and_scrubbed():
    import hashlib
    import json

    from learnkit.paths import LEARNING_ROOT

    docs = data.load_repo_corpus("docs")
    code = data.load_repo_corpus("code")
    assert len(docs) >= 15 and len(code) >= 10
    manifest = json.loads((LEARNING_ROOT / "shared" / "fixtures" / "corpus" / "MANIFEST.json").read_text())
    secret_like = re.compile(
        r"AIza[0-9A-Za-z_\-]{35}|ya29\.[0-9A-Za-z_\-]{10,}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
        r"|@[A-Za-z0-9\-]+\.iam\.gserviceaccount\.com|qwiklabs-gcp-"
    )
    for kind, rows in (("docs", docs), ("code", code)):
        assert [r["path"] for r in rows] == sorted(r["path"] for r in rows)
        assert manifest[kind]["files"] == len(rows)
        assert manifest[kind]["bytes"] == sum(r["n_bytes"] for r in rows)
        for r in rows:
            assert set(r) == {"path", "title", "kind", "n_bytes", "sha256", "text"} and r["kind"] == kind
            assert hashlib.sha256(r["text"].encode("utf-8")).hexdigest() == r["sha256"] == manifest[kind]["sha256"][r["path"]]
            assert not secret_like.search(r["text"]), r["path"]
    assert all(r["path"].endswith("README.md") for r in docs)
    assert all(r["path"].endswith(".py") for r in code)
    with pytest.raises(ValueError, match="kind must be one of"):
        data.load_repo_corpus("images")
