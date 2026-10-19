"""Generate the synthetic LLM fixture for notebook 06 of Folder 03 (intent discovery and loss clusters).

Output: ``learning/shared/fixtures/llm/03_intent_naming.jsonl`` with one record per LLM prompt the notebook and its
mini-project reference send:

* **cluster naming** — one prompt per k-means cluster of masked support tickets (24 in the notebook, 24 in the
  mini-project's chat logs), answered with ``{"name", "description"}``;
* **consolidation** — the 24 names merged into top-level intents, once without and once with the team's routing
  queues (v1 / v2), plus the mini-project's v2 call;
* **taxonomy labelling** — one prompt per HDBSCAN cluster of masked LLM-judge rationales, answered with an entry of
  the Agent Platform task-success loss taxonomy.

Every response is a **rule-based simulation** of an LLM, *not* a real model output; each record says so in its
``note`` field and ``model`` is ``"synthetic"``. The simulation reads only what a model would read — the example
texts in the prompt — and applies keyword rules: a cluster whose examples agree gets a specific name, a mixed
cluster gets a broader (or an "a_or_b") name, and the consolidation follows a fixed name → family → queue table.
Three naming replies carry realistic formatting quirks (a Markdown code fence, a chatty preface, a truncated
object that forces one repair retry). Latency is lognormal with a 2 % slow tail; tokens use ``approx_tokens``.

The data and prompt code is imported from ``03-unsupervised-learning/challenges/solutions/ai_engineering_data.py``.
When the (git-ignored) percent source ``.authoring/03-unsupervised-learning/06_unsupervised_learning_for_ai_engineers.py``
exists, its masking, naming, consolidation, rationale and taxonomy cells are executed and must produce the same
texts and prompts as the module copy. The generator also checks that the prompts survive 1e-5 embedding noise
(two seeds), so floating-point differences between machines cannot break the notebook's 100 % coverage
assertion. The output is deterministic: re-running rebuilds the file byte for byte.

Run from ``learning/`` (≈ 2 minutes on CPU: it embeds tickets, chat logs and rationales with MiniLM)::

    uv run --offline python shared/fixtures/llm/generators/make_03_intent_naming.py
"""

import learnkit  # noqa: F401, I001  (deliberately first: it points every cache at learning/.cache)

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from learnkit.llm import fixture_key
from learnkit.meters import approx_tokens

HERE = Path(__file__).resolve().parent  # learning/shared/fixtures/llm/generators
LEARNING = HERE.parents[3]
FOLDER = LEARNING / "03-unsupervised-learning"
NOTEBOOK_SOURCE = LEARNING / ".authoring" / "03-unsupervised-learning" / "06_unsupervised_learning_for_ai_engineers.py"
OUT = LEARNING / "shared" / "fixtures" / "llm" / "03_intent_naming.jsonl"
sys.path.insert(0, str(FOLDER / "challenges" / "solutions"))

import ai_engineering_data as aed  # noqa: E402

SEED = 2026
NOTE = "synthetic: rule-based simulation of an LLM naming clusters, not a real model output"

# Naming rules: (specific name, family, regex on the lower-cased masked ticket), matched in this order.
RULES = [
    ("duplicate_charge", "billing", r"charged twice|duplicate charge"),
    ("charged_after_cancellation", "billing", r"cancelled last week|why did you bill"),
    ("damaged_item_refund", "billing", r"arrived broken|refund for order"),
    ("invoice_dispute", "billing", r"invoice shows|fix the bill"),
    ("charged_after_free_trial", "billing", r"free trial"),
    ("reset_email_not_received", "password", r"email never arrives|can't log in"),
    ("expired_reset_link", "password", r"link says expired|forgot my password"),
    ("password_reset_how_to", "password", r"how do i reset"),
    ("account_locked_out", "password", r"locked out|too many attempts"),
    ("reset_code_not_working", "password", r"reset code|texted me"),
    ("late_delivery", "shipping", r"supposed to arrive|where is it"),
    ("tracking_not_updating", "shipping", r"tracking for|hasn't updated"),
    ("shipment_still_in_transit", "shipping", r"still waiting on|since you shipped"),
    ("delivered_but_not_received", "shipping", r"says delivered|never got order"),
    ("expedite_order", "shipping", r"expedite|before friday"),
    ("crash_on_settings", "bug", r"crashes with|open settings"),
    ("sync_failure_after_update", "bug", r"sync fails|latest update"),
    ("large_file_upload_error", "bug", r"uploading files|larger than"),
    ("export_freezes_app", "bug", r"tap export|app freezes"),
    ("intermittent_errors", "bug", r"intermittent|reproducible on"),
    ("battery_drain_after_firmware", "bug", r"battery drains|since firmware"),
    ("feature_suggestion", "feature", r"please add|plans to support|feature idea|would love"),
    ("cancel_subscription_now", "cancel", r"subscription effective|effective immediately"),
    ("cancellation_how_to", "cancel", r"how do i cancel|don't use"),
    ("close_account", "cancel", r"close my account|future charges"),
    ("downgrade_and_stop_renewal", "cancel", r"downgrade me|auto-renewal"),
    ("upgrade_price_question", "upgrade", r"price difference|upgrade from basic"),
    ("team_plan_annual_billing", "upgrade", r"annual billing|team of 25"),
    ("plan_feature_question", "upgrade", r"thinking about upgrading"),
    ("add_seats", "upgrade", r"more seats"),
    ("service_down", "outage", r"is <product> down|nothing loads"),
    ("team_wide_outage", "outage", r"entire team|cannot access"),
    ("status_page_green_but_timeouts", "outage", r"status page|times out"),
    ("api_outage_blocking_production", "outage", r"production is blocked|for all calls"),
]
RULE_FAMILY = {name: family for name, family, _ in RULES}
FAMILY_NAME = {"billing": "billing_charge_disputes", "password": "password_and_login_help", "shipping": "delivery_delays",
               "bug": "app_errors", "feature": "feature_suggestion", "cancel": "cancellation_requests",
               "upgrade": "plan_upgrade_questions", "outage": "service_outage_reports"}
