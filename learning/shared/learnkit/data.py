"""Cached dataset loaders and deterministic synthetic datasets shared across folders.

Public downloads go to ``learning/.cache/downloads`` (see :mod:`learnkit.paths`) and are reused by
every notebook. Synthetic generators are pure functions of ``seed`` so results are reproducible
and no real personal data is ever involved:

* emails use the reserved ``example.com/.org/.net`` domains (RFC 2606),
* phone numbers use the fictional ``555-01xx`` range,
* IP addresses come from the documentation ranges in RFC 5737,
* card numbers are well-known public **test** numbers (Luhn-valid, never real accounts).
"""

from __future__ import annotations

import hashlib
import shutil
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd

from learnkit.paths import DOWNLOADS_DIR, download_path

__all__ = [
    "FASHION_MNIST_CLASSES",
    "HYMENOPTERA_URL",
    "REPO_CORPUS_KINDS",
    "TINY_SHAKESPEARE_URL",
    "download",
    "hf_cached",
    "load_fashion_mnist",
    "load_hf_config",
    "load_hf_tokenizer",
    "load_hymenoptera",
    "load_repo_corpus",
    "load_sentence_encoder",
    "load_tiny_shakespeare",
    "load_titanic",
    "luhn_valid",
    "make_pii_samples",
    "make_support_tickets",
    "make_web_corpus",
    "sha256_file",
]

TINY_SHAKESPEARE_URL = "https://raw.githubusercontent.com/karpathy/char-rnn/master/data/tinyshakespeare/input.txt"
HYMENOPTERA_URL = "https://download.pytorch.org/tutorial/hymenoptera_data.zip"
FASHION_MNIST_CLASSES = [
    "T-shirt/top", "Trouser", "Pullover", "Dress", "Coat",
    "Sandal", "Shirt", "Sneaker", "Bag", "Ankle boot",
]


# --------------------------------------------------------------------------------------------
# Downloads
# --------------------------------------------------------------------------------------------
def sha256_file(path: Path) -> str:
    """Hex SHA-256 of a file (streamed)."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download(url: str, filename: str | None = None, *, sha256: str | None = None, subdir: str = "files", timeout: int = 60) -> Path:
    """Download ``url`` once into ``learning/.cache/downloads/<subdir>/`` and return the local path.

    Only ``https://`` URLs are accepted. The file is written atomically (``.part`` + rename) and,
    when ``sha256`` is given, verified before use. If you are offline, copy the file to the path
    shown in the error message and re-run the cell.
    """
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise ValueError(f"Only https:// downloads are allowed, got {url!r}")
    name = filename or Path(parsed.path).name or "download.bin"
    target = download_path(subdir, name)
    if target.exists() and (sha256 is None or sha256_file(target) == sha256):
        return target
    tmp = target.with_name(target.name + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "learnkit/0.1 (+learning notebooks)"})  # noqa: S310 - scheme validated above
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response, open(tmp, "wb") as fh:  # noqa: S310 - scheme validated above
            shutil.copyfileobj(response, fh)
    except OSError as err:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(
            f"Could not download {url} ({err}). If you are offline, place the file at {target} and re-run."
        ) from err
    if sha256 is not None and sha256_file(tmp) != sha256:
        tmp.unlink(missing_ok=True)
        raise ValueError(f"Checksum mismatch for {url}; the download was discarded.")
    tmp.replace(target)
    return target


def load_tiny_shakespeare() -> str:
    """Karpathy's Tiny Shakespeare corpus (~1.1 MB of plain text)."""
    path = download(TINY_SHAKESPEARE_URL, "tinyshakespeare.txt", subdir="text")
    return path.read_text(encoding="utf-8")


def load_titanic() -> pd.DataFrame:
    """The OpenML Titanic dataset (1,309 rows) **including** the leaky ``boat`` and ``body`` columns.

    Target column: ``survived`` (0/1 as integers).
    """
    from sklearn.datasets import fetch_openml

    bunch = fetch_openml(name="titanic", version=1, as_frame=True, parser="auto")  # cached under SCIKIT_LEARN_DATA
    df = bunch.frame.copy()
    df["survived"] = df["survived"].astype(int)
    return df


