"""Solutions to the two challenges of Folder 02 · Notebook 06 (supervised learning for AI engineers).

Run from `learning/`:

    uv run python 02-supervised-learning/challenges/solutions/06_solutions.py

Challenge 1 — distil the teacher: pseudo-label the first 32 shifted tickets with the LLM's answers (the
committed *synthetic* fixture), retrain the router with the same hyperparameters and measure accuracy and
escalation on the other 32 shifted tickets, plus the in-distribution test set.
Challenge 2 — calibrate, then threshold: temperature-scale the router with `CalibratedClassifierCV`,
compare validation log-loss, re-pick τ* on validation and check which tickets get escalated.

Both challenges rebuild the notebook's router and cascade from `ticket_router_data.py` (same tickets, same
fixture, same illustrative cost model); τ* is always re-chosen on validation, never hard-coded.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import sys

import numpy as np
import pandas as pd
from scipy.special import softmax
from scipy.stats import spearmanr
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import log_loss
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

sys.dont_write_bytecode = True  # importing the sibling helper must not leave a __pycache__/ next to it
from ticket_router_data import ask_llm, load_splits  # noqa: E402  (the shared helper in this folder)

N_BOOT = 1000
MISROUTE_USD = 0.40  # ILLUSTRATIVE cost of one misrouted ticket — same as the notebook
LLM_PRICES = learnkit.meters.CostModel(0.50, 2.00, name="ILLUSTRATIVE mid-tier LLM prices")
TAUS = [*np.round(np.arange(0.0, 1.0001, 0.025), 3), np.inf]
N_HARVEST = 32  # the first 32 shifted tickets get LLM labels; the other 32 are the hold-out


def accuracy(y_true, y_pred) -> float:
    return float(np.mean(np.asarray(y_true) == np.asarray(y_pred)))


def mean_flag(_y, flags) -> float:
    """Share of flagged rows; the signature matches learnkit.stats.paired_bootstrap metrics."""
    return float(np.mean(flags))


def make_router(C: float = 1.0, ngram_range: tuple[int, int] = (1, 1)) -> Pipeline:
    return Pipeline([("tfidf", TfidfVectorizer(sublinear_tf=True, ngram_range=ngram_range)),
                     ("clf", LogisticRegression(C=C, max_iter=5000))])


def tune_router(train: pd.DataFrame) -> GridSearchCV:
    """The notebook's search: 5-fold CV inside the training set, scored by log-loss."""
    search = GridSearchCV(make_router(), {"tfidf__ngram_range": [(1, 1), (1, 2)], "clf__C": [1, 10, 100]},
                          cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="neg_log_loss")
    return search.fit(train["text"], train["intent"])


def cascade(confidence, clf_labels, llm_labels, tau: float):
    """Escalate tickets with confidence < tau; unusable LLM replies (None) fall back to the classifier."""
    escalate = np.asarray(confidence) < tau
    final = np.where(escalate & pd.notna(llm_labels), llm_labels, clf_labels)
    return final, escalate


def pick_tau(confidence, clf_labels, llm_labels, y_true, llm_usd: float) -> float:
    """τ minimizing illustrative $ per ticket on the given (validation) split; ties go to the lowest τ."""
    costs = []
    for tau in TAUS:
        final, esc = cascade(confidence, clf_labels, llm_labels, tau)
        costs.append((1 - accuracy(y_true, final)) * MISROUTE_USD + esc.mean() * llm_usd)
    return float(TAUS[int(np.argmin(costs))])


def setup() -> dict:
    """Splits, tuned router, LLM answers (synthetic fixture) and the price of one LLM call."""
    splits = load_splits()
    search = tune_router(splits["train"])
    llm = {name: ask_llm(splits[name]) for name in ("val", "test", "shift")}
    llm_usd = LLM_PRICES.cost(int(llm["test"]["llm_input_tokens"].mean()),
                              int(llm["test"]["llm_output_tokens"].mean()))
    print(f"router: {search.best_params_} · one LLM call ≈ ${llm_usd:.6f} (illustrative)")
    return {"splits": splits, "search": search, "llm": llm, "llm_usd": llm_usd}