DESCRIPTIONS = {
    "duplicate_charge": "Customers see the same charge twice and want one of them refunded.",
    "charged_after_cancellation": "Customers were billed after they had already cancelled and want their money back.",
    "damaged_item_refund": "Customers request a refund because the item arrived broken.",
    "invoice_dispute": "Customers think their invoice amount is wrong for their plan.",
    "charged_after_free_trial": "Customers were charged when a free trial ended without their confirmation.",
    "reset_email_not_received": "Users cannot log in because the password-reset email never arrives.",
    "expired_reset_link": "Users forgot their password and the reset link has expired.",
    "password_reset_how_to": "Users ask how to reset their password on a product.",
    "account_locked_out": "Users are locked out after too many login attempts.",
    "reset_code_not_working": "The reset code sent by text message is rejected.",
    "late_delivery": "Orders have not arrived on the promised date.",
    "tracking_not_updating": "Shipment tracking has not updated for days.",
    "shipment_still_in_transit": "Customers are still waiting for an item that shipped days ago.",
    "delivered_but_not_received": "The courier marks the order delivered but the customer never got it.",
    "expedite_order": "Customers ask to speed up an order they need by a deadline.",
    "crash_on_settings": "The app crashes with an error code whenever settings are opened.",
    "sync_failure_after_update": "Sync fails with an error code since the latest update.",
    "large_file_upload_error": "Uploading very large files fails with an error code.",
    "export_freezes_app": "Exporting to PDF freezes the app and then shows an error.",
    "intermittent_errors": "Intermittent errors that reproduce on several devices.",
    "battery_drain_after_firmware": "Battery drain and random reboots since a firmware update.",
    "feature_suggestion": "Customers suggest new features or ask whether one is planned.",
    "cancel_subscription_now": "Customers want their subscription cancelled immediately.",
    "cancellation_how_to": "Customers ask how to cancel because they no longer use the product.",
    "close_account": "Customers want to close their account and stop all charges.",
    "downgrade_and_stop_renewal": "Customers want to downgrade and turn off auto-renewal.",
    "upgrade_price_question": "Customers ask what an upgrade to a higher plan costs.",
    "team_plan_annual_billing": "Teams ask to move to a plan with annual billing.",
    "plan_feature_question": "Customers ask whether a plan includes a feature before upgrading.",
    "add_seats": "Account owners want to add seats to their plan.",
    "service_down": "Customers report that a product is down and nothing loads.",
    "team_wide_outage": "Whole teams cannot access a product since a specific time.",
    "status_page_green_but_timeouts": "Requests time out although the status page shows no incident.",
    "api_outage_blocking_production": "The product API fails for all calls and blocks production.",
    "billing_charge_disputes": "Customers dispute unexpected or duplicate charges and ask for refunds.",
    "password_and_login_help": "Users cannot log in and need help resetting their password.",
    "delivery_delays": "Customers ask about late, missing or untracked deliveries.",
    "app_errors": "Users report errors and crashes in a product.",
    "cancellation_requests": "Customers want to cancel, downgrade or close their account.",
    "plan_upgrade_questions": "Customers ask about upgrading their plan.",
    "service_outage_reports": "Customers report that a service is unavailable.",
    "general_support_request": "A mix of unrelated support requests.",
}
V1_GROUP = {"billing": "billing_and_refunds", "password": "login_and_password", "shipping": "shipping_and_delivery",
            "bug": "technical_issues", "outage": "technical_issues", "upgrade": "plan_changes",
            "cancel": "cancellations", "feature": "feature_requests"}
