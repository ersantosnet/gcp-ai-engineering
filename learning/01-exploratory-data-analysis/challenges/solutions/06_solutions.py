"""Solutions to the 🧩 challenges of 06_from_eda_to_data_contracts.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/06_solutions.py

A solutions file cannot import from a notebook, so the first section is a compact copy of the
contract library built in the notebook (same names and signatures).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import learnkit  # noqa: E402  (import before other heavy libs: sets caches)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from scipy import stats  # noqa: E402
from sklearn.datasets import fetch_openml  # noqa: E402

# --------------------------------------------------------------------------------------------
# The notebook's contract library (compact copy)
# --------------------------------------------------------------------------------------------
EPS = 1e-4


def psi(reference, current, bins: int = 10, eps: float = EPS) -> float:
    """Population Stability Index: reference-quantile bins (numeric) or categories, ε-floored."""
    ref, cur = pd.Series(reference).dropna(), pd.Series(current).dropna()
    if pd.api.types.is_numeric_dtype(ref) and not pd.api.types.is_bool_dtype(ref):
        r, c = ref.to_numpy(dtype=float), cur.to_numpy(dtype=float)
        inner = np.unique(np.quantile(r, np.linspace(0, 1, bins + 1)))[1:-1]
        p = np.bincount(np.searchsorted(inner, r, side="right"), minlength=inner.size + 1) / r.size
        q = np.bincount(np.searchsorted(inner, c, side="right"), minlength=inner.size + 1) / c.size
    else:
        ref, cur = ref.astype(str), cur.astype(str)
        cats = sorted(set(ref) | set(cur))
        p = ref.value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy(dtype=float)
        q = cur.value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy(dtype=float)
    p, q = np.maximum(p, eps), np.maximum(q, eps)
    p, q = p / p.sum(), q / q.sum()
    return float(np.sum((q - p) * np.log(q / p)))


def ks_statistic(a, b) -> float:
    """Two-sample KS statistic: the largest vertical gap between the two ECDFs."""
    a, b = np.sort(np.asarray(a, dtype=float)), np.sort(np.asarray(b, dtype=float))
    grid = np.concatenate([a, b])
    gap = np.searchsorted(a, grid, side="right") / a.size - np.searchsorted(b, grid, side="right") / b.size
    return float(np.max(np.abs(gap)))


@dataclass
class CheckResult:
    """One row of a contract report."""

    name: str
    column: str | None
    passed: bool
    observed: str
    expected: str
    severity: str = "error"


Check = Callable[..., CheckResult]


class ContractReport:
    """All results for one batch; `passed` is False as soon as one *error* check fails."""

    def __init__(self, contract_name: str, results: list[CheckResult], n_rows: int) -> None:
        self.contract_name, self.results, self.n_rows = contract_name, results, n_rows

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results if r.severity == "error")

    @property
    def failures(self) -> list[CheckResult]:
        return [r for r in self.results if not r.passed]

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([{"status": "✅" if r.passed else ("❌" if r.severity == "error" else "⚠️"),
                              "check": r.name, "column": r.column or "—", "observed": r.observed,
                              "expected": r.expected, "severity": r.severity} for r in self.results])

    def summary(self) -> str:
        n_err = sum(r.severity == "error" for r in self.failures)
        verdict = "PASSED" if self.passed else "FAILED"
        head = (f"{'✅' if self.passed else '❌'} contract {self.contract_name!r} {verdict} on {self.n_rows:,} "
                f"rows: {len(self.results) - len(self.failures)}/{len(self.results)} checks passed, "
                f"{n_err} error(s), {len(self.failures) - n_err} warning(s)")
        lines = [f"  {'❌' if r.severity == 'error' else '⚠️'} {r.name}({r.column or 'table'}): observed "
                 f"{r.observed} · expected {r.expected}" for r in self.failures]
        return "\n".join([head, *lines])


class ContractViolation(AssertionError):
    """Raised by Contract.enforce: str(err) is the readable summary, err.report the full report."""

    def __init__(self, report: ContractReport) -> None:
        super().__init__(report.summary())
        self.report = report


class Contract:
    """A named list of checks: validate() never raises, enforce() raises ContractViolation."""

    def __init__(self, name: str, checks: Sequence[Check]) -> None:
        self.name, self.checks = name, list(checks)

    def validate(self, df: pd.DataFrame, reference: pd.DataFrame | None = None) -> ContractReport:
        results = []
        for check in self.checks:
            try:
                results.append(check(df, reference))
            except Exception as err:  # a crashing check is a failed check, not a crashed pipeline
                results.append(CheckResult(getattr(check, "__name__", "check"), getattr(check, "column", None),
                                           False, f"check crashed: {type(err).__name__}: {err}", "check runs"))
        return ContractReport(self.name, results, len(df))

    def enforce(self, df: pd.DataFrame, reference: pd.DataFrame | None = None) -> ContractReport:
        report = self.validate(df, reference)
        if not report.passed:
            raise ContractViolation(report)
        return report


def _named(check, name: str, column: str | None, **params):
    check.__name__, check.column, check.params = name, column, params
    return check


KINDS = {
    "numeric": lambda s: pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s),
    "integer": pd.api.types.is_integer_dtype,
    "float": pd.api.types.is_float_dtype,
    "string": pd.api.types.is_string_dtype,
    "datetime": pd.api.types.is_datetime64_any_dtype,
    "bool": pd.api.types.is_bool_dtype,
}


def expect_columns(cols: Sequence[str], strict: bool = True, *, severity: str = "error") -> Check:
    want = list(cols)

    def check(df, reference=None):
        missing = [c for c in want if c not in df.columns]
        extra = [c for c in df.columns if c not in want] if strict else []
        ok = not missing and not extra
        return CheckResult("columns", None, ok, "as expected" if ok else f"missing {missing} · unexpected {extra}",
                           f"{'exactly' if strict else 'at least'} {len(want)} columns", severity)

    return _named(check, "columns", None, cols=want, strict=strict)


def expect_dtype(col: str, kind: str, *, severity: str = "error") -> Check:
    def check(df, reference=None):
        return CheckResult("dtype", col, bool(KINDS[kind](df[col])), str(df[col].dtype), kind, severity)

    return _named(check, "dtype", col, kind=kind)


def expect_range(col: str, min: float | None = None, max: float | None = None, *,
                 severity: str = "error") -> Check:
    expected = f"within [{'-∞' if min is None else f'{min:,.4g}'}, {'+∞' if max is None else f'{max:,.4g}'}]"

    def check(df, reference=None):
        s = df[col].dropna()
        bad = ((s < min) if min is not None else False) | ((s > max) if max is not None else False)
        n_bad = int(np.sum(bad))
        return CheckResult("range", col, n_bad == 0, f"range [{s.min():,.4g}, {s.max():,.4g}], "
                           f"{n_bad} row(s) outside ({n_bad / (len(s) or 1):.1%})", expected, severity)

    return _named(check, "range", col, min=min, max=max)


def expect_null_budget(col: str, max_fraction: float, *, severity: str = "error") -> Check:
    def check(df, reference=None):
        n_null = int(df[col].isna().sum())
        frac = n_null / (len(df) or 1)
        return CheckResult("null_budget", col, frac <= max_fraction, f"{frac:.1%} null ({n_null} rows)",
                           f"≤ {max_fraction:.1%} null", severity)

    return _named(check, "null_budget", col, max_fraction=max_fraction)


def expect_unique(col: str, *, severity: str = "error") -> Check:
    def check(df, reference=None):
        n_dup = int(df[col].dropna().duplicated().sum())
        return CheckResult("unique", col, n_dup == 0, f"{n_dup} duplicated value(s)", "0 duplicates", severity)

    return _named(check, "unique", col)


def expect_allowed(col: str, values, *, severity: str = "error") -> Check:
    allowed = sorted(set(values), key=str)

    def check(df, reference=None):
        s = df[col].dropna()
        unexpected = s[~s.isin(allowed)].value_counts()
        observed = "only known values" if unexpected.empty else "unexpected " + ", ".join(
            f"{v!r} ({n} rows)" for v, n in unexpected.head(3).items())
        return CheckResult("allowed", col, unexpected.empty, observed, f"one of {len(allowed)} known values", severity)

    return _named(check, "allowed", col, values=allowed)


def _baseline(col: str, reference: pd.DataFrame | None, embedded: pd.Series | None) -> pd.Series | None:
    if reference is not None and col in reference:
        return reference[col].dropna()
    return None if embedded is None else pd.Series(embedded).dropna()


def expect_psi_below(col: str, max_psi: float = 0.25, bins: int = 10, *, baseline: pd.Series | None = None,
                     min_rows: int = 100, severity: str = "error") -> Check:
    def check(df, reference=None):
        base, cur = _baseline(col, reference, baseline), df[col].dropna()
        if base is None or len(cur) < min_rows:
            return CheckResult("psi", col, False, "not evaluated", f"PSI < {max_psi:g}", "warn")
        value = psi(base, cur, bins=bins)
        return CheckResult("psi", col, value < max_psi, f"PSI {value:.3f}", f"PSI < {max_psi:g}", severity)

    return _named(check, "psi", col, max_psi=max_psi, bins=bins, min_rows=min_rows)


def expect_ks_below(col: str, max_stat: float = 0.1, *, baseline: pd.Series | None = None,
                    min_rows: int = 100, severity: str = "error") -> Check:
    def check(df, reference=None):
        base, cur = _baseline(col, reference, baseline), df[col].dropna()
        if base is None or len(cur) < min_rows:
            return CheckResult("ks", col, False, "not evaluated", f"KS < {max_stat:g}", "warn")
        d, p = ks_statistic(base, cur), stats.ks_2samp(base, cur).pvalue
        return CheckResult("ks", col, d < max_stat, f"KS {d:.3f} (p = {p:.2g})", f"KS < {max_stat:g}", severity)

    return _named(check, "ks", col, max_stat=max_stat, min_rows=min_rows)


def _kind_of(s: pd.Series) -> str:
    return next((k for k in ("bool", "datetime", "integer", "float", "string") if KINDS[k](s)), "string")


def contract_from_profile(reference_df: pd.DataFrame, *, name: str = "derived", range_margin: float = 0.5,
                          null_slack: float = 0.02, max_categories: int = 20, max_psi: float = 0.25,
                          max_ks: float = 0.1, unique_cols: Sequence[str] | None = None) -> Contract:
    """EDA findings → checks: columns, dtypes, null rates + slack, ids, categories, ranges, drift baselines."""
    checks: list[Check] = [expect_columns(list(reference_df.columns), strict=True)]
    for col in reference_df.columns:
        s, kind = reference_df[col], _kind_of(reference_df[col])
        checks += [expect_dtype(col, kind), expect_null_budget(col, round(float(s.isna().mean()) + null_slack, 4))]
        n_unique = s.nunique(dropna=True)
        is_id = col in unique_cols if unique_cols is not None else (kind == "string" and n_unique == s.notna().sum())
        if is_id:
            checks.append(expect_unique(col))
        elif kind in ("string", "bool") and n_unique <= max_categories:
            if kind == "string":
                checks.append(expect_allowed(col, s.dropna().unique()))
            checks.append(expect_psi_below(col, max_psi=max_psi, baseline=s))
        elif kind in ("integer", "float"):
            lo, hi = float(s.min()), float(s.max())
            lower = lo - range_margin * (hi - lo)
            lower = max(lower, 0.0) if lo >= 0 else lower
            checks += [expect_range(col, min=round(lower, 4), max=round(hi + range_margin * (hi - lo), 4)),
                       expect_psi_below(col, max_psi=max_psi, baseline=s),
                       expect_ks_below(col, max_stat=max_ks, baseline=s)]
    return Contract(name, checks)


# The notebook's ticket batches (same code, same seeds → the same rows)
FOOTER = ("\n\n--\nSent from my phone. CONFIDENTIALITY NOTICE: this e-mail and any attachments are meant only for "
          "the named recipient. If you received it in error, please delete it.")


def add_monitoring_features(df: pd.DataFrame) -> pd.DataFrame:
    return df.assign(text_chars=df["text"].str.len().astype("int64"))


def make_next_month_batch(n: int = 1000, *, seed: int = 2026, inject: bool = True) -> pd.DataFrame:
    r = np.random.default_rng(seed)
    b = learnkit.data.make_support_tickets(n, seed=seed)
    day = b["created_at"].dt.normalize()
    offset = pd.to_timedelta((day - day.min()).dt.days % 28, unit="D")
    b["created_at"] = pd.Timestamp("2026-04-06") + offset + (b["created_at"] - day)
    b["ticket_id"] = [f"T{300000 + i}" for i in range(n)]
    if not inject:
        return add_monitoring_features(b)
    b.loc[r.random(n) < 0.08, "channel"] = "whatsapp"
    b["product"] = b["product"].replace({"Atlas Router": "Atlas Router 2"})
    b["text"] = b["text"].str.replace("Atlas Router", "Atlas Router 2", regex=False)
    email = b["channel"] == "email"
    b.loc[email, "text"] = b.loc[email, "text"] + FOOTER
    tz_bug = r.random(n) < 0.10
    b.loc[tz_bug, "resolution_minutes"] = (b.loc[tz_bug, "resolution_minutes"] - 60).round(1)
    b.loc[(b["priority"] == "high") & (r.random(n) < 0.6), "priority"] = "urgent"
    b.loc[r.random(n) < 0.12, "customer_id"] = None
    retries = b.sample(frac=0.03, random_state=seed)
    b = pd.concat([b, retries.assign(created_at=retries["created_at"] + pd.Timedelta(seconds=30))], ignore_index=True)
    return add_monitoring_features(b.sort_values("created_at", kind="stable").reset_index(drop=True))


# --------------------------------------------------------------------------------------------
# Challenge 1 — a token budget and a PII scan as contract checks
# --------------------------------------------------------------------------------------------
EMAIL_RE = r"[\w.+-]+@[\w-]+\.[\w.]+"
PHONE_RE = r"\(\d{3}\)\s?\d{3}-\d{4}"


def token_counter() -> tuple[Callable[[str], int], str]:
    """tiktoken's o200k_base if it is installed (and its file is cached), else ≈ 4 characters per token."""
    try:
        import tiktoken

        encoding = tiktoken.get_encoding("o200k_base")
    except Exception:  # not installed, or the encoding file cannot be fetched offline
        return (lambda text: max(1, round(len(text) / 4))), "characters / 4"
    return (lambda text: len(encoding.encode(text))), "tiktoken o200k_base"


