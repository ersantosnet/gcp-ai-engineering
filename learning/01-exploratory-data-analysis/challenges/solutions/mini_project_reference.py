"""Reference solution for the Folder 01 mini-project — "Ship a dataset with a contract".

Run from learning/:
    uv run --offline python 01-exploratory-data-analysis/challenges/solutions/mini_project_reference.py

The brief: pick a messy public tabular dataset and deliver (1) an EDA report that ends in a
severity-ranked findings table (column · evidence · action), (2) an executable data contract derived
from a clean reference batch plus hand-written domain rules — it passes on the reference, passes on a
healthy fresh batch and blocks a realistically broken batch with a readable report — and (3) a
one-page data card.

This solution uses freMTPL2freq (OpenML data_id 41214): 678,013 French motor third-party liability
policies with their claim counts. Pipeline: load + normalize → EDA on a random reference sample →
repair the two known data errors → derive the contract and add the domain rules → validate four
batches → data card. The EDA report and the data card are also written as Markdown to
learning/.cache/artifacts/01/mini_project/. FAST_MODE=1 (default): a 50,000-row reference;
FAST_MODE=0: a 200,000-row reference. Incoming batches have 50,000 rows in both modes.

A solutions file cannot import from a notebook, so section 1 is a compact copy of notebook 06's
contract library (same names and signatures) plus one addition: ``expect_rule``, a named domain rule.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import learnkit  # import FIRST: points every cache (scikit-learn data, matplotlib) at learning/.cache
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.datasets import fetch_openml

SEED = 42
REFERENCE_ROWS = 50_000 if learnkit.FAST_MODE else 200_000  # the trusted batch: EDA + contract baseline
BATCH_ROWS = 50_000  # one incoming extract, in both modes (see the detection limit printed in Part 2)
CONTRACT_NAME = "fremtpl2freq_v1"
TEXT_COLUMNS = ["Area", "VehBrand", "VehGas", "Region"]


# ============================================================================================
# 1. The contract library — a compact copy of notebook 06 (same names and signatures)
# ============================================================================================
EPS = 1e-4  # floor for empty bins and new categories (fixed, so PSI values stay comparable)


def psi(reference, current, bins: int = 10, eps: float = EPS) -> float:
    """Population Stability Index Σ (q − p)·ln(q / p): reference-quantile bins with open outer bins for
    numbers, one bin per category otherwise; shares are floored at eps and renormalized."""
    ref, cur = pd.Series(reference).dropna(), pd.Series(current).dropna()
    if pd.api.types.is_numeric_dtype(ref) and not pd.api.types.is_bool_dtype(ref):
        r, c = ref.to_numpy(dtype=float), cur.to_numpy(dtype=float)
        inner = np.unique(np.quantile(r, np.linspace(0, 1, bins + 1)))[1:-1]  # outer bins reach ±∞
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
    """Two-sample Kolmogorov–Smirnov statistic: the largest vertical gap between the two ECDFs."""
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
    severity: str = "error"  # "error" blocks the batch; "warn" is reported but never blocks


Check = Callable[..., CheckResult]  # called as check(df, reference=None)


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
        head = (f"{'✅' if self.passed else '❌'} contract {self.contract_name!r} {'PASSED' if self.passed else 'FAILED'}"
                f" on {self.n_rows:,} rows: {len(self.results) - len(self.failures)}/{len(self.results)} checks passed,"
                f" {n_err} error(s), {len(self.failures) - n_err} warning(s)")
        lines = [f"  {'❌' if r.severity == 'error' else '⚠️'} {r.name}({r.column or 'table'}): observed {r.observed}"
                 f" · expected {r.expected}" for r in self.failures]
        return "\n".join([head, *lines])

    def __repr__(self) -> str:
        return self.summary()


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
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {sorted(KINDS)}")

    def check(df, reference=None):
        return CheckResult("dtype", col, bool(KINDS[kind](df[col])), str(df[col].dtype), kind, severity)

    return _named(check, "dtype", col, kind=kind)


def expect_range(col: str, min: float | None = None, max: float | None = None, *, severity: str = "error") -> Check:
    expected = f"within [{'-∞' if min is None else f'{min:,.4g}'}, {'+∞' if max is None else f'{max:,.4g}'}]"

    def check(df, reference=None):
        s = df[col].dropna()
        bad = ((s < min) if min is not None else False) | ((s > max) if max is not None else False)
        n_bad = int(np.sum(bad))
        return CheckResult("range", col, n_bad == 0, f"range [{s.min():,.4g}, {s.max():,.4g}], {n_bad} row(s) "
                           f"outside ({n_bad / (len(s) or 1):.1%})", expected, severity)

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


def _not_evaluated(name: str, col: str, base, cur: pd.Series, min_rows: int, expected: str) -> CheckResult | None:
    if base is None or len(cur) < min_rows:
        why = "no baseline" if base is None else f"only {len(cur)} rows < min_rows={min_rows}"
        return CheckResult(name, col, False, f"not evaluated ({why})", expected, "warn")
    return None


def expect_psi_below(col: str, max_psi: float = 0.25, bins: int = 10, *, baseline: pd.Series | None = None,
                     min_rows: int = 100, severity: str = "error") -> Check:
    def check(df, reference=None):
        base, cur = _baseline(col, reference, baseline), df[col].dropna()
        skipped = _not_evaluated("psi", col, base, cur, min_rows, f"PSI < {max_psi:g}")
        if skipped is not None:
            return skipped
        value = psi(base, cur, bins=bins)
        label = "stable" if value < 0.1 else "moderate" if value < 0.25 else "major"
        return CheckResult("psi", col, value < max_psi, f"PSI {value:.3f} ({label})", f"PSI < {max_psi:g}", severity)

    return _named(check, "psi", col, max_psi=max_psi, bins=bins, min_rows=min_rows)


def expect_ks_below(col: str, max_stat: float = 0.1, *, baseline: pd.Series | None = None,
                    min_rows: int = 100, severity: str = "error") -> Check:
    def check(df, reference=None):
        base, cur = _baseline(col, reference, baseline), df[col].dropna()
        skipped = _not_evaluated("ks", col, base, cur, min_rows, f"KS < {max_stat:g}")
        if skipped is not None:
            return skipped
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
            lower = max(lower, 0.0) if lo >= 0 else lower  # a never-negative column stays non-negative
            checks += [expect_range(col, min=round(lower, 4), max=round(hi + range_margin * (hi - lo), 4)),
                       expect_psi_below(col, max_psi=max_psi, baseline=s), expect_ks_below(col, max_stat=max_ks, baseline=s)]
    return Contract(name, checks)


# The one addition: a hand-written domain rule with its own name, so the report says which rule broke
def expect_rule(col: str, rule: str, holds: Callable[[pd.Series], pd.Series], *, severity: str = "error") -> Check:
    """Every non-null value of `col` satisfies `holds` (a vectorized predicate); `rule` names it in reports."""
    def check(df, reference=None):
        s = df[col].dropna()
        bad = s[~holds(s)]
        observed = "0 rows violate it" if bad.empty else (
            f"{len(bad):,} row(s) violate it ({len(bad) / len(s):.2%}), values {bad.min():,.4g} … {bad.max():,.4g}")
        return CheckResult("rule", col, bad.empty, observed, rule, severity)

    return _named(check, "rule", col, rule=rule)


# Business knowledge, not statistics: column → (rule, vectorized predicate)
DOMAIN_RULES: dict[str, tuple[str, Callable[[pd.Series], pd.Series]]] = {
    "Exposure": ("Exposure in (0, 1] year", lambda s: (s > 0) & (s <= 1)),
    "DrivAge": ("DrivAge ≥ 18 (French driving age)", lambda s: s >= 18),
    "BonusMalus": ("BonusMalus in [50, 350] (French bonus-malus scale)", lambda s: s.between(50, 350)),
    "VehAge": ("VehAge ≥ 0 years", lambda s: s >= 0),
}


# ============================================================================================
# 2. Load and normalize
# ============================================================================================
def banner(title: str) -> None:
    print("\n" + "=" * 100 + f"\n{title}\n" + "=" * 100)


def shown(path):
    """A path relative to learning/ for printing."""
    return path.relative_to(learnkit.LEARNING_ROOT) if path.is_relative_to(learnkit.LEARNING_ROOT) else path


def load_fremtpl2freq() -> tuple[pd.DataFrame, dict, int | None, dict[str, str]]:
    """The full file in file order, normalized. Also returns OpenML's metadata, the row count the
    description promises, and a note per column that needed a load-time fix."""
    bunch = fetch_openml(data_id=41214, as_frame=True, parser="auto")
    df = bunch.frame
    assert np.all(np.mod(df["IDpol"].to_numpy(), 1) == 0) and df["IDpol"].is_unique, "IDpol: integral + unique"
    assert df["IDpol"].is_monotonic_increasing, "the file is sorted by IDpol, so head(n) = ORDER BY IDpol LIMIT n"
    quoted = {c: float(df[c].astype(str).str.match(r"^'.*'$").mean()) for c in TEXT_COLUMNS}
    notes = {"IDpol": f"stored as {df['IDpol'].dtype} although integral and 100% unique",
             **{c: f"{share:.0%} of values wrapped in quotes" for c, share in quoted.items() if share > 0}}
    df = df.astype({"IDpol": "int64", **dict.fromkeys(TEXT_COLUMNS, str)})  # category → str: dtype kinds
    df[TEXT_COLUMNS] = df[TEXT_COLUMNS].apply(lambda s: s.str.strip("'"))
    promised = re.search(r"([\d,]{6,}) motor", bunch.DESCR)
    return df, bunch.details, int(promised.group(1).replace(",", "")) if promised else None, notes


# ============================================================================================
# 3. Part 1 — the EDA report
# ============================================================================================
SEVERITY_RANK = {"critical": 0, "warn": 1, "info": 2}
ICONS = {"critical": "🔴", "warn": "🟠", "info": "🔵"}


def describe(s: pd.Series) -> str:
    if pd.api.types.is_integer_dtype(s):
        return f"{int(s.min()):,} … {int(s.max()):,}"
    if pd.api.types.is_float_dtype(s):
        return f"{s.min():.4g} … {s.max():.4g}"
    top = s.value_counts(normalize=True)
    return f"{len(top)} levels, top {top.index[0]!r} ({top.iloc[0]:.0%})"


def claim_frequency(df: pd.DataFrame, col: str, edges: list[float], labels: list[str]) -> pd.DataFrame:
    """Share of policies and claims per policy-year (Σ ClaimNb / Σ Exposure) for bins of `col`."""
    groups = df.groupby(pd.cut(df[col], edges, labels=labels), observed=True)
    return pd.DataFrame({"policies": groups.size(), "share": groups.size() / len(df),
                         "claims per policy-year": groups["ClaimNb"].sum() / groups["Exposure"].sum()})


def md_table(df: pd.DataFrame) -> str:
    """A DataFrame as a GitHub Markdown table (no tabulate dependency)."""
    cells = df.astype(str).map(lambda v: v.replace("|", "\\|")).to_numpy().tolist()
    lines = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + " --- |" * df.shape[1]]
    return "\n".join(lines + ["| " + " | ".join(row) + " |" for row in cells])


def part1_eda(ref: pd.DataFrame, full: pd.DataFrame, notes: dict[str, str], promised_rows: int | None) -> tuple[pd.DataFrame, dict]:
    """The EDA checklist on the raw reference sample → a severity-ranked findings table + facts for the card."""
    banner(f"📊 Part 1 — EDA report: {len(ref):,} random policies of {len(full):,} (seed {SEED})")
    findings: list[dict[str, str]] = []
    facts: dict = {}

    def add(severity: str, column: str, evidence: str, action: str) -> None:
        findings.append({"severity": severity, "column": column, "evidence": evidence, "action": action})

    # 1) shape, types, missing values, duplicates
    profile = pd.DataFrame({"dtype": ref.dtypes.astype(str), "nulls": ref.isna().sum(), "unique": ref.nunique(),
                            "range / levels": [describe(ref[c]) for c in ref.columns]})
    n_null = int(ref.isna().sum().sum())
    n_dup, n_dup_full = (int(d.drop(columns="IDpol").duplicated().sum()) for d in (ref, full))
    facts.update(n_dup_full=n_dup_full)
    print(f"1) {ref.shape[0]:,} rows × {ref.shape[1]} columns · fixed at load: "
          + "; ".join(f"{col} {note}" for col, note in notes.items()))
    print(profile.to_string())
    print(f"   missing values: {n_null} · rows repeating another row on all columns except IDpol: {n_dup:,} "
          f"({n_dup / len(ref):.2%}; full file: {n_dup_full:,})")

    # 2) keys and leakage: does the identifier carry information?
    decile = pd.qcut(ref["IDpol"], 10, labels=False)
    claim_share = (ref["ClaimNb"] > 0).groupby(decile).mean()
    veh_age = ref["VehAge"].groupby(decile).mean()
    first_no_claim = int(np.argmax(full["ClaimNb"].to_numpy() == 0))
    facts.update(first_no_claim=first_no_claim)
    print(f"\n2) IDpol: {notes['IDpol']} → int64 key. Share of policies with ≥ 1 claim per IDpol decile: "
          f"{claim_share.round(3).tolist()}\n   mean VehAge per decile: {veh_age.round(1).tolist()}")
    learnkit.check(claim_share.iloc[0] > 3 * claim_share.iloc[1:].mean() and first_no_claim > 5_000,
                   f"IDpol encodes the file order: the full file's first {first_no_claim:,} rows all have a claim")

    # 3) domain rules
    violations = {rule: int((~holds(ref[col])).sum()) for col, (rule, holds) in DOMAIN_RULES.items()}
    long_rows = np.flatnonzero(full["Exposure"].to_numpy() > 1)
    facts.update(n_long_full=len(long_rows), n_claims_gt4_full=int((full["ClaimNb"] > 4).sum()))
    print("\n3) domain-rule violations: " + " · ".join(f"{rule}: {n}" for rule, n in violations.items())
          + f"\n   full file: {len(long_rows):,} rows with Exposure > 1, all in file rows {long_rows.min():,}–{long_rows.max():,}")
    n_long = violations[DOMAIN_RULES["Exposure"][0]]
    learnkit.check(n_long > 0 and sum(violations.values()) == n_long,
                   f"only the exposure rule is violated: {n_long} policies report more than one year")

    # 4) the target and the distributions
    y = ref["ClaimNb"]
    counts = y.value_counts().sort_index()
    deciles = np.quantile(y, np.linspace(0, 1, 11))
    exposure = ref["Exposure"]
    rate_max = float((y / exposure).max())
    density, log_density = ref["Density"], np.log(ref["Density"])
    at_max = full["Density"] == full["Density"].max()
    drv, veh = full["DrivAge"].value_counts(), full["VehAge"].value_counts()
    drv_neighbours = [int(drv.get(a, 0)) for a in range(95, 99)]
    n_veh_codes = int(veh.reindex([99, 100], fill_value=0).sum())
    facts.update(zero_share=float((full["ClaimNb"] == 0).mean()), n_drv99=int(drv.get(99, 0)), n_veh_codes=n_veh_codes,
                 density_max=int(full["Density"].max()), density_max_share=float(at_max.mean()),
                 density_max_regions=sorted(full.loc[at_max, "Region"].unique()))
    print(f"\n4) ClaimNb counts: {counts.to_dict()} · zeros {(y == 0).mean():.1%} · mean {y.mean():.4f}, variance "
          f"{y.var():.4f} · distinct deciles {sorted(set(deciles.tolist()))} · full-file max {int(full['ClaimNb'].max())}")
    print(f"   Exposure: {(exposure < 0.1).mean():.1%} below 0.1 year, {(exposure == 1).mean():.1%} exactly 1, minimum "
          f"{exposure.min():.5f} (= 1/366: one day); per-row ClaimNb / Exposure up to {rate_max:,.0f} claims per year")
    print(f"   Density: median {density.median():,.0f}, max {density.max():,.0f} inhabitants/km², skew {density.skew():.2f} "
          f"→ {log_density.skew():.2f} after log; the maximum is shared by {at_max.mean():.1%} of the file, all in "
          f"region {', '.join(facts['density_max_regions'])}")
    print(f"   suspected codes (full file): DrivAge = 99 for {facts['n_drv99']} policies vs {drv_neighbours} for ages "
          f"95–98; VehAge 99/100 for {n_veh_codes} policies, none aged 86–98")
    learnkit.check(set(deciles[:-1].tolist()) == {0.0},
                   "ClaimNb is zero-inflated: its 0%–90% quantiles are all 0, so a decile PSI has a single bin")
    assert facts["n_drv99"] > 2 * max(drv_neighbours) and all(veh.get(a, 0) == 0 for a in range(86, 99))
    assert facts["density_max_regions"] == ["R11"] and [c for c in TEXT_COLUMNS if c in notes] == ["VehGas"]

    # 5) relationships: exposure-weighted claim frequency by the classic rating factors
    bonus = claim_frequency(ref, "BonusMalus", [49, 50, 60, 80, 100, 350], ["50", "51–60", "61–80", "81–100", "101–350"])
    age = claim_frequency(ref, "DrivAge", [17, 20, 25, 40, 60, 75, 120], ["18–20", "21–25", "26–40", "41–60", "61–75", "76+"])
    area_code = ref["Area"].map({a: i for i, a in enumerate("ABCDEF")})
    rho = float(area_code.corr(ref["Density"], method="spearman"))
    area_max = ref.groupby("Area")["Density"].max()
    print("\n5) claim frequency by BonusMalus and by DrivAge (Σ ClaimNb / Σ Exposure):")
    print(bonus.round(3).to_string())
    print(age.round(3).to_string())
    print(f"   Area vs Density: Spearman ρ = {rho:.3f}; maximum Density per Area level: {area_max.to_dict()}")
    learnkit.check(bonus["claims per policy-year"].is_monotonic_increasing and rho > 0.95,
                   "frequency rises with every BonusMalus band, and Area is a binned copy of Density")

    # 6) the findings, ranked: critical (blocks modelling) → warn (handle in the pipeline) → info (context)
    region = ref["Region"].value_counts()
    add("critical", "IDpol",
        f"claim share per IDpol decile: {claim_share.iloc[0]:.1%} in the 1st vs {claim_share.iloc[1:].min():.1%}–"
        f"{claim_share.iloc[1:].max():.1%} in the others; the full file's first {first_no_claim:,} rows all have a claim; "
        f"mean VehAge {veh_age.iloc[-1]:.1f} in the last decile vs {ref['VehAge'].mean():.1f} overall",
        "key only (unique check), never a feature; split and sample at random, never by IDpol or file order; "
        "the contract must block ordered extracts")
    add("critical", "Exposure",
        f"{n_long} rows ({n_long / len(ref):.2%}) exceed one year (max {exposure.max():.2f}); in the full file all "
        f"{len(long_rows):,} such rows sit in file rows {long_rows.min():,}–{long_rows.max():,} (one source block)",
        "repair: cap at 1 (as scikit-learn's Tweedie insurance example does) + domain rule Exposure in (0, 1]")
    add("warn", "ClaimNb",
        f"count target: {(y == 0).mean():.1%} zeros, max {int(y.max())} ({int(full['ClaimNb'].max())} in the full file, "
        f"{facts['n_claims_gt4_full']} rows > 4); variance/mean {y.var() / y.mean():.2f}; its 10%–90% quantiles are all 0",
        "model a Poisson/Tweedie rate with a log(Exposure) offset; cap at 4 (repair); drift via KS + a PSI over "
        "claim counts (a decile PSI has a single bin)")
    add("warn", "Exposure",
        f"{(exposure < 0.1).mean():.1%} of policies cover < 0.1 year (minimum one day), {(exposure == 1).mean():.1%} "
        f"exactly one; per-row ClaimNb / Exposure reaches {rate_max:,.0f} claims per year",
        "never average per-row rates: aggregate Σ ClaimNb / Σ Exposure or weight by Exposure")
    add("warn", "11 non-key columns",
        f"{n_dup:,} rows ({n_dup / len(ref):.2%}) repeat another row on every column except IDpol "
        f"({n_dup_full:,} in the full file)",
        "keep: distinct policies can share all attributes; never deduplicate on attributes; document it")
    add("warn", "DrivAge, VehAge",
        f"suspected 'unknown' codes (full file): DrivAge = 99 for {facts['n_drv99']} policies vs "
        f"{min(drv_neighbours)}–{max(drv_neighbours)} for each age 95–98; VehAge 99/100 for {n_veh_codes}, none aged 86–98",
        "ask the data owner; if they mean 'unknown', map to NaN with a null budget (they also stretch the derived ranges)")
    add("warn", "IDpol", notes["IDpol"], "cast to int64 at load (done): an identifier is not a quantity")
    add("warn", "VehGas", f"{notes['VehGas']}: the stored value is \"'Regular'\", not 'Regular'; Area, VehBrand and "
        "Region are clean", "strip at load (done)")
    add("info", "Density",
        f"heavy right tail: median {density.median():,.0f}, max {density.max():,.0f} inhabitants/km² (skew "
        f"{density.skew():.1f}, {log_density.skew():.2f} after log); the maximum covers {at_max.mean():.1%} of "
        f"policies, all in {', '.join(facts['density_max_regions'])} (Île-de-France)",
        "use log(Density) in linear models and plots; the quantile-binned PSI is unaffected")
    add("info", "BonusMalus",
        f"{(ref['BonusMalus'] == 50).mean():.1%} of policies sit at the floor of 50; claim frequency rises from "
        f"{bonus['claims per policy-year'].iloc[0]:.3f} (50) to {bonus['claims per policy-year'].iloc[-1]:.3f} (101–350)",
        "the strongest monotone driver, as expected; keep the [50, 350] domain rule")
    add("info", "DrivAge",
        f"claim frequency {age.loc['18–20', 'claims per policy-year']:.3f} at 18–20 vs "
        f"{age.loc['41–60', 'claims per policy-year']:.3f} at 41–60, roughly flat after 26",
        "non-linear effect: bins or splines in a GLM; trees handle it natively")
    add("info", "Area",
        f"a binned copy of Density (Spearman ρ = {rho:.3f}; max Density per level "
        f"{', '.join(f'{a} {m:,}' for a, m in area_max.items())})",
        "redundant with Density in linear models; both are geographic proxies (fairness review)")
    add("info", "Region",
        f"{len(region)} levels; {region.index[0]} holds {region.iloc[0] / len(ref):.1%}, the smallest "
        f"({region.index[-1]}) {region.iloc[-1]} rows",
        "allowed-values + PSI checks (max_categories raised to 25); target-encode inside cross-validation only")
    add("info", "all columns",
        "no missing values; DrivAge ≥ 18, BonusMalus in [50, 350] and VehAge ≥ 0 hold on every row",
        "null budgets of 0% + 2 points of slack; keep the three rules as contract checks")
    if promised_rows is not None and promised_rows != len(full):
        add("info", "dataset", f"the OpenML description promises {promised_rows:,} policies; the file has "
            f"{len(full):,} rows ({len(full) - promised_rows:+,})", "state the real row count in the data card")
    assert n_null == 0 and len(region) > 20

    table = pd.DataFrame(findings).sort_values("severity", key=lambda s: s.map(SEVERITY_RANK), kind="stable")
    table.insert(0, "rank", range(1, len(table) + 1))
    table = table.reset_index(drop=True)
    print(f"\n6) {len(table)} findings, severity-ranked:")
    for row in table.itertuples(index=False):
        print(f"{row.rank:>3}. {ICONS[row.severity]} {row.severity:<8} · {row.column}\n"
              f"       evidence: {row.evidence}\n       action:   {row.action}")
    learnkit.check(table["severity"].map(SEVERITY_RANK).is_monotonic_increasing
                   and set(table.columns) == {"rank", "severity", "column", "evidence", "action"},
                   f"{len(table)} findings ranked critical → warn → info, each with column · evidence · action")

    def as_text(freq: pd.DataFrame, name: str) -> pd.DataFrame:
        return pd.DataFrame({name: freq.index.astype(str), "policies": freq["policies"].map("{:,}".format),
                             "share": freq["share"].map("{:.1%}".format),
                             "claims per policy-year": freq["claims per policy-year"].map("{:.3f}".format)})

    report_md = "\n\n".join([
        "# EDA report — freMTPL2freq (OpenML data_id 41214)",
        f"Reference sample: {len(ref):,} of {len(full):,} policies drawn at random (seed {SEED}), before repair. "
        "Generated by `challenges/solutions/mini_project_reference.py`.",
        "## Profile\n\n" + md_table(profile.reset_index(names="column")),
        "## Claim frequency by rating factor (Σ ClaimNb / Σ Exposure)\n\n" + md_table(as_text(bonus, "BonusMalus"))
        + "\n\n" + md_table(as_text(age, "DrivAge")),
        "## Findings, severity-ranked (critical → warn → info)\n\n" + md_table(table),
    ])
    path = learnkit.artifact_path("01", "mini_project", "eda_report.md")
    path.write_text(report_md + "\n", encoding="utf-8")
    print(f"EDA report saved to {shown(path)}")
    return table, facts


# ============================================================================================
# 4. Part 2 — repair, derive the contract, validate the batches
# ============================================================================================
CAPS = {"Exposure": 1.0, "ClaimNb": 4}  # the caps of scikit-learn's Tweedie insurance-claims example


def repair(batch: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Cap the two known data errors; returns the repaired batch and the number of rows changed per column.
    IDpol stays a key: it is never repaired, encoded or used as a feature."""
    changed = {col: int((batch[col] > cap).sum()) for col, cap in CAPS.items()}
    return batch.assign(**{col: batch[col].clip(upper=cap) for col, cap in CAPS.items()}), changed