def load_fashion_mnist(*, train: bool = True, n: int | None = None, seed: int = 42) -> tuple[np.ndarray, np.ndarray]:
    """Fashion-MNIST as ``uint8`` images ``(N, 28, 28)`` and ``int64`` labels (optionally subsampled).

    Class names: :data:`FASHION_MNIST_CLASSES`.
    """
    from torchvision.datasets import FashionMNIST

    ds = FashionMNIST(root=str(DOWNLOADS_DIR / "torchvision"), train=train, download=True)
    images = ds.data.numpy()
    labels = ds.targets.numpy().astype(np.int64)
    if n is not None and n < len(labels):
        idx = np.random.default_rng(seed).choice(len(labels), size=n, replace=False)
        images, labels = images[idx], labels[idx]
    return images, labels


def load_hymenoptera() -> Path:
    """Ants vs bees: ~400 ImageNet photos from the PyTorch transfer-learning tutorial, extracted once.

    Returns the folder that holds ``train/{ants,bees}`` (244 images) and ``val/{ants,bees}`` (153);
    pass ``root / "train"`` and ``root / "val"`` to ``torchvision.datasets.ImageFolder``. The archive is
    extracted into a temporary folder and renamed into place, so parallel notebooks never see a partial copy.
    """
    import os
    import tempfile
    import zipfile

    images_dir = download_path("images")
    root = images_dir / "hymenoptera_data"
    if (root / "train").is_dir() and (root / "val").is_dir():
        return root
    archive = download(HYMENOPTERA_URL, "hymenoptera_data.zip", subdir="images")
    staging = Path(tempfile.mkdtemp(prefix=".hymenoptera-", dir=images_dir)).resolve()
    try:
        with zipfile.ZipFile(archive) as zf:
            for member in zf.namelist():
                if not (staging / member).resolve().is_relative_to(staging):
                    raise ValueError(f"Unsafe path in {archive.name}: {member!r}")
            zf.extractall(staging)  # noqa: S202 - every member path was validated above
        try:
            os.replace(staging / "hymenoptera_data", root)
        except OSError:
            if not (root / "train").is_dir():  # another process did not win the race: a real error
                raise
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    return root


# --------------------------------------------------------------------------------------------
# Committed fixtures (no download needed; safe for ⚡ notebooks that must run in a fresh clone)
# --------------------------------------------------------------------------------------------
REPO_CORPUS_KINDS = ("docs", "code")


def load_repo_corpus(kind: str = "docs") -> list[dict]:
    """A frozen snapshot of **this repository's own text**, committed under ``shared/fixtures/corpus/``.

    * ``kind="docs"`` — the top-level ``README.md`` files of the repository, ``demos/*`` and ``workshops/*``
      (~200 KB of Markdown, 21 files): 07/05 token-aware chunking, 08/04 "search this repo", 08/07 synthetic
      query–passage pairs, the Folder 13 RAG engine.
    * ``kind="code"`` — ~160 KB of Python sources from ``demos/``: 07/06 domain tokenizer.

    Each record is a dict with ``path``, ``title``, ``kind``, ``n_bytes``, ``sha256`` and ``text`` (sorted by
    path). The snapshot is read from the committed ``HEAD`` revision with credential-like strings redacted; see
    ``shared/fixtures/corpus/README.md`` for provenance and how to regenerate it.
    """
    import json

    from learnkit.paths import LEARNING_ROOT

    if kind not in REPO_CORPUS_KINDS:
        raise ValueError(f"kind must be one of {REPO_CORPUS_KINDS}, got {kind!r}")
    path = LEARNING_ROOT / "shared" / "fixtures" / "corpus" / f"repo_{kind}.jsonl"
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