def expect_token_budget(col: str, max_p95: float, *, count_tokens: Callable[[str], int] | None = None,
                        severity: str = "error") -> Check:
    """The 95th percentile of tokens per row stays ≤ max_p95 (a prompt-cost / context-window budget)."""
    counter, method = (count_tokens, "custom counter") if count_tokens is not None else token_counter()

    def check(df, reference=None):
        tokens = df[col].dropna().map(counter)
        p95 = float(np.percentile(tokens, 95))
        return CheckResult("token_budget", col, p95 <= max_p95, f"p95 {p95:.0f} tokens, mean {tokens.mean():.1f} "
                           f"({method})", f"p95 ≤ {max_p95:g} tokens", severity)

    return _named(check, "token_budget", col, max_p95=max_p95)


def pii_hits(texts: pd.Series) -> pd.DataFrame:
    """Boolean e-mail / phone hits per row (the matches themselves are never returned or printed)."""
    s = texts.fillna("")
    return pd.DataFrame({"email": s.str.contains(EMAIL_RE, regex=True),
                         "phone": s.str.contains(PHONE_RE, regex=True)})


def expect_no_pii(col: str, *, severity: str = "error") -> Check:
    """No row contains an e-mail address or a phone number (regex scan; reports counts only)."""
    def check(df, reference=None):
        hits = pii_hits(df[col])
        n_bad = int(hits.any(axis=1).sum())
        return CheckResult("no_pii", col, n_bad == 0, f"{n_bad} row(s) with PII ({int(hits['email'].sum())} "
                           f"e-mail, {int(hits['phone'].sum())} phone)", "0 rows with e-mails or phone numbers",
                           severity)

    return _named(check, "no_pii", col)