def build_contract(reference: pd.DataFrame) -> Contract:
    """Checks derived from the repaired reference (+ one EDA-driven swap) + the hand-written domain rules."""
    derived = contract_from_profile(reference, name=CONTRACT_NAME, max_categories=25, unique_cols=["IDpol"])
    # EDA finding: every reference decile of ClaimNb is 0, so the derived decile PSI has a single bin and can
    # never fire. A str baseline makes psi() use one bin per claim count (0–4) instead.
    claims_psi = expect_psi_below("ClaimNb", baseline=reference["ClaimNb"].astype(str))
    checks = [claims_psi if (c.__name__, c.column) == ("psi", "ClaimNb") else c for c in derived.checks]
    rules = [expect_rule(col, rule, holds) for col, (rule, holds) in DOMAIN_RULES.items()]
    return Contract(CONTRACT_NAME, [*checks, *rules])


def ingest(raw: pd.DataFrame, contract: Contract) -> pd.DataFrame:
    """The ingestion job: repair the known errors, then enforce the contract before training sees the batch."""
    batch, _ = repair(raw)
    contract.enforce(batch)
    return batch


def failing(report: ContractReport) -> set[tuple[str, str | None]]:
    return {(r.name, r.column) for r in report.failures if r.severity == "error"}


def part2_contract(full: pd.DataFrame, raw_reference: pd.DataFrame, healthy_raw: pd.DataFrame,
                   broken_raw: pd.DataFrame) -> tuple[Contract, pd.DataFrame]:
    """Contract from the repaired reference; four batches through repair() + the contract."""
    banner("📜 Part 2 — Repair, derive the contract, validate four batches")
    reference, ref_log = repair(raw_reference)
    contract = build_contract(reference)
    families = pd.Series([c.__name__ for c in contract.checks]).value_counts().to_dict()
    print("repair(reference) capped " + ", ".join(f"{col} on {n} rows" for col, n in ref_log.items())
          + f" → contract {contract.name!r} with {len(contract.checks)} checks: "
          f"{len(contract.checks) - len(DOMAIN_RULES)} derived from the reference + {len(DOMAIN_RULES)} domain rules\n"
          f"   by family: {families}")
    verdicts = []

    def run(label: str, raw: pd.DataFrame, *, skip_repair: bool = False) -> tuple[pd.DataFrame, dict, ContractReport]:
        batch, log = (raw, dict.fromkeys(CAPS, 0)) if skip_repair else repair(raw)
        report = contract.validate(batch)
        verdicts.append({"batch": label, "rows": f"{len(batch):,}",
                         **{f"capped {col}": "—" if skip_repair else f"{n:,}" for col, n in log.items()},
                         "verdict": "✅ passed" if report.passed else "❌ blocked",
                         "failing checks": ", ".join(f"{n}({c})" for n, c in sorted(failing(report), key=str)) or "—"})
        return batch, log, report

    # a) the reference passes its own contract (otherwise the thresholds are wrong)
    _, _, report = run("reference (repaired)", raw_reference)
    learnkit.check(report.passed, f"the repaired reference passes all {len(contract.checks)} checks of its own contract")

    # b) delete repair() from the pipeline and the contract catches the known error on its own
    _, _, report = run("reference, repair() skipped", raw_reference, skip_repair=True)
    print(report.summary())
    learnkit.check(("rule", "Exposure") in failing(report),
                   "without repair() the domain rule blocks the reference: the >1-year exposures are back")

    # c) a healthy fresh batch: a disjoint random sample from the same file
    _, _, report = run("healthy fresh batch (disjoint sample)", healthy_raw)
    ingest(healthy_raw, contract)  # the job runs through
    drift = report.to_frame().query("check in ['psi', 'ks']")
    values = drift["observed"].str.extract(r"(?:PSI|KS) ([\d.]+)")[0].astype(float)
    worst = drift.assign(value=values).sort_values("value").groupby("check").tail(1).set_index("check")
    learnkit.check(report.passed, f"a disjoint random batch passes — no false alarm (largest PSI "
                   f"{worst.loc['psi', 'value']:.3f} on {worst.loc['psi', 'column']}, largest KS "
                   f"{worst.loc['ks', 'value']:.3f} on {worst.loc['ks', 'column']})")

    # d) the broken batch: an extract job that ran ORDER BY IDpol LIMIT 50,000 instead of a random sample
    print(f"\n💥 the extract job ran ORDER BY IDpol LIMIT {BATCH_ROWS:,}:")
    with learnkit.expect_failure(ContractViolation, match=f"contract '{CONTRACT_NAME}' FAILED"):
        ingest(broken_raw, contract)
    broken, _, report = run("top-of-file extract (ORDER BY IDpol)", broken_raw)
    learnkit.check({("ks", "ClaimNb"), ("psi", "ClaimNb")} <= failing(report),
                   f"the extract is blocked on the claim-count drift: {sorted(failing(report))}")
    share = {name: float((d["ClaimNb"] > 0).mean()) for name, d in (("reference", reference), ("extract", broken))}
    print(f"   why: {share['extract']:.1%} of the extract's policies have a claim vs {share['reference']:.1%} in the "
          f"reference — the file is sorted claims-first. Every value is legal (domain rules pass), only the mix moved.")
    decile_psi = psi(reference["ClaimNb"], broken["ClaimNb"])
    learnkit.check(decile_psi == 0.0, f"the profile's original decile PSI would have missed it: PSI = {decile_psi:.3f}")
    learnkit.assert_close(ks_statistic(reference["ClaimNb"], broken["ClaimNb"]),
                          stats.ks_2samp(reference["ClaimNb"], broken["ClaimNb"]).statistic, rtol=1e-12,
                          name="our KS statistic vs scipy.stats.ks_2samp on this batch")
    # A residual risk worth knowing: a longer ordered extract dilutes the claims-first block below the thresholds
    diluted, _ = repair(full.head(2 * BATCH_ROWS))
    assert contract.validate(diluted).passed
    print(f"   ⚠️ detection limit: with LIMIT {2 * BATCH_ROWS:,} the claim share is {(diluted['ClaimNb'] > 0).mean():.1%}, "
          f"KS {ks_statistic(reference['ClaimNb'], diluted['ClaimNb']):.3f} < 0.1 and PSI "
          f"{psi(reference['ClaimNb'].astype(str), diluted['ClaimNb']):.3f} < 0.25 — the contract lets it through.\n"
          "     Tighter ClaimNb thresholds or a claim-share alert would close that gap.")

    # e) a second realistic break: a new export writes Exposure in days instead of years
    days_raw = healthy_raw.assign(Exposure=healthy_raw["Exposure"] * 365)
    print("\n💥 a new export writes Exposure in days instead of years:")
    with learnkit.expect_failure(ContractViolation, match=r"psi\(Exposure\)"):
        ingest(days_raw, contract)
    _, days_log, report = run("Exposure in days (×365)", days_raw)
    failed = failing(report)
    learnkit.check({("psi", "Exposure"), ("ks", "Exposure")} <= failed
                   and not {("rule", "Exposure"), ("range", "Exposure")} & failed,
                   "blocked by the drift checks alone: the cap in repair() hid the unit bug from range and rule")
    print(f"   repair() capped Exposure on {days_log['Exposure']:,} of {len(days_raw):,} rows "
          f"({days_log['Exposure'] / len(days_raw):.1%}) vs {ref_log['Exposure']} on the reference: a cap turns a "
          f"unit bug into a spike at 1.0.\n   Lesson: keep drift checks on repaired columns and alert on repair volume.")

    table = pd.DataFrame(verdicts)
    print("\nBatch verdicts:\n" + table.to_string(index=False))
    learnkit.check(table["verdict"].tolist() == ["✅ passed", "❌ blocked", "✅ passed", "❌ blocked", "❌ blocked"],
                   "the contract passes the reference and the healthy batch, and blocks the three broken ones")
    return contract, table


