"""Shared helpers for the Folder 03 notebook-06 scripts (06_solutions.py, mini_project_reference.py).

The blocks marked "verbatim copy" are copied from cells of ``06_unsupervised_learning_for_ai_engineers.ipynb``. The
fixture generator ``learning/shared/fixtures/llm/generators/make_03_intent_naming.py`` executes those notebook cells
and checks that both copies build identical masked texts, judge rationales and LLM prompts, so the notebook's
"fixture coverage = 100 %" assertion holds by construction. The FAQ and the agent-evaluation templates live in
``../../assets/``. The LLM answers (cluster names, consolidations, taxonomy labels) come from the committed, clearly
labelled synthetic fixture ``learning/shared/fixtures/llm/03_intent_naming.jsonl`` through ``learnkit.llm``.

Run this file directly to self-check determinism and fixture coverage (about a minute: it embeds 2,000 tickets).
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import json
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import HDBSCAN, KMeans

ASSETS = Path(__file__).resolve().parents[2] / "assets"
LLM_BACKEND = (os.environ.get("LEARNKIT_LLM_BACKEND") or "fixture").strip().lower()
USING_FIXTURES = LLM_BACKEND == "fixture"
FIXTURE_SET = "03_intent_naming" if USING_FIXTURES else "recorded"  # live recordings never overwrite the fixture

# --- verbatim copy of the notebook's masking cell (keep in sync) -------------------------------
PRODUCTS = ("Atlas Router", "Nimbus Cloud Drive", "Pulse Smartwatch", "Orbit Mobile App", "Vertex Desk Lamp", "Echo Earbuds")
MASKS = (  # applied in this order: e-mails before names, product names before the generic error-code rule
    ("<EMAIL>", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    ("<PHONE>", re.compile(r"\(\d{3}\) \d{3}-\d{4}")),
    ("<NAME>", re.compile(r"(?<=my name is )\w+ \w+|(?<=i'm )\w+ \w+", re.IGNORECASE)),
    ("<PRODUCT>", re.compile("|".join(map(re.escape, PRODUCTS)), re.IGNORECASE)),
    ("<ORDER>", re.compile(r"#\d{4,}")),
    ("<AMOUNT>", re.compile(r"\$\d[\d,]*(?:\.\d{2})?")),
    ("<ERROR>", re.compile(r"\b(?=[\w-]*[A-Za-z])(?=[\w-]*[\d_])[\w-]{5,}\b")),  # letters + digits/underscores
)


def mask_entities(text: str) -> str:
    """Replace personal data, product names, order numbers, amounts and error codes by typed placeholders."""
    for placeholder, pattern in MASKS:
        text = pattern.sub(placeholder, text)
    return text


# --- verbatim copy of the notebook's cluster-naming cell (keep in sync) ------------------------
K_CLUSTERS = 24  # ≈ 3× the 8 queues the support team staffs: over-cluster, then let the LLM merge
N_EXAMPLES = 8  # tickets shown to the LLM per cluster
MIN_MARGIN = 0.05  # only tickets that sit clearly inside their cluster
NAMING_SYSTEM = (
    "You name clusters of customer-support tickets for an intent taxonomy. Personal data, product names, order "
    "numbers, amounts and error codes are masked as <PLACEHOLDERS>. Reply with JSON only: "
    '{"name": "<snake_case intent name, 2-5 words>", "description": "<one sentence>"}'
)
REPAIR_SUFFIX = "\n\nYour previous reply was not valid JSON. Reply with the JSON object only."


def core_examples(texts, ids, labels, distances, cluster, n=N_EXAMPLES, min_margin=MIN_MARGIN):
    """Up to n distinct texts clearly inside `cluster` (2nd-nearest minus nearest centroid distance ≥ min_margin)."""
    nearest_two = np.sort(distances, axis=1)[:, :2]
    margin = nearest_two[:, 1] - nearest_two[:, 0]
    members = np.flatnonzero((labels == cluster) & (margin >= min_margin))
    picked = []
    for i in members[np.argsort(np.asarray(ids)[members], kind="stable")]:  # id order: a stable, unbiased sample
        if texts[i] not in picked:
            picked.append(texts[i])
        if len(picked) == n:
            break
    return picked


def naming_prompt(examples):
    lines = "\n".join(f"{i}. {text}" for i, text in enumerate(examples, start=1))
    return f"Example tickets from one cluster:\n{lines}"


def parse_json_reply(text):
    """The first {...} object in an LLM reply as a dict (tolerates code fences and prefaces), else None."""
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if match is None:
        return None
    try:
        value = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def ask_json(prompt, system):
    """One LLM call parsed as JSON, with a single repair retry. Returns (dict or None, list of responses)."""
    responses = [learnkit.llm(prompt, system=system, fixture_set=FIXTURE_SET)]
    parsed = parse_json_reply(responses[0].text)
    if parsed is None:
        responses.append(learnkit.llm(prompt + REPAIR_SUFFIX, system=system, fixture_set=FIXTURE_SET))
        parsed = parse_json_reply(responses[-1].text)
    return parsed, responses


# --- verbatim copy of the notebook's consolidation cell (keep in sync) -------------------------
CONSOLIDATION_SYSTEM = (
    "You merge fine-grained customer-support intent names into top-level intents. Every input name must appear "
    'exactly once. Reply with JSON only: {"<top_level_intent>": ["<input name>", ...], ...}'
)
QUEUES = {  # the support organization's routing queues: who picks the ticket up
    "billing": "charges, refunds and invoices",
    "account_access": "passwords, reset links and locked accounts",
    "shipping": "deliveries, tracking and expedited orders",
    "engineering": "reproducible bugs in one product or workflow",
    "sre_on_call": "outages that block many customers right now",
    "sales": "upgrades, seats and plan questions",
    "retention": "cancellations and downgrades",
    "product": "feature ideas and suggestions",
}


def consolidation_prompt(names, queues=None):
    lines = "\n".join(f"- {name}" for name in sorted(set(names)))
    prompt = f"Fine-grained intent names:\n{lines}"
    if queues:
        rules = "\n".join(f"- {queue}: {scope}" for queue, scope in queues.items())
        prompt += f"\n\nUse exactly these top-level intents (our routing queues):\n{rules}"
    return prompt


# --- verbatim copy of the notebook's judge-rationale cell (keep in sync) ----------------------
FAILURES = json.loads((ASSETS / "agent_eval_failures.json").read_text(encoding="utf-8"))


def make_judge_rationales(seed=7):
    """Synthetic LLM-judge rationales for failed agent-evaluation items; hidden column `mode` = true L2 category."""
    g = np.random.default_rng(seed)
    rows = []
    for mode in FAILURES["modes"]:
        for _ in range(mode["n"]):
            values = {slot: str(options[int(g.integers(len(options)))]) for slot, options in FAILURES["slots"].items()}
            for options in FAILURES["pairs"].values():  # values that only make sense together
                values.update(options[int(g.integers(len(options)))])
            values.update(FAILURES["tools"][int(g.integers(len(FAILURES["tools"])))])  # tool, action, claim agree
            values["wrong_tool"] = FAILURES["lookup_tools"][int(g.integers(len(FAILURES["lookup_tools"])))]
            template = mode["templates"][int(g.integers(len(mode["templates"])))]
            rows.append({"mode": mode["l2"], "rationale": template.format(**values)})
    rows += [{"mode": "vague", "rationale": text} for text in FAILURES["vague"]]
    df = pd.DataFrame(rows).iloc[g.permutation(len(rows))].reset_index(drop=True)
    df.insert(0, "item_id", [f"eval-item-{i:04d}" for i in range(len(df))])
    return df


# --- verbatim copy of the notebook's rationale-masking cell (keep in sync) --------------------
ACTION_PHRASES = sorted((tool["action"] for tool in FAILURES["tools"]), key=len, reverse=True)
RATIONALE_MASKS = (
    ("<QUOTE>", re.compile(r"\"[^\"]*\"")),
    ("<TOOL>", re.compile(r"\b[a-z]+(?:_[a-z]+)+\b")),  # snake_case tool and parameter names
    ("<VALUE>", re.compile(r"\b\d[\d.:-]*\b")),
    ("<ACTION>", re.compile(r"\b(?:" + "|".join(map(re.escape, ACTION_PHRASES)) + r")\b")),  # the agent's actions
)
MIN_CLUSTER_SIZE, MIN_SAMPLES = 8, 4  # HDBSCAN: a failure mode needs ≥ 8 cases to count as a cluster


def mask_rationale(text):
    """Mask quotes, tool names, values and the agent's action catalog: cluster by failure mode, not by topic."""
    for placeholder, pattern in RATIONALE_MASKS:
        text = pattern.sub(placeholder, text)
    return text