def redact(df: pd.DataFrame, col: str = "text") -> pd.DataFrame:
    """Replace e-mail addresses and phone numbers by placeholders (names need NER, not a regex)."""
    text = df[col].str.replace(EMAIL_RE, "[EMAIL]", regex=True).str.replace(PHONE_RE, "[PHONE]", regex=True)
    return add_monitoring_features(df.assign(**{col: text}))


def challenge_1() -> None:
    """Add expect_token_budget(col, max_p95) and expect_no_pii(col) to the ticket contract:
    which batch fails which check?"""
    print("\n🧩 Challenge 1 — token budget + PII checks on the ticket contract")
    reference = add_monitoring_features(learnkit.data.make_support_tickets(3000, seed=42))
    healthy = make_next_month_batch(1000, seed=2026, inject=False)
    next_month = make_next_month_batch(1000, seed=2026)

    # 1) calibrate: how good is the 4-characters-per-token proxy on these tickets?
    counter, method = token_counter()
    tokens = reference["text"].map(counter)
    chars_per_token = reference["text_chars"].sum() / tokens.sum()
    print(f"token counter: {method} · reference: {chars_per_token:.2f} characters per token "
          f"(the proxy assumes 4), p95 {np.percentile(tokens, 95):.0f} tokens")
    assert 2.5 < chars_per_token < 6.0, "an English ticket should be a few characters per token"

    # 2) the budget is an EDA finding too: reference p95 + 25% headroom
    budget = float(np.ceil(np.percentile(tokens, 95) * 1.25))
    print(f"token budget: p95 ≤ {budget:g} tokens per ticket (reference p95 + 25% headroom)")
    llm_contract = Contract("support_tickets_v1+llm", [*contract_from_profile(reference).checks,
                                                       expect_token_budget("text", budget), expect_no_pii("text")])
    clean_next = redact(next_month.assign(text=next_month["text"].str.replace(FOOTER, "", regex=False)))
    batches = {"reference": reference, "healthy month": healthy, "next month": next_month,
               "next month, footer stripped + redacted": clean_next}
    verdicts = {}
    for label, batch in batches.items():
        results = {r.name: r for r in llm_contract.validate(batch).results if r.name in ("token_budget", "no_pii")}
        verdicts[label] = {name: r.passed for name, r in results.items()}
        print(f"{label:>40}: " + " · ".join(f"{'✅' if r.passed else '❌'} {name}: {r.observed}"
                                            for name, r in results.items()))
    expected = {"reference": {"token_budget": True, "no_pii": False},
                "healthy month": {"token_budget": True, "no_pii": False},
                "next month": {"token_budget": False, "no_pii": False},
                "next month, footer stripped + redacted": {"token_budget": True, "no_pii": True}}
    learnkit.check(verdicts == expected,
                   "the footer breaks the token budget only next month; the PII scan fails every unredacted "
                   "batch — including the trusted reference — and passes after redaction")

    # 3) how complete is a regex scan? compare with the generator's ground truth `contains_pii`
    hit = pii_hits(reference["text"]).any(axis=1)
    truth = reference["contains_pii"]
    precision, recall = float(truth[hit].mean()), float(hit[truth].mean())
    print(f"regex scan vs ground truth on the reference: precision {precision:.2f}, recall {recall:.2f} "
          f"({int(truth.sum())} PII rows; names without an e-mail or phone slip through)")
    learnkit.check(precision == 1.0 and recall < 0.9,
                   "the regexes never fire on clean text, but they miss name-only PII → add NER before training")