# --------------------------------------------------------------------------------------------
# Hugging Face models — offline-first (prefetched into learning/.cache/downloads/huggingface)
# --------------------------------------------------------------------------------------------
def hf_cached(repo_id: str, filename: str = "config.json") -> bool:
    """True when ``filename`` of ``repo_id`` is already in the local Hugging Face cache.

    Lets loaders pass ``local_files_only=True`` so a prefetched model never touches the network
    (and never stalls on connection timeouts when you are offline).
    """
    from huggingface_hub import try_to_load_from_cache

    return isinstance(try_to_load_from_cache(repo_id, filename), str)


def load_sentence_encoder(name: str = "sentence-transformers/all-MiniLM-L6-v2", *, device: str = "cpu", **kwargs):
    """A ``sentence_transformers.SentenceTransformer`` loaded from the cache when prefetched.

    Default: ``all-MiniLM-L6-v2`` (Apache-2.0, 384-d, ~90 MB). Extra ``kwargs`` go to the constructor.
    """
    from sentence_transformers import SentenceTransformer

    kwargs.setdefault("local_files_only", hf_cached(name))
    return SentenceTransformer(name, device=device, **kwargs)


def load_hf_tokenizer(repo_id: str, **kwargs):
    """``transformers.AutoTokenizer.from_pretrained`` that stays offline when the files are cached."""
    from transformers import AutoTokenizer

    kwargs.setdefault("local_files_only", hf_cached(repo_id) or hf_cached(repo_id, "tokenizer_config.json"))
    return AutoTokenizer.from_pretrained(repo_id, **kwargs)


def load_hf_config(repo_id: str, **kwargs):
    """``transformers.AutoConfig.from_pretrained`` (config file only — no weights) offline-first."""
    from transformers import AutoConfig

    kwargs.setdefault("local_files_only", hf_cached(repo_id))
    return AutoConfig.from_pretrained(repo_id, **kwargs)


# --------------------------------------------------------------------------------------------
# Synthetic support tickets (classification, clustering, routing, RAG, PII)
# --------------------------------------------------------------------------------------------
_PRODUCTS = ["Atlas Router", "Nimbus Cloud Drive", "Pulse Smartwatch", "Orbit Mobile App", "Vertex Desk Lamp", "Echo Earbuds"]
_PLANS = ["Basic", "Plus", "Pro", "Business"]
_FEATURES = ["dark mode", "CSV export", "offline sync", "two-factor login with a hardware key", "shared folders", "bulk edit"]
_ERRORS = ["E1042", "ERR_TIMEOUT_504", "0x80070005", "SYNC-409", "AUTH_EXPIRED", "PAY-3DS-FAIL"]