# --- verbatim copy of the notebook's taxonomy-labelling cell (keep in sync) -------------------
TAXONOMY_SYSTEM = (
    "You label clusters of failed agent-evaluation items with exactly one entry of this loss taxonomy "
    "(L1 > L2: meaning):\n"
    + "\n".join(f"- {t['l1']} > {t['l2']}: {t['description']}" for t in FAILURES["taxonomy"])
    + '\nReply with JSON only: {"l1_category": "...", "l2_category": "...", "description": "<one sentence about this cluster>"}'
)


def cluster_sample(rationales, item_ids, labels, cluster, n=5):
    """Up to n distinct rationales from `cluster` in item-id order (a stable sample, independent of noise)."""
    members = np.flatnonzero(labels == cluster)
    picked = []
    for i in members[np.argsort(np.asarray(item_ids)[members], kind="stable")]:
        if rationales[i] not in picked:
            picked.append(rationales[i])
        if len(picked) == n:
            break
    return picked


def taxonomy_prompt(rationales):
    lines = "\n".join(f"{i}. {text}" for i, text in enumerate(rationales, start=1))
    return f"Judge rationales from one cluster of failed cases:\n{lines}"


# --- script-only helpers (not in the notebook) --------------------------------------------------
AGENT_REPLIES = (
    "Thanks for contacting support! Sorry for the trouble, let me pull up your account and take a look.",
    "Hello and welcome to the help desk. I can definitely look into this for you today, one moment please.",
    "Hi there, thank you for your patience while we work through a busy queue. Let me check what happened.",
    "Thanks for reaching out! I understand how frustrating this must be. I am reviewing your account now.",
    "Good day! I have opened your account and I am going through your recent activity right now.",
)
FOLLOW_UPS = ("Ok, thanks.", "Any update on this?", "Please hurry.", "Thank you!", "I will wait.", "Still waiting...")