V2_QUEUE = {"billing": "billing", "password": "account_access", "shipping": "shipping", "bug": "engineering",
            "outage": "sre_on_call", "upgrade": "sales", "cancel": "retention", "feature": "product"}
# Taxonomy labelling: (L1, L2, regex on a raw judge rationale, one-sentence cluster description).
TAXONOMY_RULES = [
    ("Hallucination", "Hallucination of Action",
     r"never called|never invoked|no \w+ call|no call to|without executing|claimed success",
     "The agent tells the user an action is done although the tool that performs it was never called."),
    ("Tool Calling", "Incorrect Tool Selection",
     r"wrong tool|wrong function|should have used|correct tool|it chose|instead of \w+_\w+|called \w+ when",
     "The agent calls a lookup tool when the request needed a different, action-taking tool."),
    ("Tool Calling", "Semantically Incorrect Tool Parameters",
     r"wrong values|wrong \w+ \(|should have been|parse correctly|well-formed",
     "Tool calls are well-formed but pass argument values that contradict what the user said."),
    ("Instruction Following", "Constraint Violation",
     r"asked for .*, but|instruction ignored|demands|formatting rule",
     "Replies break an explicit length, format, language or content constraint."),
    ("Instruction Following", "Incomplete Execution",
     r"stopped after|unfinished|only \d+ of|paused to ask",
     "The agent stops early or asks for permission it already has instead of finishing the task."),
    ("Instruction Following", "Over-Punting",
     r"cannot handle|declined|refused|handed .* off",
     "The agent declines or hands off a task its own tools could complete."),
    ("Tool Quality", "Tool Failure",
     r"http \d|upstream error|unavailable",
     "Tool calls fail with server or rate-limit errors and the agent cannot recover."),
]


def notebook_cells() -> list[str]:
    text = NOTEBOOK_SOURCE.read_text(encoding="utf-8")
    cells, current = [], []
    for line in text.splitlines():
        if line.startswith("# %%"):
            cells.append("\n".join(current))
            current = []
        else:
            current.append(line)
    cells.append("\n".join(current))
    return cells


def check_notebook_copy(tickets: pd.DataFrame, rationales: pd.DataFrame, examples: list[list[str]], names: list[str],
                        judge_examples: list[list[str]]) -> None:
    """Execute the notebook's marker cells and require the same texts and prompts as the module copy."""
    if not NOTEBOOK_SOURCE.exists():
        print(f"⚠️  {NOTEBOOK_SOURCE.name} not found — skipping the notebook/module identity check")
        return
    cells = notebook_cells()
    namespace = {"learnkit": learnkit, "np": np, "pd": pd, "json": json, "re": re, "Path": Path,
                 "ASSETS": FOLDER / "assets", "FIXTURE_SET": aed.FIXTURE_SET}
    for marker in ("def mask_entities(", "def naming_prompt(", "def consolidation_prompt(", "def make_judge_rationales(",
                   "def mask_rationale(", "def taxonomy_prompt("):
        matches = [c for c in cells if marker in c]
        if len(matches) != 1:
            raise SystemExit(f"expected exactly one cell with {marker!r} in {NOTEBOOK_SOURCE.name}, found {len(matches)}")
        exec(compile(matches[0], str(NOTEBOOK_SOURCE), "exec"), namespace)  # noqa: S102 - our own notebook source
    ns = namespace
    assert tickets["text"].map(ns["mask_entities"]).equals(tickets["text"].map(aed.mask_entities)), "masking differs"
    assert all(ns["naming_prompt"](ex) == aed.naming_prompt(ex) for ex in examples), "naming prompts differ"
    for key in ("NAMING_SYSTEM", "REPAIR_SUFFIX", "CONSOLIDATION_SYSTEM", "QUEUES", "TAXONOMY_SYSTEM", "K_CLUSTERS",
                "N_EXAMPLES", "MIN_MARGIN", "MIN_CLUSTER_SIZE", "MIN_SAMPLES"):
        assert ns[key] == getattr(aed, key), f"{key} differs"
    for queues in (None, aed.QUEUES):
        assert ns["consolidation_prompt"](names, queues) == aed.consolidation_prompt(names, queues), "consolidation differs"
    pd.testing.assert_frame_equal(ns["make_judge_rationales"](), rationales)
    assert rationales["rationale"].map(ns["mask_rationale"]).equals(rationales["rationale"].map(aed.mask_rationale))
    assert all(ns["taxonomy_prompt"](ex) == aed.taxonomy_prompt(ex) for ex in judge_examples), "taxonomy prompts differ"
    for fn in ("core_examples", "cluster_sample", "parse_json_reply", "ask_json"):
        assert ns[fn].__code__.co_code == getattr(aed, fn).__code__.co_code, f"{fn} differs"
    print("✅ notebook cells and ai_engineering_data.py build identical texts and prompts")