_TEMPLATES: dict[str, list[str]] = {
    "billing_refund": [
        "I was charged twice for my {plan} plan this month, please refund ${amount}.",
        "Why did you bill me ${amount}? I cancelled last week. I want my money back.",
        "There is a duplicate charge of ${amount} on my card for order {order}.",
        "Requesting a refund for order {order}, the {product} arrived broken.",
        "My invoice shows ${amount} but the {plan} plan should cost less. Can you fix the bill?",
        "Got charged after the free trial ended even though I never confirmed. Refund please.",
    ],
    "password_reset": [
        "I can't log in, the password reset email never arrives.",
        "Forgot my password and the reset link says expired.",
        "How do I reset my password on the {product}?",
        "Locked out of my account after too many attempts, need a password reset.",
        "The reset code you texted me does not work.",
    ],
    "shipping_delay": [
        "My order {order} was supposed to arrive {days} days ago. Where is it?",
        "Tracking for {order} hasn't updated in {days} days.",
        "Still waiting on my {product}, it's been {days} days since you shipped it.",
        "The courier says delivered but I never got order {order}.",
        "Can you expedite order {order}? I need the {product} before Friday.",
    ],
    "bug_report": [
        "The {product} crashes with error {error} every time I open settings.",
        "After the latest update, sync fails with {error} on Android 15.",
        "Getting {error} when uploading files larger than 2 GB to {product}.",
        "Steps: open {product}, tap export, choose PDF -> app freezes, then shows {error}. Logs attached.",
        "Intermittent {error} since yesterday; reproducible on two devices, works in the web version.",
        "Battery drains 40% overnight on the {product} since firmware 3.2, plus random {error} reboots.",
    ],
    "feature_request": [
        "Please add {feature} to the {product}, it would save me hours.",
        "Any plans to support {feature}? Competitors already have it.",
        "Feature idea: {feature} for {plan} users.",
        "Would love {feature} in the next release of {product}.",
    ],
    "cancel_subscription": [
        "Cancel my {plan} subscription effective immediately.",
        "How do I cancel? I don't use {product} anymore.",
        "I want to close my account and stop all future charges.",
        "Please downgrade me from {plan} and cancel auto-renewal.",
    ],
    "account_upgrade": [
        "I'd like to upgrade from Basic to {plan}. What's the price difference?",
        "Can our team of 25 move to the {plan} plan with annual billing?",
        "Does {plan} include {feature}? Thinking about upgrading.",
        "How do I add 10 more seats to our {plan} account?",
    ],
    "outage": [
        "Is {product} down? Nothing loads and I get {error}.",
        "URGENT: entire team cannot access {product} since 9am, error {error}.",
        "Service outage? Status page says green but every request times out.",
        "Production is blocked, {product} API returns {error} for all calls.",
    ],
}
_COMPLEXITY = {
    "password_reset": "simple", "cancel_subscription": "simple", "shipping_delay": "simple",
    "billing_refund": "moderate", "account_upgrade": "moderate", "feature_request": "moderate",
    "bug_report": "complex", "outage": "complex",
}
_BASE_PRIORITY = {
    "outage": 3, "bug_report": 2, "billing_refund": 2, "password_reset": 1,
    "shipping_delay": 1, "cancel_subscription": 1, "account_upgrade": 0, "feature_request": 0,
}
_OPENERS = ["", "", "", "Hi team, ", "Hello, ", "Hey support - ", "Good morning. ", "To whom it may concern: "]
_CLOSERS = ["", "", "", " Thanks!", " Thank you.", " Please help ASAP.", " Regards, a long-time customer.", " This is really frustrating."]
_FIRST_NAMES = ["Ana", "Ben", "Chen", "Divya", "Elif", "Farah", "Gabriel", "Hana", "Ivan", "Jonas", "Keiko", "Luis", "Maya", "Noah", "Olu", "Priya"]
_LAST_NAMES = ["Silva", "Okafor", "Kowalski", "Nguyen", "Haddad", "Larsen", "Moreau", "Tanaka", "Rossi", "Garcia", "Novak", "Fischer"]
_EMAIL_DOMAINS = ["example.com", "example.org", "example.net"]
_TEST_CARDS = ["4111 1111 1111 1111", "5555 5555 5555 4444", "3782 822463 10005", "6011 1111 1111 1117", "4000 0566 5566 5556"]


def _typo(text: str, rng: np.random.Generator, rate: float) -> str:
    chars = list(text)
    for i in range(len(chars) - 1):
        if chars[i].isalpha() and chars[i + 1].isalpha() and rng.random() < rate:
            chars[i], chars[i + 1] = chars[i + 1], chars[i]
    return "".join(chars)


def _fake_person(rng: np.random.Generator) -> tuple[str, str, str]:
    first = str(rng.choice(_FIRST_NAMES))
    last = str(rng.choice(_LAST_NAMES))
    email = f"{first.lower()}.{last.lower()}@{rng.choice(_EMAIL_DOMAINS)}"
    # 555-0100 … 555-0199 is the North American range reserved for fiction.
    phone = f"({rng.integers(201, 990)}) 555-01{rng.integers(0, 100):02d}"
    return f"{first} {last}", email, phone