def load_tickets() -> pd.DataFrame:
    """The notebook's 2,000 synthetic tickets."""
    return learnkit.data.make_support_tickets(2000, seed=7)


def load_faq() -> dict:
    """The semantic-cache FAQ: 24 entries with 5 paraphrases each, plus 30 near-miss queries."""
    return json.loads((ASSETS / "semantic_cache_faq.json").read_text(encoding="utf-8"))


def encode(texts, encoder) -> np.ndarray:
    """MiniLM embeddings exactly as the notebook computes them (unit-length rows, same batch size)."""
    return encoder.encode(list(texts), batch_size=64, normalize_embeddings=True, convert_to_numpy=True,
                          show_progress_bar=False)


def discover_intents(texts, ids, encoder, k=K_CLUSTERS, noise=None):
    """Part A pipeline: mask → embed → over-cluster with k-means → one naming prompt per cluster.

    `noise` (optional array shaped like the embeddings) is added before clustering — the fixture generator uses it to
    check that the prompts do not depend on floating-point noise.
    """
    masked = [mask_entities(t) for t in texts]
    X = encode(masked, encoder)
    if noise is not None:
        X = X + noise
    km = KMeans(n_clusters=k, n_init=10, random_state=42).fit(X)
    distances = km.transform(X)
    prompts = [naming_prompt(core_examples(masked, ids, km.labels_, distances, c)) for c in range(k)]
    return {"masked": masked, "X": X, "labels": km.labels_, "distances": distances, "prompts": prompts}