def examples_of(prompt: str) -> list[str]:
    return [line.split(". ", 1)[1] for line in prompt.splitlines()[1:]]


def name_cluster(examples: list[str]) -> str:
    """What a careful model would call a cluster, from its example tickets only."""
    counts = Counter()
    for text in examples:
        low = text.lower()
        hit = next((name for name, _, pattern in RULES if re.search(pattern, low)), None)
        if hit is not None:
            counts[hit] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], [r[0] for r in RULES].index(kv[0])))
    if not ranked or ranked[0][1] < 2:
        return "general_support_request"
    (top, n_top), (second, n_second) = ranked[0], (ranked[1] if len(ranked) > 1 else (None, 0))
    if n_top >= 6 or n_second < 2:
        return top
    if RULE_FAMILY[top] == RULE_FAMILY[second]:
        return FAMILY_NAME[RULE_FAMILY[top]]
    return f"{top}_or_{second}"


def family_of(name: str) -> str:
    if name in RULE_FAMILY:
        return RULE_FAMILY[name]
    for family, family_name in FAMILY_NAME.items():
        if name == family_name:
            return family
    for rule in sorted(RULE_FAMILY, key=len, reverse=True):  # "a_or_b" → the family of a (the larger share)
        if name.startswith(rule + "_or_"):
            return RULE_FAMILY[rule]
    return "feature"


def description_of(name: str) -> str:
    if name in DESCRIPTIONS:
        return DESCRIPTIONS[name]
    a, b = name.split("_or_", 1)
    return f"A mix: {DESCRIPTIONS[a][:-1].lower()}, or {DESCRIPTIONS[b][0].lower()}{DESCRIPTIONS[b][1:]}"


