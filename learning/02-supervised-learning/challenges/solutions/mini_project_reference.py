"""Reference solution of the Folder 02 mini-project — "Ticket triage router".

Run from `learning/`:

    uv run python 02-supervised-learning/challenges/solutions/mini_project_reference.py

The brief (see `challenges/README.md`): ship a support-ticket router that tries a classic model first, escalates
low-confidence tickets to an LLM, and justifies its escalation threshold with a cost-versus-quality curve.
This reference solution:

1. tunes the TF-IDF + logistic-regression router on the 300 training tickets (5-fold CV, log-loss);
2. reads zero-shot LLM answers for the validation, test and shifted tickets from the committed *synthetic*
   fixture through `learnkit.llm` (fixture backend: no network, no cost);
3. sweeps the escalation threshold τ on the 100 VALIDATION tickets, draws the cost-versus-quality curve and
   picks τ* by illustrative total cost (misrouted tickets + LLM calls);
4. stress-tests the choice: how τ* moves when the LLM gets more expensive, and the break-even LLM price;
5. reports test accuracy, escalation share and cost per 1,000 tickets with bootstrap 95% CIs for three
   policies (classifier only, LLM only, cascade at τ*);
6. replays the cascade on 64 tickets about two products launched after training and checks that an
   escalation-rate alarm fires there, and not on the healthy test batch;
7. prints a one-screen decision memo.

The figure is written to `learning/.cache/artifacts/02/` (git-ignored). Every price is ILLUSTRATIVE: replace
the constants with current prices before quoting any dollar figure.
"""

import learnkit  # noqa: I001  (import learnkit first: it points every cache at learning/.cache)

import sys
import textwrap
import time

import matplotlib
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

matplotlib.use("Agg")  # headless (repo rule 04): select the backend before pyplot is imported
import matplotlib.pyplot as plt  # noqa: E402

sys.dont_write_bytecode = True  # importing the sibling helper must not leave a __pycache__/ next to it
from ticket_router_data import ask_llm, load_splits  # noqa: E402  (the shared helper in this folder)

N_BOOT = 1000
MISROUTE_USD = 0.40  # ILLUSTRATIVE cost of one misrouted ticket (an agent re-triages it), as in notebook 06
LLM_PRICES = learnkit.meters.CostModel(0.50, 2.00, name="ILLUSTRATIVE mid-tier LLM prices")
TAUS = [*np.round(np.arange(0.0, 1.0001, 0.025), 3), np.inf]  # τ = ∞ escalates every ticket
PRICE_MULTIPLIERS = (1, 10, 100, 300, 1000, 3000)  # stress test: what if an LLM call cost this many times more?
ALARM_SIGMAS = 3.0  # escalation-rate alarm: validation share + 3 binomial standard errors for the batch size


def accuracy(y_true, y_pred) -> float:
    return float(np.mean(np.asarray(y_true, dtype=object) == np.asarray(y_pred, dtype=object)))


def mean_of(_y, values) -> float:
    """Mean of a per-ticket quantity; the signature matches learnkit.stats.paired_bootstrap metrics."""
    return float(np.mean(values))


def make_router(C: float = 1.0, ngram_range: tuple[int, int] = (1, 1)) -> Pipeline:
    return Pipeline([("tfidf", TfidfVectorizer(sublinear_tf=True, ngram_range=ngram_range)),
                     ("clf", LogisticRegression(C=C, max_iter=5000))])


def tune_router(train: pd.DataFrame) -> GridSearchCV:
    """Notebook 06's search: 5-fold CV inside the training tickets only, scored by log-loss."""
    search = GridSearchCV(make_router(), {"tfidf__ngram_range": [(1, 1), (1, 2)], "clf__C": [1, 10, 100]},
                          cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="neg_log_loss")
    return search.fit(train["text"], train["intent"])