def cluster_rationales(df, encoder, noise=None):
    """Part D pipeline: mask the registry → embed → HDBSCAN → one taxonomy prompt per cluster."""
    X = encode(df["rationale"].map(mask_rationale), encoder)
    if noise is not None:
        X = X + noise
    hdb = HDBSCAN(min_cluster_size=MIN_CLUSTER_SIZE, min_samples=MIN_SAMPLES, copy=True).fit(X)
    rationales, ids = df["rationale"].to_numpy(), df["item_id"].to_numpy()
    prompts = [taxonomy_prompt(cluster_sample(rationales, ids, hdb.labels_, c)) for c in range(hdb.labels_.max() + 1)]
    return {"X": X, "labels": hdb.labels_, "probabilities": hdb.probabilities_, "prompts": prompts}


def make_chat_logs(n=1500, seed=11) -> pd.DataFrame:
    """Synthetic chat transcripts: the customer's ticket, an agent's boilerplate reply and a short follow-up."""
    tickets = learnkit.data.make_support_tickets(n, seed=seed)
    g = np.random.default_rng(seed)
    transcripts = [
        f"customer: {text}\nagent: {AGENT_REPLIES[int(g.integers(len(AGENT_REPLIES)))]}\n"
        f"customer: {FOLLOW_UPS[int(g.integers(len(FOLLOW_UPS)))]}"
        for text in tickets["text"]
    ]
    return pd.DataFrame({"conversation_id": [f"chat-{i:05d}" for i in range(n)], "transcript": transcripts,
                         "intent": tickets["intent"].to_numpy()})


def customer_text(transcript: str) -> str:
    """Only what the customer wrote: agent turns are boilerplate that drowns the intent."""
    return " ".join(line.removeprefix("customer: ") for line in transcript.splitlines() if line.startswith("customer: "))


def purity(y_true, labels) -> float:
    """Share of items whose cluster's majority class is their own class."""
    table = pd.crosstab(pd.Series(np.asarray(labels), name="cluster"), pd.Series(np.asarray(y_true), name="true"))
    return float(table.max(axis=1).sum() / table.to_numpy().sum())


def _self_check() -> None:
    tickets = load_tickets()
    learnkit.check(tickets.equals(load_tickets()), "load_tickets() is deterministic (2,000 tickets, seed 7)")
    masked = tickets["text"].map(mask_entities)
    left = masked.str.contains(r"@|\(\d{3}\) \d{3}-\d{4}", regex=True).sum()
    learnkit.check(left == 0, f"no e-mail address or phone number survives masking ({left} left)")
    rationales = make_judge_rationales()
    learnkit.check(len(rationales) == 355 and rationales.equals(make_judge_rationales()),
                   "make_judge_rationales() is deterministic (340 failures + 15 vague)")
    chats = make_chat_logs()
    learnkit.check(chats.equals(make_chat_logs()) and len(chats) == 1500, "make_chat_logs() is deterministic")
    encoder = learnkit.data.load_sentence_encoder()
    found = discover_intents(tickets["text"], tickets["ticket_id"].to_numpy(), encoder)
    covered = 0
    for prompt in found["prompts"]:
        try:
            learnkit.llm(prompt, system=NAMING_SYSTEM, fixture_set=FIXTURE_SET)
            covered += 1
        except learnkit.llm.FixtureNotFoundError:
            pass
    learnkit.check(covered == K_CLUSTERS, f"fixture covers {covered}/{K_CLUSTERS} cluster-naming prompts")


if __name__ == "__main__":
    _self_check()
    print("✅ ai_engineering_data.py self-check passed")