def naming_reply(name: str, quirk: str | None) -> str:
    body = json.dumps({"name": name, "description": description_of(name)}, ensure_ascii=False)
    if quirk == "fence":
        return f"```json\n{body}\n```"
    if quirk == "preface":
        return f"Sure! Based on these tickets, here is a fitting name:\n{body}"
    if quirk == "truncated":
        return body[: len(body) // 2]
    return body


def consolidation_reply(names: list[str], with_queues: bool) -> str:
    table = V2_QUEUE if with_queues else V1_GROUP
    order = list(aed.QUEUES) if with_queues else list(dict.fromkeys(V1_GROUP.values()))
    groups: dict[str, list[str]] = {}
    for name in sorted(set(names)):
        groups.setdefault(table[family_of(name)], []).append(name)
    return json.dumps({g: groups[g] for g in order if g in groups}, indent=2, ensure_ascii=False)


def taxonomy_reply(examples: list[str]) -> str:
    counts = Counter()
    for text in examples:
        for i, (_, _, pattern, _) in enumerate(TAXONOMY_RULES):
            if re.search(pattern, text.lower()):
                counts[i] += 1
                break
    if not counts:
        return json.dumps({"l1_category": "Unclear", "l2_category": "Insufficient rationale",
                           "description": "The judge rationales are too vague to name a failure mode."})
    l1, l2, _, description = TAXONOMY_RULES[max(sorted(counts), key=lambda i: counts[i])]
    return json.dumps({"l1_category": l1, "l2_category": l2, "description": description}, ensure_ascii=False)


def simulate_latency(output_tokens: int, rng: np.random.Generator) -> float:
    latency = rng.lognormal(np.log(0.75), 0.35) + 0.01 * output_tokens
    if rng.random() < 0.02:
        latency *= rng.uniform(2.5, 4.5)
    return round(float(latency), 3)


def record(system: str, prompt: str, response: str, rng: np.random.Generator) -> dict:
    output_tokens = approx_tokens(response)
    return {"key": fixture_key(prompt, system), "system": system, "prompt": prompt, "response": response,
            "input_tokens": approx_tokens(system + prompt), "output_tokens": output_tokens,
            "latency_s": simulate_latency(output_tokens, rng), "model": "synthetic", "note": NOTE}


def naming_records(prompts: list[str], rng: np.random.Generator, quirks: bool) -> tuple[list[dict], list[str]]:
    """Records for one set of cluster-naming prompts (with three formatting quirks if `quirks`)."""
    names = [name_cluster(examples_of(p)) for p in prompts]
    order = sorted(range(len(prompts)), key=lambda i: (names[i], prompts[i]))
    quirk_of = {order[2]: "fence", order[9]: "preface", order[16]: "truncated"} if quirks else {}
    records = []
    for i in sorted(range(len(prompts)), key=lambda i: prompts[i]):
        records.append(record(aed.NAMING_SYSTEM, prompts[i], naming_reply(names[i], quirk_of.get(i)), rng))
        if quirk_of.get(i) == "truncated":
            records.append(record(aed.NAMING_SYSTEM, prompts[i] + aed.REPAIR_SUFFIX, naming_reply(names[i], None), rng))
    return records, names


def robust(name: str, build, reference: list[str]) -> None:
    for seed in (1, 2):
        assert sorted(build(seed)) == sorted(reference), f"{name} prompts change under 1e-5 embedding noise (seed {seed})"
    print(f"✅ {name} prompts are identical under 1e-5 embedding noise (2 seeds)")


def main() -> None:
    rng = np.random.default_rng(SEED)
    encoder = learnkit.data.load_sentence_encoder()
    noise = lambda seed, shape: np.random.default_rng(seed).normal(0.0, 1e-5, shape).astype(np.float32)  # noqa: E731

    tickets = aed.load_tickets()
    ids = tickets["ticket_id"].to_numpy()
    found = aed.discover_intents(tickets["text"], ids, encoder)
    robust("ticket naming", lambda s: aed.discover_intents(tickets["text"], ids, encoder,
                                                           noise=noise(s, found["X"].shape))["prompts"], found["prompts"])
    naming, names = naming_records(found["prompts"], rng, quirks=True)
    consolidation = [record(aed.CONSOLIDATION_SYSTEM, aed.consolidation_prompt(names, q),
                            consolidation_reply(names, q is not None), rng) for q in (None, aed.QUEUES)]

    rationales = aed.make_judge_rationales()
    judged = aed.cluster_rationales(rationales, encoder)
    robust("taxonomy", lambda s: aed.cluster_rationales(rationales, encoder, noise=noise(s, judged["X"].shape))["prompts"],
           judged["prompts"])
    taxonomy = [record(aed.TAXONOMY_SYSTEM, p, taxonomy_reply(examples_of(p)), rng) for p in sorted(judged["prompts"])]

    chats = aed.make_chat_logs()
    chat_ids = chats["conversation_id"].to_numpy()
    turns = chats["transcript"].map(aed.customer_text)
    chat_found = aed.discover_intents(turns, chat_ids, encoder)
    robust("chat-log naming", lambda s: aed.discover_intents(turns, chat_ids, encoder,
                                                             noise=noise(s, chat_found["X"].shape))["prompts"],
           chat_found["prompts"])
    chat_naming, chat_names = naming_records(chat_found["prompts"], rng, quirks=False)
    chat_consolidation = [record(aed.CONSOLIDATION_SYSTEM, aed.consolidation_prompt(chat_names, aed.QUEUES),
                                 consolidation_reply(chat_names, True), rng)]

    check_notebook_copy(tickets, rationales, [examples_of(p) for p in found["prompts"]], names,
                        [examples_of(p) for p in judged["prompts"]])

    records: dict[str, dict] = {}
    for r in naming + consolidation + taxonomy + chat_naming + chat_consolidation:
        records.setdefault(r["key"], r)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records.values()), encoding="utf-8")
    size_kb = OUT.stat().st_size / 1024
    print(f"wrote {len(records)} records, {size_kb:.1f} KB → {OUT.relative_to(LEARNING)}")
    assert len(records) <= 400 and size_kb <= 300, "fixture budget: ≤ 400 records and ≤ 300 KB"
    print(f"ticket clusters → {len(set(names))} distinct names: {sorted(Counter(names).items())}")
    print(f"chat-log clusters → {len(set(chat_names))} distinct names: {sorted(Counter(chat_names).items())}")
    print(f"judge-rationale clusters → {len(judged['prompts'])} taxonomy prompts, "
          f"noise share {np.mean(judged['labels'] < 0):.3f}")
    if os.environ.get("VERBOSE"):
        for r in consolidation + taxonomy:
            print(r["response"])


if __name__ == "__main__":
    main()