def predict(model, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """The router's intent and its confidence (the top predicted probability) for every ticket."""
    proba = model.predict_proba(df["text"])
    return model.classes_[proba.argmax(axis=1)], proba.max(axis=1)


def cascade(confidence, clf_labels, llm_labels, tau: float) -> tuple[np.ndarray, np.ndarray]:
    """Escalate tickets with confidence < tau; an unusable LLM reply (None) falls back to the classifier."""
    escalate = np.asarray(confidence) < tau
    final = np.where(escalate & pd.notna(llm_labels), llm_labels, clf_labels)
    return final, escalate


def ticket_costs(final, escalated, y_true, llm_usd: float) -> np.ndarray:
    """Illustrative cost of every ticket: a misroute penalty when wrong, plus one LLM call when escalated."""
    wrong = np.asarray(final, dtype=object) != np.asarray(y_true, dtype=object)
    return MISROUTE_USD * wrong + llm_usd * np.asarray(escalated, dtype=float)


def sweep(confidence, clf_labels, llm_labels, y_true, llm_usd: float) -> pd.DataFrame:
    """Accuracy, escalation share and cost per 1,000 tickets at every τ: the cost-versus-quality curve."""
    rows = []
    for tau in TAUS:
        final, esc = cascade(confidence, clf_labels, llm_labels, tau)
        rows.append({"tau": tau, "escalated": esc.mean(), "accuracy": accuracy(y_true, final),
                     "llm_usd_per_1k": 1000 * llm_usd * esc.mean(),
                     "total_usd_per_1k": 1000 * ticket_costs(final, esc, y_true, llm_usd).mean()})
    return pd.DataFrame(rows)


def cheapest_tau(curve: pd.DataFrame, llm_price_multiplier: float = 1.0) -> float:
    """τ with the lowest total cost (ties → the lowest τ, i.e. the fewest escalations)."""
    total = 1000 * MISROUTE_USD * (1 - curve["accuracy"]) + llm_price_multiplier * curve["llm_usd_per_1k"]
    return float(curve["tau"].iloc[int(np.argmin(total.to_numpy()))])


def alarm_limit(share: float, batch_size: int) -> float:
    """Upper control limit for the escalation share of a batch (binomial, ALARM_SIGMAS standard errors)."""
    return share + ALARM_SIGMAS * np.sqrt(share * (1 - share) / batch_size)


def save_curve(val_curve: pd.DataFrame, test_curve: pd.DataFrame, tau_star: float) -> str:
    """Two panels: accuracy against LLM spend, and total cost against τ; returns the path relative to learning/."""
    star = val_curve[val_curve["tau"] == tau_star].iloc[0]
    fig, (left, right) = plt.subplots(1, 2, figsize=(12, 4.5))
    left.plot(val_curve["llm_usd_per_1k"], val_curve["accuracy"], "o-", ms=3, color="#4C72B0", label="validation")
    left.scatter([star["llm_usd_per_1k"]], [star["accuracy"]], s=160, facecolors="none", edgecolors="#C44E52",
                 lw=2, label=f"τ* = {tau_star}")
    left.annotate("classifier only (τ = 0)", (val_curve["llm_usd_per_1k"].iloc[0], val_curve["accuracy"].iloc[0]),
                  textcoords="offset points", xytext=(8, -12), fontsize=8)
    left.annotate("LLM for every ticket (τ = ∞)", (val_curve["llm_usd_per_1k"].iloc[-1],
                                                     val_curve["accuracy"].iloc[-1]),
                  textcoords="offset points", xytext=(-150, -14), fontsize=8)
    left.set(xlabel="LLM spend per 1,000 tickets (illustrative USD)", ylabel="routing accuracy",
             title="Cost versus quality: one point per threshold τ")
    left.legend(loc="lower right")
    finite = val_curve[np.isfinite(val_curve["tau"])]
    right.plot(finite["tau"], finite["total_usd_per_1k"], color="#4C72B0", label="validation (chooses τ*)")
    finite_test = test_curve[np.isfinite(test_curve["tau"])]
    right.plot(finite_test["tau"], finite_test["total_usd_per_1k"], ls="--", color="#55A868",
               label="test (reported, never used to choose)")
    right.axvline(tau_star, color="#C44E52", ls=":", label=f"τ* = {tau_star}")
    right.set(xlabel="escalation threshold τ (escalate when confidence < τ)",
              ylabel="misroutes + LLM calls, USD per 1,000 tickets", title="Illustrative total cost")
    right.legend(loc="upper right")
    path = learnkit.artifact_path("02", "mini_project_cost_quality.png")
    fig.savefig(path, dpi=110)
    plt.close(fig)
    return str(path.relative_to(learnkit.LEARNING_ROOT) if path.is_relative_to(learnkit.LEARNING_ROOT) else path)


def main() -> None:
    start = time.perf_counter()
    splits = load_splits()
    train, val, test, shift = (splits[k] for k in ("train", "val", "test", "shift"))
    search = tune_router(train)
    router = search.best_estimator_
    llm = {name: ask_llm(splits[name]) for name in ("val", "test", "shift")}
    llm_usd = LLM_PRICES.cost(int(llm["test"]["llm_input_tokens"].mean()), int(llm["test"]["llm_output_tokens"].mean()))
    print(f"router: {search.best_params_} · one LLM call ≈ ${llm_usd:.6f} ({LLM_PRICES.name}) · "
          f"misroute ${MISROUTE_USD:.2f} (ILLUSTRATIVE)")
    print(f"tickets: {len(train)} train · {len(val)} validation · {len(test)} test · {len(shift)} shifted "
          "(synthetic; LLM answers from the synthetic fixture)")

    labels = {name: llm[name]["llm_intent"].to_numpy(dtype=object) for name in llm}
    preds = {name: predict(router, df) for name, df in (("val", val), ("test", test), ("shift", shift))}
    truth = {name: df["intent"].to_numpy(dtype=object) for name, df in (("val", val), ("test", test),
                                                                      ("shift", shift))}

    # --- 1. The cost-versus-quality curve on VALIDATION, and τ* ------------------------------------------
    val_curve = sweep(preds["val"][1], preds["val"][0], labels["val"], truth["val"], llm_usd)
    test_curve = sweep(preds["test"][1], preds["test"][0], labels["test"], truth["test"], llm_usd)
    tau_star = cheapest_tau(val_curve)
    star = val_curve[val_curve["tau"] == tau_star].iloc[0]
    shown = val_curve[val_curve["tau"].isin([0.0, 0.25, 0.5, 0.6, 0.7, tau_star, 0.8, 0.9, 1.0, np.inf])]
    print("\n1) cost-versus-quality curve on the 100 VALIDATION tickets (a selection of thresholds):")
    print(shown.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    print(f"   → τ* = {tau_star}: escalate {star['escalated']:.0%} of tickets, validation accuracy "
          f"{star['accuracy']:.3f}, ${star['total_usd_per_1k']:.2f} per 1,000 tickets (illustrative)")
    assert 0 < tau_star < np.inf, "τ* should be a real cascade, neither 'never escalate' nor 'always escalate'"
    assert (np.diff(val_curve["escalated"].to_numpy()) >= 0).all(), "escalation can only grow with τ"
    figure = save_curve(val_curve, test_curve, tau_star)
    print(f"   figure: {figure}")

    # --- 2. Stress test: the threshold is a business decision ---------------------------------------------
    stress_rows = []
    for multiplier in PRICE_MULTIPLIERS:
        tau_m = cheapest_tau(val_curve, multiplier)
        stress_rows.append({"LLM price ×": multiplier, "one call (USD)": multiplier * llm_usd, "τ*": tau_m,
                            "escalated": val_curve.loc[val_curve["tau"] == tau_m, "escalated"].iloc[0]})
    stress = pd.DataFrame(stress_rows)
    base = val_curve.iloc[0]  # τ = 0: classifier only
    val_break_even = (star["accuracy"] - base["accuracy"]) * MISROUTE_USD / star["escalated"]
    print("\n2) stress test on validation: τ* as the LLM gets more expensive")
    print(stress.to_string(index=False, float_format=lambda v: f"{v:.4g}"))
    print(f"   validation break-even: the τ* cascade beats the classifier alone while one LLM call costs less than "
          f"≈ ${val_break_even:.3f} (optimistic: the same 100 tickets chose τ*; step 3 repeats it on test)")
    taus = stress["τ*"].to_numpy()
    assert (np.diff(taus) <= 0).all(), "a pricier LLM can only lower τ* (fewer escalations)"
    assert taus[-1] < tau_star, "at a high enough LLM price the cheapest policy escalates less"

    # --- 3. Test: three policies, bootstrap 95% CIs -------------------------------------------------------
    y_test = truth["test"]
    clf_test, conf_test = preds["test"]
    llm_only = np.where(pd.notna(labels["test"]), labels["test"], None)  # no classifier: unusable = misroute
    cascade_test, esc_test = cascade(conf_test, clf_test, labels["test"], tau_star)
    policies = {"classifier only": (clf_test, np.zeros(len(y_test), dtype=bool)),
                "LLM only": (llm_only, np.ones(len(y_test), dtype=bool)),
                f"cascade, τ* = {tau_star}": (cascade_test, esc_test)}
    costs = {name: 1000 * ticket_costs(final, esc, y_test, llm_usd) for name, (final, esc) in policies.items()}
    table = pd.DataFrame({
        name: {"accuracy (95% CI)": str(learnkit.stats.bootstrap_ci(accuracy, y_test, final, n_boot=N_BOOT)),
               "escalated": f"{esc.mean():.1%}",
               "USD per 1,000 tickets (95% CI)": str(learnkit.stats.bootstrap_ci(np.mean, costs[name],
                                                                                 n_boot=N_BOOT))}
        for name, (final, esc) in policies.items()}).T
    print(f"\n3) TEST ({len(y_test)} tickets, never used for any choice):")
    print(table.to_string())
    cascade_name = f"cascade, τ* = {tau_star}"
    vs_clf = learnkit.stats.paired_bootstrap(accuracy, y_test, clf_test, cascade_test, n_boot=N_BOOT)
    vs_llm = learnkit.stats.paired_bootstrap(accuracy, y_test, llm_only, cascade_test, n_boot=N_BOOT)
    cost_vs_clf = learnkit.stats.paired_bootstrap(mean_of, y_test, costs["classifier only"], costs[cascade_name],
                                                  n_boot=N_BOOT)
    cost_vs_llm = learnkit.stats.paired_bootstrap(mean_of, y_test, costs["LLM only"], costs[cascade_name],
                                                  n_boot=N_BOOT)
    print(f"   cascade − classifier: accuracy {vs_clf} · USD per 1,000 {cost_vs_clf}")
    print(f"   cascade − LLM only:   accuracy {vs_llm} · USD per 1,000 {cost_vs_llm}")
    test_break_even = vs_clf.estimate * MISROUTE_USD / max(esc_test.mean(), 1e-9)
    print(f"   test break-even: the cascade stays cheaper than the classifier alone while one LLM call costs less "
          f"than ≈ ${test_break_even:.3f} ({test_break_even / llm_usd:,.0f}× the illustrative price)")
    assert vs_clf.estimate >= 0, "the cascade should not route worse than the classifier alone"
    assert vs_llm.estimate > 0 and vs_llm.excludes_zero, "the cascade should beat the LLM alone beyond noise"
    assert cost_vs_llm.estimate < 0, "the cascade should be cheaper than sending every ticket to the LLM"
    assert costs[cascade_name].mean() <= costs["classifier only"].mean(), "τ* should not cost more than no LLM"

    # --- 4. Shift: tickets about products launched after training ------------------------------------------
    y_shift = truth["shift"]
    clf_shift, conf_shift = preds["shift"]
    cascade_shift, esc_shift = cascade(conf_shift, clf_shift, labels["shift"], tau_star)
    shift_gain = learnkit.stats.paired_bootstrap(accuracy, y_shift, clf_shift, cascade_shift, n_boot=N_BOOT)
    healthy_limit = alarm_limit(star["escalated"], len(y_test))
    shift_limit = alarm_limit(star["escalated"], len(y_shift))
    print(f"\n4) SHIFT ({len(y_shift)} tickets about two new products, at τ* = {tau_star}):")
    print(f"   classifier only {accuracy(y_shift, clf_shift):.3f} → cascade {accuracy(y_shift, cascade_shift):.3f} "
          f"· gain {shift_gain}")
    print(f"   escalation alarm (validation share {star['escalated']:.0%} + {ALARM_SIGMAS:g} binomial SE): "
          f"test batch {esc_test.mean():.1%} vs limit {healthy_limit:.1%} → "
          f"{'ALARM' if esc_test.mean() > healthy_limit else 'ok'} · shifted batch {esc_shift.mean():.1%} vs limit "
          f"{shift_limit:.1%} → {'ALARM' if esc_shift.mean() > shift_limit else 'ok'}")
    assert shift_gain.estimate > 0 and shift_gain.excludes_zero, "under shift the LLM fallback should rescue accuracy"
    assert esc_test.mean() <= healthy_limit, "the alarm must stay quiet on a healthy batch"
    assert esc_shift.mean() > shift_limit, "the alarm must fire on the shifted batch"

    # --- 5. The decision memo ------------------------------------------------------------------------------
    spend_share = costs[cascade_name].mean() / costs["LLM only"].mean()
    verdict = "beyond noise" if vs_clf.excludes_zero else f"NOT beyond noise on {len(y_test)} tickets"
    memo = {
        "Recommendation": f"ship the classifier-first cascade with τ* = {tau_star}: tickets whose router confidence "
                          f"is below {tau_star} go to the LLM, about {esc_test.mean():.0%} of traffic.",
        "Why this τ": "on validation it minimizes misroutes + LLM calls. Lower thresholds leave fixable misroutes on "
                      "the table; higher ones pay for LLM calls that stop improving accuracy "
                      f"(curve: {figure}).",
        "Evidence": f"on {len(y_test)} test tickets the cascade routes {accuracy(y_test, cascade_test):.3f} correctly, "
                    f"against {accuracy(y_test, clf_test):.3f} for the classifier alone (gain {vs_clf.estimate:+.3f}, "
                    f"95% CI {vs_clf.low:+.3f} to {vs_clf.high:+.3f}: {verdict}) and {accuracy(y_test, llm_only):.3f} "
                    f"for the LLM alone (gain {vs_llm.estimate:+.3f}, CI {vs_llm.low:+.3f} to {vs_llm.high:+.3f}).",
        "Cost": f"{spend_share:.0%} of the always-LLM cost per ticket (misroutes included). On test the cascade stays "
                f"cheaper than the classifier alone until one LLM call costs ≈ ${test_break_even:.3f}, "
                f"{test_break_even / llm_usd:,.0f}× the illustrative price.",
        "Risk": f"on new products the classifier alone falls to {accuracy(y_shift, clf_shift):.3f}; the cascade holds "
                f"{accuracy(y_shift, cascade_shift):.3f} by escalating {esc_shift.mean():.0%} of them.",
        "Monitoring": f"alert when a batch's escalation share exceeds the validation share + {ALARM_SIGMAS:g} "
                      f"standard errors ({healthy_limit:.0%} for a batch of {len(y_test)}). When it fires, label the "
                      "escalated tickets with the LLM, retrain (notebook 06, Challenge 1) and re-pick τ on fresh "
                      "validation data.",
        "Caveats": "synthetic tickets and fixture LLM answers; illustrative prices; τ was chosen on 100 validation "
                   "tickets. Re-validate on real traffic before trusting any number above.",
    }
    print("\n5) DECISION MEMO — ticket triage router (synthetic data, ILLUSTRATIVE prices)")
    for heading, text in memo.items():
        print(textwrap.fill(f"{heading}: {text}", width=112, initial_indent="   • ", subsequent_indent="     "))
    print(f"\nruntime {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    learnkit.setup()
    threadpool_limits(limits=2)  # 300 short tickets: dozens of OpenMP threads cost more than they save
    main()
    print("✅ Mini-project reference solution passed")