def make_support_tickets(n: int = 2000, *, seed: int = 42, pii_rate: float = 0.15, typo_rate: float = 0.01) -> pd.DataFrame:
    """Synthetic customer-support tickets with realistic structure and known ground truth.

    Columns: ``ticket_id, created_at, customer_id, channel, product, plan, text, intent,
    complexity, priority, sentiment, resolution_minutes, escalated, contains_pii``.

    Built-in teaching hooks:

    * repeat customers (Zipf-like) → same-customer leakage between folds (use ``GroupKFold``),
    * ``complexity`` (simple / moderate / complex) → which LLM tier a ticket needs (routing),
    * ``contains_pii`` → fake names, emails and phones for redaction exercises,
    * weekly seasonality in ``created_at`` and a heavy-tailed ``resolution_minutes``.
    """
    rng = np.random.default_rng(seed)
    intents = list(_TEMPLATES)
    intent_p = np.array([0.18, 0.16, 0.15, 0.14, 0.08, 0.09, 0.08, 0.12])
    n_customers = max(1, n // 4)
    weights = 1.0 / np.arange(1, n_customers + 1) ** 0.9
    weights /= weights.sum()
    start = pd.Timestamp("2026-01-05")
    rows = []
    for i in range(n):
        intent = str(rng.choice(intents, p=intent_p))
        template = str(rng.choice(_TEMPLATES[intent]))
        product = str(rng.choice(_PRODUCTS))
        text = template.format(
            plan=rng.choice(_PLANS), amount=f"{rng.choice([9.99, 19.99, 49.0, 99.0, 249.0]):.2f}",
            order=f"#{rng.integers(100000, 999999)}", product=product, days=int(rng.integers(3, 21)),
            error=rng.choice(_ERRORS), feature=rng.choice(_FEATURES),
        )
        text = f"{rng.choice(_OPENERS)}{text}{rng.choice(_CLOSERS)}"
        contains_pii = bool(rng.random() < pii_rate)
        if contains_pii:
            name, email, phone = _fake_person(rng)
            extra = [f" My name is {name}.", f" Reach me at {email}.", f" Call me on {phone}.", f" I'm {name}, email {email}."]
            text += str(rng.choice(extra))
        if rng.random() < 0.08:
            text = text.lower()
        text = _typo(text, rng, typo_rate)
        day_offset = int(rng.integers(0, 90))
        ts = start + pd.Timedelta(days=day_offset, hours=int(rng.integers(7, 22)), minutes=int(rng.integers(0, 60)))
        if ts.dayofweek >= 5 and rng.random() < 0.6:  # fewer tickets at weekends
            ts -= pd.Timedelta(days=2)
        urgent_words = any(w in text.lower() for w in ("urgent", "asap", "blocked", "production"))
        prio_score = _BASE_PRIORITY[intent] + int(urgent_words) + int(rng.random() < 0.15)
        priority = ["low", "medium", "high", "urgent"][min(prio_score, 3)]
        negative = any(w in text.lower() for w in ("frustrat", "broken", "never", "twice", "crash", "down", "money back"))
        sentiment = "negative" if negative else str(rng.choice(["neutral", "neutral", "positive"]))
        base = {"simple": 15, "moderate": 45, "complex": 180}[_COMPLEXITY[intent]]
        resolution = float(np.round(rng.lognormal(np.log(base), 0.6) * (1.3 if priority == "low" else 1.0), 1))
        logit = -2.2 + 0.9 * min(prio_score, 3) + 0.8 * (sentiment == "negative") + 0.6 * (_COMPLEXITY[intent] == "complex")
        escalated = bool(rng.random() < 1 / (1 + np.exp(-logit)))
        rows.append({
            "ticket_id": f"T{100000 + i}",
            "created_at": ts,
            "customer_id": f"C{int(rng.choice(n_customers, p=weights)):05d}",
            "channel": str(rng.choice(["email", "chat", "web_form", "phone_transcript"], p=[0.35, 0.35, 0.2, 0.1])),
            "product": product,
            "plan": str(rng.choice(_PLANS, p=[0.4, 0.3, 0.2, 0.1])),
            "text": text,
            "intent": intent,
            "complexity": _COMPLEXITY[intent],
            "priority": priority,
            "sentiment": sentiment,
            "resolution_minutes": resolution,
            "escalated": escalated,
            "contains_pii": contains_pii,
        })
    df = pd.DataFrame(rows).sort_values("created_at", kind="stable").reset_index(drop=True)
    return df


# --------------------------------------------------------------------------------------------
# Synthetic PII samples with character spans (redaction / NER evaluation)
# --------------------------------------------------------------------------------------------
def luhn_valid(number: str) -> bool:
    """Luhn checksum used by payment card numbers (spaces and dashes ignored)."""
    digits = [int(c) for c in number if c.isdigit()]
    if len(digits) < 12:
        return False
    total = 0
    for i, d in enumerate(reversed(digits)):
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


def make_pii_samples(n: int = 300, *, seed: int = 42) -> list[dict]:
    """Synthetic sentences with labelled PII spans: ``{"text", "spans": [(start, end, label), ...]}``.

    Labels: ``PERSON, EMAIL, PHONE, CREDIT_CARD, IP_ADDRESS``. About one sample in six is a
    *hard negative* that looks like PII but is not (order numbers, a Luhn-invalid 16-digit
    string, version numbers) to expose over-eager regexes.
    """
    rng = np.random.default_rng(seed)
    out: list[dict] = []
    for _ in range(n):
        parts: list[tuple[str, str | None]] = []
        name, email, phone = _fake_person(rng)
        card = str(rng.choice(_TEST_CARDS))
        ip = f"{rng.choice(['192.0.2', '198.51.100', '203.0.113'])}.{rng.integers(1, 255)}"
        kind = int(rng.integers(0, 6))
        if kind == 0:
            parts = [("Customer ", None), (name, "PERSON"), (" asked us to update the email to ", None), (email, "EMAIL"), (".", None)]
        elif kind == 1:
            parts = [("Please call ", None), (name, "PERSON"), (" back on ", None), (phone, "PHONE"), (" after 3pm.", None)]
        elif kind == 2:
            parts = [("Card on file ", None), (card, "CREDIT_CARD"), (" was declined twice.", None)]
        elif kind == 3:
            parts = [("Login attempts from ", None), (ip, "IP_ADDRESS"), (" were blocked for user ", None), (email, "EMAIL"), (".", None)]
        elif kind == 4:
            bogus = "4111 1111 1111 1112"  # fails the Luhn check — not a card number
            parts = [(f"Order #{rng.integers(100000, 999999)} shipped; reference {bogus} is our internal batch code, version 3.2.1.", None)]
        else:
            parts = [("Hi, I'm ", None), (name, "PERSON"), ("; my card ", None), (card, "CREDIT_CARD"), (" and phone ", None), (phone, "PHONE"), (" are correct.", None)]
        text, spans, cursor = "", [], 0
        for chunk, label in parts:
            if label is not None:
                spans.append((cursor, cursor + len(chunk), label))
            text += chunk
            cursor += len(chunk)
        out.append({"text": text, "spans": spans})
    return out


# --------------------------------------------------------------------------------------------
# Synthetic "web crawl" corpus (LLM pre-training data EDA, dedup, filtering)
# --------------------------------------------------------------------------------------------
_TOPICS = {
    "ml": ["Gradient descent updates parameters in the direction that reduces the loss.",
           "Cross-validation estimates how a model will generalize to unseen data.",
           "Regularization such as weight decay discourages overly large weights.",
           "Embeddings map discrete tokens to dense vectors that capture similarity.",
           "Attention lets every position in a sequence weigh information from other positions."],
    "cooking": ["Toast the spices in a dry pan until fragrant before grinding them.",
                "Resting the dough for an hour makes it easier to shape.",
                "A pinch of salt balances the sweetness of caramel.",
                "Braise the vegetables slowly so the flavours meld."],
    "travel": ["The old town is best explored on foot early in the morning.",
               "Book train tickets a few weeks ahead to get the cheapest fares.",
               "The museum is closed on Mondays, so plan accordingly.",
               "Pack layers because mountain weather changes quickly."],
    "finance": ["Diversification reduces the impact of any single investment.",
                "Compound interest grows savings faster over long horizons.",
                "An emergency fund should cover several months of expenses."],
}
_FOREIGN = [
    ("es", "El aprendizaje automático permite que los sistemas mejoren con la experiencia."),
    ("fr", "La cuisine française valorise les produits de saison et les sauces fines."),
    ("de", "Die Altstadt lässt sich am besten zu Fuß am frühen Morgen erkunden."),
    ("pt", "A diversificação reduz o impacto de qualquer investimento individual."),
    ("zh", "机器学习让计算机从数据中学习规律。"),
    ("ru", "Градиентный спуск уменьшает функцию потерь шаг за шагом."),
]
_BOILERPLATE = "Accept cookies to continue. Subscribe to our newsletter! © 2026 All rights reserved. Privacy | Terms | Contact"
_SPAM = ["BUY CHEAP PILLS NOW!!! best price best price best price click here click here",
         "win win win free money $$$ limited offer act now act now act now",
         "casino bonus casino bonus casino bonus top online casino 100% free spins"]
_CODE = ["def add(a, b):\n    return a + b\n\nprint(add(2, 3))",
         "SELECT customer_id, COUNT(*) AS n\nFROM orders\nGROUP BY customer_id\nORDER BY n DESC;",
         "for (let i = 0; i < 10; i++) {\n  console.log(i * i);\n}"]


def make_web_corpus(n_docs: int = 1500, *, seed: int = 42) -> pd.DataFrame:
    """A messy synthetic web crawl with the problems real pre-training data has.

    Columns: ``doc_id, url, domain, lang, text, kind``. ``kind`` is the hidden ground truth
    (``clean, near_duplicate, exact_duplicate, boilerplate_heavy, spam, code, foreign, too_short,
    pii_leak``) so filtering and deduplication pipelines can be scored.
    """
    rng = np.random.default_rng(seed)
    domains = ["blog.example.com", "news.example.org", "docs.example.net", "forum.example.com", "shop.example.org"]
    docs: list[dict] = []
    kinds = ["clean", "near_duplicate", "exact_duplicate", "boilerplate_heavy", "spam", "code", "foreign", "too_short", "pii_leak"]
    probs = [0.50, 0.10, 0.06, 0.08, 0.06, 0.06, 0.06, 0.05, 0.03]
    for i in range(n_docs):
        kind = str(rng.choice(kinds, p=probs))
        topic = str(rng.choice(list(_TOPICS)))
        sentences = list(rng.choice(_TOPICS[topic], size=int(rng.integers(3, 9)), replace=True))
        text = " ".join(sentences)
        lang = "en"
        if kind == "near_duplicate" and docs:
            base = docs[int(rng.integers(0, len(docs)))]["text"]
            words = base.split()
            if len(words) > 4:
                j = int(rng.integers(0, len(words)))
                words[j] = words[j].upper()
            text = " ".join(words) + " " + str(rng.choice(["Read more.", "Share this post.", "Updated today."]))
        elif kind == "exact_duplicate" and docs:
            text = docs[int(rng.integers(0, len(docs)))]["text"]
        elif kind == "boilerplate_heavy":
            text = f"{_BOILERPLATE} {sentences[0]} {_BOILERPLATE} {_BOILERPLATE}"
        elif kind == "spam":
            text = str(rng.choice(_SPAM))
        elif kind == "code":
            text = f"Here is a quick example:\n\n{rng.choice(_CODE)}\n\nThat's it."
        elif kind == "foreign":
            lang, sentence = _FOREIGN[int(rng.integers(0, len(_FOREIGN)))]
            text = " ".join([sentence] * int(rng.integers(2, 5)))
        elif kind == "too_short":
            text = str(rng.choice(["Click here.", "404 Not Found", "Loading...", "Home"]))
        elif kind == "pii_leak":
            name, email, phone = _fake_person(rng)
            text += f" Contact {name} at {email} or {phone} for details."
        domain = str(rng.choice(domains))
        docs.append({
            "doc_id": f"D{i:05d}",
            "url": f"https://{domain}/{topic}/{i}",
            "domain": domain,
            "lang": lang,
            "text": text,
            "kind": kind if docs or kind not in ("near_duplicate", "exact_duplicate") else "clean",
        })
    return pd.DataFrame(docs)