def predict(model, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    proba = model.predict_proba(df["text"])
    return model.classes_[proba.argmax(axis=1)], proba.max(axis=1)


def challenge_1(ctx: dict) -> None:
    """Distil the teacher: harvest LLM labels on new-product tickets and retrain the student."""
    splits, llm, llm_usd = ctx["splits"], ctx["llm"], ctx["llm_usd"]
    train, val, test, shift = (splits[k] for k in ("train", "val", "test", "shift"))
    teacher_labels = llm["shift"]["llm_intent"].to_numpy(dtype=object)
    router = ctx["search"].best_estimator_
    params = ctx["search"].best_params_

    val_pred, val_conf = predict(router, val)
    tau = pick_tau(val_conf, val_pred, llm["val"]["llm_intent"].to_numpy(dtype=object), val["intent"], llm_usd)
    print(f"τ* chosen on validation: {tau}")

    harvest, hold = shift.iloc[:N_HARVEST], shift.iloc[N_HARVEST:]
    pseudo = teacher_labels[:N_HARVEST]
    usable = pd.notna(pseudo)
    print(f"harvest: {usable.sum()} of {N_HARVEST} LLM replies usable · pseudo-label accuracy "
          f"{accuracy(harvest['intent'][usable], pseudo[usable]):.3f} (we know the truth because the data is synthetic)")

    def retrain(mask: np.ndarray) -> Pipeline:
        texts = pd.concat([train["text"], harvest["text"][mask]], ignore_index=True)
        labels = np.concatenate([train["intent"].to_numpy(dtype=object), pseudo[mask]])
        return make_router(C=params["clf__C"], ngram_range=params["tfidf__ngram_range"]).fit(texts, labels)

    _, harvest_conf = predict(router, harvest)
    escalated_only = usable & (harvest_conf < tau)  # what production logs would really contain
    students = {"all usable harvest": retrain(usable), "escalated harvest only": retrain(escalated_only)}
    print(f"   (variant: only the {escalated_only.sum()} harvested tickets the router escalated at τ* get LLM labels)")

    y_hold, llm_hold = hold["intent"].to_numpy(), teacher_labels[N_HARVEST:]
    before_pred, before_conf = predict(router, hold)
    before_final, before_esc = cascade(before_conf, before_pred, llm_hold, tau)
    print(f"\nhold-out (other {len(hold)} shifted tickets) at τ* = {tau}")
    print(f"   teacher-free router BEFORE: accuracy {learnkit.stats.bootstrap_ci(accuracy, y_hold, before_pred, n_boot=N_BOOT)}"
          f" · escalated {learnkit.stats.bootstrap_ci(np.mean, before_esc.astype(float), n_boot=N_BOOT)}"
          f" · cascade accuracy {accuracy(y_hold, before_final):.3f}")
    results = {}
    for name, student in students.items():
        pred, conf = predict(student, hold)
        final, esc = cascade(conf, pred, llm_hold, tau)
        gain = learnkit.stats.paired_bootstrap(accuracy, y_hold, before_pred, pred, n_boot=N_BOOT)
        esc_change = learnkit.stats.paired_bootstrap(mean_flag, y_hold, before_esc, esc, n_boot=N_BOOT)
        test_change = learnkit.stats.paired_bootstrap(accuracy, test["intent"].to_numpy(), predict(router, test)[0],
                                                      predict(student, test)[0], n_boot=N_BOOT)
        results[name] = (gain, esc_change, test_change)
        print(f"   student ({name}): accuracy {learnkit.stats.bootstrap_ci(accuracy, y_hold, pred, n_boot=N_BOOT)}"
              f" · escalated {learnkit.stats.bootstrap_ci(np.mean, esc.astype(float), n_boot=N_BOOT)}"
              f" · cascade accuracy {accuracy(y_hold, final):.3f}")
        print(f"      accuracy gain {gain}\n      escalation change {esc_change}\n"
              f"      in-distribution test accuracy change {test_change}")

    gain, esc_change, test_change = results["all usable harvest"]
    assert gain.estimate > 0 and gain.excludes_zero, "distillation should teach the router the new vocabulary"
    assert esc_change.estimate < 0 and esc_change.excludes_zero, "the student should escalate fewer new-product tickets"
    assert not (test_change.estimate < 0 and test_change.excludes_zero), "in-distribution accuracy dropped"
    gain_e, esc_e, _ = results["escalated harvest only"]
    assert gain_e.estimate > 0 and esc_e.estimate < 0, "even the escalated-only harvest should help"
    print(f"   → escalated-only harvest: the accuracy-gain CI {'excludes' if gain_e.excludes_zero else 'includes'} 0 "
          f"({gain_e.low:+.2f} to {gain_e.high:+.2f}) — fewer labels, and 32 hold-out tickets are few: keep harvesting")
    print("✅ Challenge 1: 32 LLM-labelled tickets teach the router the new products; test accuracy holds")


def challenge_2(ctx: dict) -> None:
    """Calibrate, then threshold: temperature scaling vs the raw router."""
    splits, llm, llm_usd = ctx["splits"], ctx["llm"], ctx["llm_usd"]
    train, val, test = (splits[k] for k in ("train", "val", "test"))
    router = ctx["search"].best_estimator_
    # Fit the temperature on out-of-fold logits of the TRAINING set (ensemble=False → one refit model + one
    # temperature), so validation stays untouched for comparing log-loss and picking τ*.
    calibrated = CalibratedClassifierCV(clone(router), method="temperature", ensemble=False,
                                        cv=StratifiedKFold(5, shuffle=True, random_state=42))
    calibrated.fit(train["text"], train["intent"])
    beta = float(calibrated.calibrated_classifiers_[0].calibrators[0].beta_)
    print(f"fitted temperature T = 1 / beta_ = {1 / beta:.3f} ({'softens' if beta < 1 else 'sharpens'} the router)")

    by_hand = softmax(beta * router.decision_function(val["text"]), axis=1)
    learnkit.assert_close(by_hand, calibrated.predict_proba(val["text"]), atol=1e-9,
                          name="softmax(beta_ · logits) vs CalibratedClassifierCV.predict_proba")
    learnkit.assert_equal(calibrated.predict(test["text"]), router.predict(test["text"]),
                          name="temperature never changes the predicted intent")

    y_val = val["intent"].to_numpy()
    p_raw, p_cal = router.predict_proba(val["text"]), calibrated.predict_proba(val["text"])
    labels = router.classes_
    ll_raw, ll_cal = log_loss(y_val, p_raw, labels=labels), log_loss(y_val, p_cal, labels=labels)
    ll_change = learnkit.stats.paired_bootstrap(lambda y, p: log_loss(y, p, labels=labels), y_val, p_raw, p_cal,
                                                n_boot=N_BOOT)
    print(f"validation log-loss: raw {ll_raw:.4f} → temperature-scaled {ll_cal:.4f} · change {ll_change}")

    rows, escalated = [], {}
    y_test = test["intent"].to_numpy()
    llm_val, llm_test = (llm[k]["llm_intent"].to_numpy(dtype=object) for k in ("val", "test"))
    for name, model in (("raw router", router), ("temperature-scaled", calibrated)):
        val_pred, val_conf = predict(model, val)
        tau = pick_tau(val_conf, val_pred, llm_val, y_val, llm_usd)
        test_pred, test_conf = predict(model, test)
        final, esc = cascade(test_conf, test_pred, llm_test, tau)
        escalated[name] = (esc, test_conf)
        rows.append({"model": name, "τ* (validation)": tau, "test cascade accuracy": accuracy(y_test, final),
                     "test escalated": esc.mean(), "mean test confidence": test_conf.mean()})
    print(pd.DataFrame(rows).to_string(index=False, float_format=lambda v: f"{v:.3f}"))

    (esc_raw, conf_raw), (esc_cal, conf_cal) = escalated["raw router"], escalated["temperature-scaled"]
    jaccard = (esc_raw & esc_cal).sum() / max(1, (esc_raw | esc_cal).sum())
    rho = spearmanr(conf_raw, conf_cal).statistic
    k = int(esc_raw.sum())
    same_budget = len(set(np.argsort(conf_raw)[:k]) & set(np.argsort(conf_cal)[:k]))
    print(f"escalated sets at each model's own τ*: {esc_raw.sum()} vs {esc_cal.sum()} tickets, Jaccard overlap {jaccard:.2f}")
    print(f"confidence ranking: Spearman ρ = {rho:.4f} · with the same budget of {k} escalations, "
          f"{same_budget} of {k} tickets are identical")
    assert beta > 0
    assert rho > 0.95, "temperature scaling should (almost) preserve the confidence ranking"
    assert same_budget >= k - 2, "with an equal escalation budget the escalated tickets should barely change"
    print("   → answer: temperature scaling mainly changes the number τ* (softmax(z / T) keeps every argmax and, with"
          " 8 classes, almost every confidence rank); the escalated tickets barely change")
    print("✅ Challenge 2: temperature scaling moves τ*, not the predicted intents or (almost) the ranking")


if __name__ == "__main__":
    learnkit.setup()
    # Same cap as the notebook executor: on 300 short tickets, dozens of OpenMP threads cost more than they save
    # (about 6× slower uncapped on a 24-core machine).
    threadpool_limits(limits=2)
    context = setup()
    print("\n=== Challenge 1 — distil the teacher ===")
    challenge_1(context)
    print("\n=== Challenge 2 — calibrate, then threshold ===")
    challenge_2(context)
    print("\n✅ Notebook 06 challenge solutions passed")