# ============================================================================================
# 5. Part 3 — the data card
# ============================================================================================
CARD_SECTIONS = ["Source", "Collection", "Composition", "Intended use", "Out of scope", "Known issues & biases",
                 "PII", "License", "Guarding contract"]


def part3_data_card(full: pd.DataFrame, ref: pd.DataFrame, details: dict, promised_rows: int | None,
                    facts: dict, contract: Contract) -> str:
    """A one-page data card (dict → Markdown) with the numbers from this run."""
    banner("🪪 Part 3 — Data card")
    quasi = ["Region", "Density", "DrivAge", "VehBrand", "VehAge"]
    unique_share = float((ref.groupby(quasi, observed=True)["IDpol"].transform("size") == 1).mean())
    n_rules = sum(c.__name__ == "rule" for c in contract.checks)
    claims, years = int(full["ClaimNb"].sum()), float(full["Exposure"].sum())
    promise = f" (the description says {promised_rows:,} policies)" if promised_rows else ""
    card = {
        "Source": f"freMTPL2freq from the R package CASdatasets ({details['citation'].rstrip('.')}; "
                  f"{details['original_data_url']}), on OpenML as data_id {details['id']}, version {details['version']} "
                  f"(uploaded {details['upload_date'][:10]}); loaded with `sklearn.datasets.fetch_openml`.",
        "Collection": "French motor third-party liability (MTPL) policies \"observed mostly on one year\" (OpenML): one "
                      "row per policy with its risk features, its exposure in years and the number of claims during that "
                      "exposure. There is no date column, so the period and any time trend cannot be checked.",
        "Composition": f"{len(full):,} rows × {full.shape[1]} columns{promise}: the key IDpol; the target ClaimNb "
                       f"({claims:,} claims, {facts['zero_share']:.1%} of policies without one); Exposure ({years:,.0f} "
                       f"policy-years, {claims / years:.3f} claims per policy-year); 9 risk features — Area, VehBrand, VehGas, "
                       "Region (categorical) and VehPower, VehAge, DrivAge, BonusMalus, Density (numeric). No missing values.",
        "Intended use": "Education: EDA, data contracts and claim-frequency modelling (Poisson or Tweedie models with a "
                        "log(Exposure) offset, Folder 02).",
        "Out of scope": "Pricing or underwriting real customers, any decision about an individual, and claims about "
                        "today's French market (an undated historical portfolio).",
        "Known issues & biases": "\n".join([
            f"- Claims-first file order: the first {facts['first_no_claim']:,} rows all have a claim — never split, sample "
            "or extract by IDpol or file order.",
            f"- {facts['n_long_full']:,} rows with Exposure > 1 year and {facts['n_claims_gt4_full']} with ClaimNb > 4: "
            "capped by `repair()`.",
            f"- {facts['n_dup_full']:,} rows repeat another row on every column except IDpol: kept (distinct policies).",
            f"- Suspected 'unknown' codes: DrivAge = 99 ({facts['n_drv99']} rows), VehAge 99/100 ({facts['n_veh_codes']}).",
            "- Region, Density and Area are geographic proxies that can stand in for income or ethnicity: fairness "
            "review before any use beyond teaching.",
            "- Insured policies, not a sample of all French drivers (selection bias).",
        ]),
        "PII": f"No direct identifiers (IDpol is a surrogate key). Quasi-identifiers: {unique_share:.0%} of the "
               f"reference rows are unique on ({', '.join(quasi)}) — share aggregates only and never join this data "
               "with records that name people.",
        "License": f"OpenML lists the licence as {details['licence']}; the data comes from CASdatasets — check the "
                   "CASdatasets terms before redistribution.",
        "Guarding contract": f"`{contract.name}`, {len(contract.checks)} checks: {len(contract.checks) - n_rules} derived "
                             f"from the repaired {len(ref):,}-row reference + {n_rules} domain rules. Run it on every new "
                             "extract after `repair()` and before training; a failure raises `ContractViolation` with a "
                             "per-check report. Re-derive it (v2) only after an intended, reviewed change.",
    }
    md = "# Data card — freMTPL2freq\n\n" + "\n\n".join(f"## {name}\n{text}" for name, text in card.items())
    print(md)
    empty = [name for name in CARD_SECTIONS if not card.get(name, "").strip()]
    learnkit.check(list(card) == CARD_SECTIONS and not empty,
                   f"the data card has all {len(CARD_SECTIONS)} sections, none empty")
    n_words = len(md.split())
    learnkit.check(n_words <= 600, f"…and fits on one page ({n_words} words)")
    path = learnkit.artifact_path("01", "mini_project", "data_card.md")
    path.write_text(md + "\n", encoding="utf-8")
    print(f"data card saved to {shown(path)}")
    return md