# --------------------------------------------------------------------------------------------
# Challenge 2 — Bike Sharing 2011 → 2012: a bug or growth?
# --------------------------------------------------------------------------------------------
def challenge_2() -> None:
    """Derive a contract from the 2011 Bike Sharing rows and validate 2012: which checks fail,
    and is that drift a bug or growth?"""
    print("\n🧩 Challenge 2 — Bike Sharing: contract from 2011, validated on 2012")
    bikes = fetch_openml(name="Bike_Sharing_Demand", version=2, as_frame=True, parser="auto").frame
    categorical = list(bikes.select_dtypes("category").columns)  # season, holiday, workingday, weather
    bikes = bikes.astype({c: str for c in categorical})
    y2011 = bikes[bikes["year"] == 0].drop(columns="year").reset_index(drop=True)
    y2012 = bikes[bikes["year"] == 1].drop(columns="year").reset_index(drop=True)
    contract = contract_from_profile(y2011, name="bike_hourly_2011")
    learnkit.check(contract.validate(y2011).passed, f"2011 passes its own {len(contract.checks)}-check contract")
    report = contract.validate(y2012)
    print(report.summary())
    failed = {(r.name, r.column) for r in report.failures}
    learnkit.check(not report.passed and {c for _, c in failed} == {"count"} and ("ks", "count") in failed,
                   f"2012 fails {len(failed)} check(s), all on the target `count`: {sorted(failed)}")

    # Evidence 1 — the inputs did not move: weather, temperature and calendar pass every drift check
    inputs = [c for c in y2011.columns if c != "count"]
    worst = max((psi(y2011[c], y2012[c]), c) for c in inputs)
    worst_ks = max((ks_statistic(y2011[c], y2012[c]), c) for c in inputs if c not in categorical)
    print(f"inputs: largest PSI {worst[0]:.3f} ({worst[1]}), largest KS {worst_ks[0]:.3f} ({worst_ks[1]})")

    # Evidence 2 — the *shape* of demand did not move, only its scale
    growth = y2012["count"].mean() / y2011["count"].mean() - 1
    scaled_ks = ks_statistic(y2011["count"] / y2011["count"].mean(), y2012["count"] / y2012["count"].mean())
    monthly = (y2012.groupby("month")["count"].mean() / y2011.groupby("month")["count"].mean())
    print(f"count: mean {y2011['count'].mean():.1f} → {y2012['count'].mean():.1f} rentals/h ({growth:+.0%}); "
          f"KS of count / yearly mean = {scaled_ks:.3f}; 2012/2011 ratio per month {monthly.min():.2f}–"
          f"{monthly.max():.2f} (> 1 in all 12 months)")
    learnkit.check(worst[0] < 0.1 and worst_ks[0] < 0.1 and scaled_ks < 0.05 and (monthly > 1).all(),
                   "stable inputs + an unchanged demand shape + growth in every month → business growth, not a "
                   "bug: re-baseline the count checks (or monitor count / rolling mean) instead of blocking")

    # Bonus EDA finding — the reference itself hides a sensor glitch that the derived contract now allows
    zero_humidity = y2011[y2011["humidity"] == 0]
    months = sorted(int(m) for m in zero_humidity["month"].unique())
    print(f"bonus: {len(zero_humidity)} hours of 2011 report humidity = 0 (month(s) {months}) — the derived "
          f"range starts at 0, so clean the reference before deriving a contract from it")
    assert len(zero_humidity) > 0 and (y2012["humidity"] > 0).all()


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    print("✅ All 06 challenges solved")