def main() -> None:
    start = time.perf_counter()
    learnkit.setup(SEED)
    full, details, promised_rows, notes = load_fremtpl2freq()
    raw_reference = full.sample(REFERENCE_ROWS, random_state=SEED)
    healthy_raw = full.drop(index=raw_reference.index).sample(BATCH_ROWS, random_state=SEED + 1)
    broken_raw = full.head(BATCH_ROWS)  # the extract bug: ORDER BY IDpol LIMIT 50,000
    assert not set(raw_reference["IDpol"]) & set(healthy_raw["IDpol"]), "the healthy batch must be disjoint"
    raw_reference, healthy_raw = (d.reset_index(drop=True) for d in (raw_reference, healthy_raw))
    print(f"freMTPL2freq: {len(full):,} policies × {full.shape[1]} columns · reference {len(raw_reference):,} random "
          f"rows · batches of {BATCH_ROWS:,} rows · FAST_MODE={learnkit.FAST_MODE}")

    _, facts = part1_eda(raw_reference, full, notes, promised_rows)
    contract, _ = part2_contract(full, raw_reference, healthy_raw, broken_raw)
    part3_data_card(full, raw_reference, details, promised_rows, facts, contract)
    print(f"\n✅ Mini-project reference solution complete in {time.perf_counter() - start:.1f} s")


if __name__ == "__main__":
    main()
