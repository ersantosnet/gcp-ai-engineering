"""Solutions to the 🧩 challenges of 01_first_look_and_eda_checklist.ipynb.

Run from learning/:  uv run --offline python 01-exploratory-data-analysis/challenges/solutions/01_solutions.py

* Challenge 1 extends the checklist with a 13th check, ``check_pii`` (e-mail addresses and phone
  numbers in text columns), measures its precision and recall against the generator's ground truth
  and explains the rows it misses.
* Challenge 2 runs the checklist on a new dataset (freMTPL2freq, French motor-insurance claims),
  finds its two blind spots (identifiers stored as floats, count targets) and fixes both.
* ``self_check()`` computes the answers to the notebook's ✅ Self-check questions 2–5.

The notebook's 12-point checklist is copied below in compact form (same logic and thresholds), so
this file runs on its own. One refactor: column roles and the 0/1 target are computed once and
passed to the checks, so Challenge 2 can swap in improved rules without copying every check twice.
Privacy: ticket texts are synthetic, but PII is still printed only in masked form.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

import learnkit  # import FIRST: points every cache (matplotlib, scikit-learn data) at learning/.cache
import matplotlib

matplotlib.use("Agg")  # headless (repo rule 04)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import scipy.stats  # noqa: E402
from sklearn.datasets import fetch_openml  # noqa: E402

SEED = 42

# ============================================================================================
# The notebook's 12-point checklist (compact copy)
# ============================================================================================
SEVERITIES = ("critical", "warn", "info")
NUMERIC_CODES = (-99999, -9999, -999, -99, -9, -1, 99, 999, 9999, 99999, 999999)
TEXT_PLACEHOLDERS = {"", "?", "-", "na", "n/a", "nan", "null", "#n/a", "missing", "undefined"}
MAYBE_PLACEHOLDERS = {"none", "unknown", "other"}  # often a real level ("no masonry veneer")


@dataclass(frozen=True)
class Finding:
    """One observation produced by a check."""

    check: str
    column: str
    severity: str
    detail: str

    def __post_init__(self) -> None:
        assert self.severity in SEVERITIES, f"unknown severity {self.severity!r}"


def to_report(findings: list[Finding]) -> pd.DataFrame:
    """Findings → DataFrame sorted critical → warn → info (original order kept within a severity)."""
    report = pd.DataFrame([vars(f) for f in findings], columns=["check", "column", "severity", "detail"])
    rank = report["severity"].map({s: i for i, s in enumerate(SEVERITIES)}).to_numpy()
    return report.iloc[np.argsort(rank, kind="stable")].reset_index(drop=True)


def show(value) -> str:
    """Readable value for finding texts: 'Pave', 0, NaN."""
    if pd.isna(value):
        return "NaN"
    return repr(value.item() if hasattr(value, "item") else value)


def is_numeric(s: pd.Series) -> bool:
    """True for int/float columns (booleans count as categories)."""
    return pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s)


def column_role(s: pd.Series, id_ratio: float = 0.95, text_chars: int = 40) -> str:
    """The notebook's role rule: 'datetime', 'text', 'id', 'numeric' or 'categorical'."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    if pd.api.types.is_string_dtype(s) and s.dropna().astype(str).str.len().mean() >= text_chars:
        return "text"
    if not pd.api.types.is_float_dtype(s) and s.nunique() >= id_ratio * len(s):
        return "id"
    return "numeric" if is_numeric(s) else "categorical"


def target_kind(y: pd.Series) -> str:
    """The notebook's rule: numeric with > 20 distinct values → 'regression', else 'classification'."""
    return "regression" if is_numeric(y) and y.nunique() > 20 else "classification"


def binary_target(y: pd.Series, kind: str) -> np.ndarray | None:
    """0/1 version of the target for the leakage check (None for regression).

    classification → 1 for the minority class (the notebook's rule); count → 1 for "at least one event".
    """
    if kind == "regression":
        return None
    if kind == "count":
        return (y > 0).astype(int).to_numpy()
    return (y == y.value_counts().idxmin()).astype(int).to_numpy()


def check_shape_and_types(df: pd.DataFrame) -> list[Finding]:
    """Check ① — size, dtypes and numbers stored as text."""
    mb = df.memory_usage(deep=True).sum() / 1e6
    kinds = df.dtypes.astype(str).value_counts().to_dict()
    out = [Finding("shape_and_types", "*", "info", f"{len(df):,} rows × {df.shape[1]} columns, {mb:.1f} MB; {kinds}")]
    for col in df.columns:
        s = df[col].dropna()
        if len(s) and pd.api.types.is_string_dtype(s):
            cleaned = s.astype(str).str.replace(r"[,\s$€£]", "", regex=True)
            share = pd.to_numeric(cleaned, errors="coerce").notna().mean()
            if share >= 0.95:
                out.append(Finding("shape_and_types", col, "warn", f"numbers stored as text ({share:.0%} parse)"))
    return out


def check_missing(df: pd.DataFrame, warn: float = 0.05) -> list[Finding]:
    """Check ② — share of missing values per column (≥ warn → 'warn', otherwise 'info')."""
    rates = df.isna().mean()
    return [Finding("missing", col, "warn" if r >= warn else "info", f"{r:.1%} missing ({int(df[col].isna().sum()):,} rows)")
            for col, r in rates[rates > 0].sort_values(ascending=False).items()]


def numeric_sentinels(s: pd.Series, min_share: float = 0.002) -> list[tuple[int, int, str]]:
    """(code, count, 'min'/'max') for codes that sit exactly at an extreme and repeat in ≥ min_share of rows."""
    s = s.dropna()
    hits = []
    for code in NUMERIC_CODES:
        n = int((s == code).sum())
        if n and n / len(s) >= min_share and code in (s.min(), s.max()):
            hits.append((code, n, "min" if code == s.min() else "max"))
    return hits


def check_sentinels(df: pd.DataFrame) -> list[Finding]:
    """Check ③ — numeric codes at the extremes and placeholder strings."""
    out = []
    for col in df.columns:
        s = df[col]
        if is_numeric(s):
            for code, n, where in numeric_sentinels(s):
                severe = code < 0 and (s > 0).mean() > 0.5  # a negative code inside a positive quantity
                out.append(Finding("sentinels", col, "critical" if severe else "warn",
                                   f"{code} appears {n:,} times at the {where} — a code, not a measurement?"))
        elif not pd.api.types.is_bool_dtype(s) and not pd.api.types.is_datetime64_any_dtype(s):
            text = s.dropna().astype(str)
            low = text.str.strip().str.lower()
            for vocab, severity in ((TEXT_PLACEHOLDERS, "warn"), (MAYBE_PLACEHOLDERS, "info")):
                hits = text[low.isin(vocab)]
                if len(hits):
                    out.append(Finding("sentinels", col, severity, f"placeholder text {sorted(set(hits))} in {len(hits):,} rows"))
    return out


def check_cardinality(df: pd.DataFrame, roles: dict[str, str], high: int = 50) -> list[Finding]:
    """Check ④ — identifiers, datetimes, free text and high-cardinality categoricals."""
    out = []
    for col in df.columns:
        role, k = roles[col], df[col].nunique()
        if role == "id":
            out.append(Finding("cardinality", col, "warn", f"{k:,} distinct values in {len(df):,} rows — an identifier: never a feature"))
        elif role == "datetime":
            out.append(Finding("cardinality", col, "info", "datetime: split by time (notebook 04)"))
        elif role == "text":
            out.append(Finding("cardinality", col, "info", "free text: text EDA in notebook 05"))
        elif role == "categorical" and k > high:
            out.append(Finding("cardinality", col, "info", f"high-cardinality categorical ({k:,} levels)"))
    return out


def check_constant(df: pd.DataFrame, share: float = 0.99) -> list[Finding]:
    """Check ⑤ — constant and near-constant columns (≥ 99% one value, NaN included)."""
    out = []
    for col in df.columns:
        top = df[col].value_counts(dropna=False, normalize=True)
        if len(top) <= 1:
            out.append(Finding("constant", col, "warn", "constant column — carries no information"))
        elif top.iloc[0] >= share:
            out.append(Finding("constant", col, "info", f"near-constant: {show(top.index[0])} in {top.iloc[0]:.1%} of rows"))
    return out


def count_duplicate_rows(df: pd.DataFrame) -> int:
    """Rows identical to an earlier row (64-bit row hashes)."""
    return int(pd.util.hash_pandas_object(df, index=False).duplicated().sum())


def check_duplicate_rows(df: pd.DataFrame, roles: dict[str, str]) -> list[Finding]:
    """Check ⑥ — exact duplicate rows, ignoring identifier columns."""
    ids = [c for c in df.columns if roles[c] == "id"]
    n = count_duplicate_rows(df.drop(columns=ids))
    if n == 0:
        return []
    ignoring = f" ignoring identifier columns {ids}" if ids else ""
    return [Finding("duplicate_rows", "*", "warn", f"{n:,} duplicate rows ({n / len(df):.2%}){ignoring}")]


def check_duplicate_columns(df: pd.DataFrame) -> list[Finding]:
    """Check ⑦ — columns that are exact copies of an earlier column."""
    out, seen = [], {}
    for col in df.columns:
        fingerprint = int(pd.util.hash_pandas_object(df[col], index=False).sum())
        twin = seen.get(fingerprint)
        if twin is not None and df[col].equals(df[twin]):
            out.append(Finding("duplicate_columns", col, "warn", f"identical to {twin!r}"))
        seen.setdefault(fingerprint, col)
    return out


def skewness(x) -> float:
    """Adjusted Fisher–Pearson skewness G1 (NaN ignored)."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    n = x.size
    d = x - x.mean() if n else x
    m2 = np.mean(d**2) if n else 0.0
    if n < 3 or m2 == 0:
        return 0.0
    return float(np.mean(d**3) / m2**1.5 * np.sqrt(n * (n - 1)) / (n - 2))


def iqr_fences(x, k: float = 3.0) -> tuple[float, float]:
    """Tukey fences [Q1 − k·IQR, Q3 + k·IQR] (NaN ignored)."""
    q1, q3 = np.nanpercentile(np.asarray(x, dtype=float), [25, 75])
    return float(q1 - k * (q3 - q1)), float(q3 + k * (q3 - q1))


def check_skewness(df: pd.DataFrame, roles: dict[str, str], info: float = 1.0, warn: float = 5.0) -> list[Finding]:
    """Check ⑧ — skewness of every numeric, non-identifier column (|G1| > info → 'info', > warn → 'warn')."""
    out = []
    for col in df.columns:
        if is_numeric(df[col]) and roles[col] != "id":
            sk = skewness(df[col])
            if abs(sk) > info:
                out.append(Finding("skewness", col, "warn" if abs(sk) > warn else "info",
                                   f"skewness {sk:+.1f}: long {'right' if sk > 0 else 'left'} tail"))
    return out


def check_outliers(df: pd.DataFrame, roles: dict[str, str], k: float = 3.0, warn: float = 0.01) -> list[Finding]:
    """Check ⑨ — share of rows beyond Tukey's far-out fences (skips columns whose IQR is 0)."""
    out = []
    for col in df.columns:
        s = df[col]
        if not is_numeric(s) or s.nunique() < 3 or roles[col] == "id":
            continue
        lo, hi = iqr_fences(s, k)
        if lo == hi:
            continue
        share = float(((s < lo) | (s > hi)).mean())
        if share > 0:
            out.append(Finding("outliers", col, "warn" if share > warn else "info",
                               f"{share:.2%} of rows outside the {k:g}×IQR fences [{lo:,.4g}, {hi:,.4g}]"))
    return out


def check_target(df: pd.DataFrame, target: str | None, kind: str) -> list[Finding]:
    """Check ⑩ — missing labels, class balance, regression skew (and, for Challenge 2, counts)."""
    if target is None:
        return []
    y = df[target]
    out = [Finding("target", target, "critical", f"{int(y.isna().sum()):,} rows have no label")] if y.isna().any() else []
    if kind == "regression":
        sk = skewness(y)
        out.append(Finding("target", target, "warn" if abs(sk) > 1 else "info", f"regression target: skewness {sk:+.2f}"))
    elif kind == "count":
        zeros, mean, var = float((y == 0).mean()), float(y.mean()), float(y.var())
        out.append(Finding("target", target, "warn",
                           f"count target: {zeros:.1%} zeros, mean {mean:.3g}, variance/mean {var / mean:.2f} — "
                           "model a rate per unit of exposure (Poisson/Tweedie), not classes"))
    else:
        shares = y.value_counts(normalize=True)
        out.append(Finding("target", target, "warn" if shares.min() < 0.10 else "info",
                           f"{len(shares)} classes, minority {show(shares.idxmin())} = {shares.min():.1%}"))
    return out


def auc_by_ranks(y, score) -> float:
    """ROC-AUC = P(score of a random positive > score of a random negative), ties count ½."""
    y = np.asarray(y).astype(bool)
    ranks = scipy.stats.rankdata(score)
    n_pos, n_neg = y.sum(), (~y).sum()
    return float((ranks[y].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def to_keys(s: pd.Series, bins: int = 10) -> np.ndarray:
    """Any column → string keys: deciles for many-valued numbers, levels otherwise, 'missing' for NaN."""
    ok = s.notna().to_numpy()
    if is_numeric(s) and s.nunique() > bins:
        codes = pd.qcut(s[ok].rank(method="first"), q=bins, labels=False).to_numpy().astype(int)
        values = np.array([f"q{c}" for c in codes], dtype=object)
    else:
        values = s[ok].astype(str).to_numpy(dtype=object)
    keys = np.full(len(s), "missing", dtype=object)
    keys[ok] = values
    return keys


def target_mean_table(keys: np.ndarray, y: np.ndarray, smooth: float = 5.0) -> tuple[pd.Series, float]:
    """Smoothed mean target per key, plus the prior used for keys never seen."""
    prior = float(np.mean(y))
    stats = pd.DataFrame({"k": keys, "y": y}).groupby("k")["y"].agg(["sum", "count"])
    return (stats["sum"] + smooth * prior) / (stats["count"] + smooth), prior


def encode(keys: np.ndarray, y: np.ndarray, folds: np.ndarray | None, smooth: float = 5.0) -> np.ndarray:
    """Target encoding: out-of-fold if folds are given, in-sample (the trap) if folds is None."""
    if folds is None:
        table, prior = target_mean_table(keys, y, smooth)
        return pd.Series(keys).map(table).fillna(prior).to_numpy(dtype=float)
    enc = np.empty(len(y))
    for f in np.unique(folds):
        held_out = folds == f
        table, prior = target_mean_table(keys[~held_out], y[~held_out], smooth)
        enc[held_out] = pd.Series(keys[held_out]).map(table).fillna(prior).to_numpy(dtype=float)
    return enc


def leakage_scores(df: pd.DataFrame, target: str, roles: dict[str, str], y_bin: np.ndarray | None,
                   *, oof: bool = True, seed: int = SEED) -> pd.Series:
    """Single-feature power per column: AUC of the encoding (0/1 target) or |Spearman ρ| (regression)."""
    y = df[target].to_numpy(dtype=float) if y_bin is None else y_bin
    folds = np.random.default_rng(seed).integers(0, 2, len(df)) if oof else None
    scores = {}
    for col in df.columns:
        if col == target or roles[col] in ("id", "text", "datetime"):
            continue
        enc = encode(to_keys(df[col]), y, folds)
        if np.ptp(enc) == 0:
            scores[col] = 0.5 if y_bin is not None else 0.0
        elif y_bin is None:
            scores[col] = abs(float(scipy.stats.spearmanr(enc, y).statistic))
        else:
            auc = auc_by_ranks(y, enc)
            scores[col] = max(auc, 1 - auc)
    return pd.Series(scores, name="score", dtype=float).sort_values(ascending=False)


def pure_segments(keys: np.ndarray, y: np.ndarray, purity: float = 0.99, min_rows: int = 30) -> list[tuple[str, int, float]]:
    """(key, rows, minority-class rate) of segments with ≥ min_rows rows and a rate ≥ purity or ≤ 1 − purity."""
    seg = pd.DataFrame({"k": keys, "y": y}).groupby("k")["y"].agg(["mean", "size"])
    seg = seg[(seg["size"] >= min_rows) & ((seg["mean"] >= purity) | (seg["mean"] <= 1 - purity))]
    return [(str(k), int(r["size"]), float(r["mean"])) for k, r in seg.iterrows()]


def check_leakage(df: pd.DataFrame, target: str | None, roles: dict[str, str], y_bin: np.ndarray | None,
                  threshold: float = 0.9) -> list[Finding]:
    """Check ⑪ — a high single-feature score (critical) or a pure segment (warn)."""
    if target is None:
        return []
    scores = leakage_scores(df, target, roles, y_bin)
    out = [Finding("leakage", c, "critical", f"single-feature score {v:.3f} ≥ {threshold}: recorded after the outcome?")
           for c, v in scores.items() if v >= threshold]
    for col in scores.index[scores < threshold] if y_bin is not None else []:
        s = df[col]
        segments = [np.where(s.isna(), "missing", "present").astype(object)] if s.isna().any() else []
        if not (is_numeric(s) and s.nunique() > 10):  # levels only, never numeric deciles
            segments.append(to_keys(s))
        for keys in segments:
            for key, n, rate in pure_segments(keys, y_bin):
                out.append(Finding("leakage", col, "warn", f"segment {col} = {key!r} ({n} rows): minority-class rate {rate:.1%}"))
    return out


def check_rules(df: pd.DataFrame, rules: dict | None) -> list[Finding]:
    """Domain rules: each returns True for valid rows (and True where it cannot judge)."""
    out = []
    for name, rule in (rules or {}).items():
        bad = int((~rule(df).fillna(True).astype(bool)).sum())
        if bad:
            out.append(Finding("consistency", name, "critical", f"rule violated by {bad:,} rows ({bad / len(df):.1%})"))
    return out


def check_stability(df: pd.DataFrame, time_col: str, roles: dict[str, str], ratio: float = 2.0,
                    min_rows: int = 30, max_zeros: float = 0.25) -> list[Finding]:
    """Median per period vs overall median (positive numeric columns with ≤ 25% zeros)."""
    sizes = df[time_col].value_counts()
    sub = df[df[time_col].isin(sizes[sizes >= min_rows].index)]
    out = []
    for col in sub.columns:
        s = sub[col]
        if col == time_col or not is_numeric(s) or roles[col] == "id" or (s == 0).mean() > max_zeros or not s.median() > 0:
            continue
        r = (sub.groupby(time_col)[col].median() / s.median()).dropna()
        worst = r.index[np.argmax(np.abs(np.log(r.clip(lower=1e-9))))]
        if not 1 / ratio <= r[worst] <= ratio:
            out.append(Finding("consistency", col, "critical",
                               f"median in {time_col} = {worst} is {r[worst]:.2f}× the overall median"))
    return out


def eda_checklist(df: pd.DataFrame, target: str | None = None, *, time_col: str | None = None,
                  rules: dict | None = None, role_fn: Callable[[pd.Series], str] = column_role,
                  kind_fn: Callable[[pd.Series], str] = target_kind,
                  extra_checks: tuple[Callable[[pd.DataFrame], list[Finding]], ...] = ()) -> pd.DataFrame:
    """Run the 12 checks (plus any extra checks) and return one report sorted critical → warn → info."""
    roles = {c: role_fn(df[c]) for c in df.columns}
    kind = kind_fn(df[target]) if target is not None else "none"
    y_bin = binary_target(df[target], kind) if target is not None else None
    findings = check_shape_and_types(df) + check_missing(df) + check_sentinels(df)
    findings += check_cardinality(df, roles) + check_constant(df)
    findings += check_duplicate_rows(df, roles) + check_duplicate_columns(df)
    findings += check_skewness(df, roles) + check_outliers(df, roles)
    findings += check_target(df, target, kind) + check_leakage(df, target, roles, y_bin)
    findings += check_rules(df, rules) + (check_stability(df, time_col, roles) if time_col else [])
    for check in extra_checks:
        findings += check(df)
    return to_report(findings)


def severity_counts(report: pd.DataFrame) -> dict[str, int]:
    """{'critical': n, 'warn': n, 'info': n}."""
    return {s: int((report["severity"] == s).sum()) for s in SEVERITIES}


def gate(report: pd.DataFrame, max_critical: int = 0) -> bool:
    """True (PASS) when the report has at most max_critical critical findings."""
    n = int((report["severity"] == "critical").sum())
    print(f"{'✅ PASS' if n <= max_critical else '⛔ BLOCK'} — {n} critical finding(s)")
    return n <= max_critical


def print_report(report: pd.DataFrame, title: str, max_rows: int = 12, actionable_only: bool = False) -> None:
    """Print severity counts of the whole report, then its first rows (optionally critical + warn only)."""
    print(f"\n{title} — {severity_counts(report)}")
    rows = report.query("severity != 'info'") if actionable_only else report
    with pd.option_context("display.width", 200, "display.max_colwidth", 120):
        print(rows.head(max_rows).to_string())


# ============================================================================================
# Challenge 1 — a 13th check: PII (e-mail addresses and phone numbers) in text columns
# ============================================================================================
EMAIL = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}"
PHONE = r"\(\d{3}\)\s?\d{3}[-.\s]\d{4}|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b"  # (555) 555-0123 · 555-555-0123
PII_PATTERNS = {"an e-mail address": EMAIL, "a phone number": PHONE}


def mask_email(email: str) -> str:
    """jane.doe@example.com → j***@***.com"""
    user, _, domain = email.partition("@")
    return f"{user[:1]}***@***.{domain.rsplit('.', 1)[-1]}"


def mask_phone(phone: str) -> str:
    """(612) 555-0191 → (***) ***-**91"""
    return re.sub(r"\d", "*", phone[:-2]) + phone[-2:]


def mask_names(text: str) -> str:
    """'My name is Elif Tanaka.' → 'My name is E*** T***.' (masks the two words after a name cue)."""
    return re.sub(r"(?i)(my name is|i'm)\s+(\w)\w*\s+(\w)\w*", r"\1 \2*** \3***", text)


MASKERS = {"an e-mail address": mask_email, "a phone number": mask_phone}


def text_columns(df: pd.DataFrame) -> list[str]:
    """String columns worth scanning (bools, numbers and datetimes cannot hold an address)."""
    return [c for c in df.columns if pd.api.types.is_string_dtype(df[c]) or df[c].dtype == object]


def pii_hits(text: pd.Series) -> pd.DataFrame:
    """One boolean column per PII kind: does the row contain at least one match?"""
    text = text.fillna("").astype(str)
    return pd.DataFrame({kind: text.str.contains(pattern, regex=True) for kind, pattern in PII_PATTERNS.items()})


def check_pii(df: pd.DataFrame) -> list[Finding]:
    """Check ⑬ — rows of each text column that contain an e-mail address or a phone number.

    Severity 'critical': PII must be redacted before the data reach a training job, an eval set,
    a prompt log or a RAG index — whatever the model accuracy, shipping it is a compliance failure.
    """
    out = []
    for col in text_columns(df):
        hits = pii_hits(df[col])
        for kind, pattern in PII_PATTERNS.items():
            n = int(hits[kind].sum())
            if n:
                example = df.loc[hits[kind], col].astype(str).iloc[0]
                masked = MASKERS[kind](re.search(pattern, example).group(0))
                out.append(Finding("pii", col, "critical", f"{n:,} rows ({n / len(df):.1%}) contain {kind}, e.g. {masked}"))
    return out


def redact(text: pd.Series) -> pd.Series:
    """Replace every match by a typed placeholder ([EMAIL], [PHONE])."""
    return text.str.replace(EMAIL, "[EMAIL]", regex=True).str.replace(PHONE, "[PHONE]", regex=True)


def challenge_1() -> None:
    """Add check_pii(df) and run it on make_support_tickets(2000, pii_rate=0.1).

    It should flag `text`, the flagged share should be close to contains_pii.mean(), and we explain
    which PII rows the regexes miss and why.
    """
    print("\n" + "=" * 100 + "\n🧩 Challenge 1 — check_pii\n" + "=" * 100)
    # unit tests first: both patterns and both maskers on hand-written strings
    assert re.search(EMAIL, "write to ana.larsen@example.net today").group(0) == "ana.larsen@example.net"
    assert re.search(PHONE, "call (612) 555-0191 now").group(0) == "(612) 555-0191"
    assert re.search(PHONE, "order #482913 costs 49.00") is None  # order numbers and prices are not phones
    assert mask_email("ana.larsen@example.net") == "a***@***.net"
    assert mask_phone("(612) 555-0191") == "(***) ***-**91"
    assert mask_names("My name is Elif Tanaka.") == "My name is E*** T***."

    tickets = learnkit.data.make_support_tickets(2000, pii_rate=0.1)
    report = to_report(check_pii(tickets))
    print_report(report, "check_pii on 2,000 synthetic tickets")
    learnkit.check(set(report["column"]) == {"text"}, "check_pii flags the free-text column `text` (and nothing else)")

    hits = pii_hits(tickets["text"])
    flagged, truth = hits.any(axis=1), tickets["contains_pii"].astype(bool)
    tp = int((flagged & truth).sum())
    precision, recall = tp / int(flagged.sum()), tp / int(truth.sum())
    print(f"\nflagged share {flagged.mean():.1%} vs contains_pii.mean() {truth.mean():.1%} "
          f"→ precision {precision:.3f}, recall {recall:.3f} ({tp} of {int(truth.sum())} PII rows)")
    learnkit.check(precision == 1.0, "no false positives: every flagged ticket really contains PII")
    learnkit.check(0.6 <= recall <= 0.9, "recall well below 1: the regexes catch e-mails and phones, not names")

    missed = tickets.loc[truth & ~flagged, "text"].astype(str)
    name_only = missed.str.contains(r"(?i)(?:my name is|i'm) \w+ \w+\.?$")
    print(f"\n{len(missed)} PII tickets missed: {int(name_only.sum())} end with a bare name "
          f"('My name is …'), {int((~name_only).sum())} have an e-mail or phone damaged by a typo. Masked examples:")
    for text in missed.head(4):
        print("   …" + mask_names(text)[-55:])
    learnkit.check(name_only.mean() >= 0.8, "most misses are name-only tickets: names have no fixed format")

    # A name rule written for these templates closes the gap here — and shows why it would not generalize.
    names = tickets["text"].astype(str).str.contains(r"(?i)\b(?:my name is|i'm) [a-z]+ [a-z]+[.,]")
    flagged2 = flagged | names
    tp2 = int((flagged2 & truth).sum())
    print(f"\n+ a template-specific name rule: precision {tp2 / flagged2.sum():.3f}, recall {tp2 / truth.sum():.3f}")
    print("  It works only because the synthetic templates always say 'My name is <first> <last>'. Real tickets\n"
          "  say 'this is Ana from Lisbon' or sign off with a bare name; production systems use NER-based\n"
          "  detectors (e.g. Google Cloud Sensitive Data Protection) — see notebook 05 for text EDA.")

    # In the checklist: the PII check blocks the gate until the text is redacted.
    full = eda_checklist(tickets, "escalated", time_col=None, extra_checks=(check_pii,))
    print_report(full.query("severity == 'critical'"), "eda_checklist + check_pii, critical findings only")
    learnkit.check(not gate(full), "the gate blocks the raw tickets because of PII")
    redacted = tickets.assign(text=redact(tickets["text"]))
    learnkit.check(gate(eda_checklist(redacted, "escalated", extra_checks=(check_pii,))),
                   "after redact() the same tickets pass (name-only PII remains: a residual risk to document)")
    print("example after redaction: …" + redacted.loc[hits["a phone number"], "text"].iloc[0][-45:])


# ============================================================================================
# Challenge 2 — the checklist on a new dataset: freMTPL2freq (French motor-insurance claims)
# ============================================================================================
def column_role_v2(s: pd.Series, id_ratio: float = 0.95, text_chars: int = 40) -> str:
    """Like column_role, but an integral float column (1.0, 3.0, …) that is ≥ 95% unique is an ID too.

    The notebook skipped floats because continuous measurements are naturally almost unique. Integral
    floats are different: an integer ID that passed through a float column (an ARFF/CSV numeric field,
    or an integer column that once held a NaN).
    """
    role = column_role(s, id_ratio, text_chars)
    if role == "numeric" and pd.api.types.is_float_dtype(s):
        x = s.dropna().to_numpy()
        if x.size and np.all(np.mod(x, 1) == 0) and s.nunique() >= id_ratio * len(s):
            return "id"
    return role


def target_kind_v2(y: pd.Series) -> str:
    """Adds 'count': non-negative integers, ≥ 3 distinct values, and 0 is the most common value."""
    x = y.dropna()
    if is_numeric(x) and x.nunique() >= 3 and (x >= 0).all() and np.all(np.mod(x.to_numpy(), 1) == 0) \
            and x.value_counts().idxmax() == 0:
        return "count"
    return target_kind(y)


def check_quoted_text(df: pd.DataFrame) -> list[Finding]:
    """A check this dataset taught us: text values still wrapped in quote characters ('Regular')."""
    out = []
    for col in text_columns(df):
        text = df[col].dropna().astype(str)
        quoted = text.str.match(r"""^(['"]).*\1$""")
        if quoted.mean() >= 0.5:
            out.append(Finding("shape_and_types", col, "warn",
                               f"{quoted.mean():.0%} of values wrapped in quotes, e.g. {text[quoted].iloc[0]} — strip at load time"))
    return out


FREMTPL_RULES = {
    "Exposure <= 1 year": lambda d: d["Exposure"] <= 1,  # a yearly policy record cannot cover > 1 year
    "DrivAge >= 18": lambda d: d["DrivAge"] >= 18,
    "BonusMalus in [50, 350]": lambda d: d["BonusMalus"].between(50, 350),  # French bonus-malus range
}


def challenge_2() -> None:
    """Run the checklist on freMTPL2freq (50,000 sampled policies, target ClaimNb).

    Which findings are critical or warn? Is IDpol caught as an identifier? Is treating ClaimNb as a
    classification target right, and what should check_target do instead?
    """
    print("\n" + "=" * 100 + "\n🧩 Challenge 2 — freMTPL2freq\n" + "=" * 100)
    full = fetch_openml(data_id=41214, as_frame=True, parser="auto").frame
    df = full.sample(50_000, random_state=SEED).reset_index(drop=True)
    print(f"{len(full):,} policies → sample of {len(df):,}; dtypes: {df.dtypes.astype(str).to_dict()}")

    # ---- 1. the notebook's checklist, unchanged ------------------------------------------------
    v1 = eda_checklist(df, "ClaimNb")
    print_report(v1, "notebook checklist (v1), first critical + warn rows", max_rows=8, actionable_only=True)
    n_pure_v1 = int(v1["detail"].str.startswith("segment").sum())
    learnkit.check(column_role(df["IDpol"]) == "numeric", "v1 misses IDpol: float64 dtype → the ID rule skips it")
    learnkit.check("duplicate_rows" not in set(v1["check"]),
                   "…and therefore misses the duplicates too: a unique 'numeric' IDpol makes every row look distinct")
    learnkit.check(target_kind(df["ClaimNb"]) == "classification" and n_pure_v1 >= 20,
                   f"v1 treats ClaimNb as 5 classes with minority '4' (1 row of 50,000) → {n_pure_v1} bogus 'pure segments'")
    print("   Why bogus: with one positive row, every level with ≥ 30 rows has a 'minority-class rate' of 0%.\n"
          "   A wrongly typed target silently poisons every check downstream of it.")

    # ---- 2. the improved checklist -------------------------------------------------------------
    v2 = eda_checklist(df, "ClaimNb", rules=FREMTPL_RULES, role_fn=column_role_v2, kind_fn=target_kind_v2,
                       extra_checks=(check_quoted_text,))
    print_report(v2, "improved checklist (v2), critical + warn rows", actionable_only=True)
    n_dup = count_duplicate_rows(df.drop(columns="IDpol"))
    learnkit.check(n_dup > 0 and "duplicate_rows" in set(v2["check"]),
                   f"v2 drops IDpol before hashing rows → {n_dup} duplicate policies (identical in all 11 other columns)")
    learnkit.check(column_role_v2(df["IDpol"]) == "id" and "IDpol" in set(v2.query("check == 'cardinality'")["column"]),
                   "v2 catches IDpol: integral float, 100% unique → identifier")
    learnkit.check(target_kind_v2(df["ClaimNb"]) == "count", "v2 recognizes ClaimNb as a count target")
    learnkit.check(not v2["detail"].str.startswith("segment").any(), "v2: no bogus pure segments for 'at least one claim'")
    learnkit.check("VehGas" in set(v2.query("check == 'shape_and_types' and severity == 'warn'")["column"]),
                   "v2 flags the quoted VehGas values (an export artifact)")
    n_long = int((df["Exposure"] > 1).sum())
    learnkit.check(n_long > 0 and "Exposure <= 1 year" in set(v2["column"]),
                   f"domain rule: {n_long} policies report an exposure above 1 year (data errors to cap)")
    learnkit.check(gate(v1) and not gate(v2), "the improved checklist blocks data the naive one let through")

    # ---- 3. why it matters: the count target and the order of IDpol ----------------------------
    y = df["ClaimNb"]
    lam = float(y.sum() / len(y))
    counts = y.value_counts().sort_index()
    expected = len(y) * scipy.stats.poisson.pmf(counts.index, lam)
    rate_by_id = df.groupby(pd.qcut(df["IDpol"], 10, labels=False))["ClaimNb"].apply(lambda s: (s > 0).mean())
    print(f"\nClaimNb: mean {y.mean():.4f}, variance {y.var():.4f} (Poisson would give variance = mean); "
          f"observed vs Poisson counts: {dict(zip(counts.index.tolist(), counts.tolist(), strict=True))} vs "
          f"{dict(zip(counts.index.tolist(), expected.round(0).astype(int).tolist(), strict=True))}")
    print("   Twice as many 2-claim policies as a single Poisson predicts: overdispersion, partly because exposures\n"
          "   differ (a 0.1-year policy has far fewer chances to claim) — another reason to model a rate.")
    print(f"share of policies with ≥ 1 claim per IDpol decile: {rate_by_id.round(3).tolist()}")
    first_no_claim = int(np.argmax(full["ClaimNb"].to_numpy() == 0))
    learnkit.check(rate_by_id.iloc[0] > 3 * rate_by_id.iloc[1:].mean() and first_no_claim > 5000,
                   f"IDpol encodes the file order: the first {first_no_claim:,} policies of the full file all have a claim")
    print(f"   → first decile {rate_by_id.iloc[0]:.1%} vs {rate_by_id.iloc[1:].mean():.1%} elsewhere: the file was assembled\n"
          "     claims-first, so even a 'harmless' ID leaks. Never a feature, and never split train/test by IDpol order.\n"
          "     Model ClaimNb as a Poisson rate with Exposure as offset (Folder 02); the scikit-learn insurance\n"
          "     examples also cap ClaimNb at 4 and Exposure at 1 for the same data errors.")

    fig, axes = plt.subplots(1, 2, figsize=(11, 3.6))
    axes[0].bar(counts.index - 0.2, counts.to_numpy(), width=0.4, color=learnkit.plots.PALETTE[0], label="observed")
    axes[0].bar(counts.index + 0.2, expected, width=0.4, color=learnkit.plots.PALETTE[1], label=f"Poisson λ = {lam:.3f}")
    axes[0].set(yscale="log", xlabel="claims per policy (ClaimNb)", ylabel="policies (log scale)", title="A count target, not 5 classes")
    axes[0].legend()
    axes[1].bar(rate_by_id.index, rate_by_id.to_numpy(), color=learnkit.plots.PALETTE[3])
    axes[1].set(xlabel="IDpol decile (file order)", ylabel="share with ≥ 1 claim", title="The ID leaks the file order")
    path = learnkit.artifact_path("01", "challenge2_fremtpl.png")
    fig.savefig(path, dpi=80)
    plt.close(fig)
    shown = path.relative_to(learnkit.LEARNING_ROOT) if path.is_relative_to(learnkit.LEARNING_ROOT) else path
    print(f"figure saved to {shown}")


# ============================================================================================
# ✅ Self-check — computed answers to questions 2–5 (question 1 is answered in the README)
# ============================================================================================
AMES_RULES = {
    "YearBuilt <= YrSold": lambda d: d["YearBuilt"] <= d["YrSold"],
    "YearRemodAdd >= YearBuilt": lambda d: d["YearRemodAdd"] >= d["YearBuilt"],
    "1stFlrSF + 2ndFlrSF + LowQualFinSF == GrLivArea": lambda d: d["1stFlrSF"] + d["2ndFlrSF"] + d["LowQualFinSF"] == d["GrLivArea"],
    "BsmtFinSF1 + BsmtFinSF2 + BsmtUnfSF == TotalBsmtSF": lambda d: d["BsmtFinSF1"] + d["BsmtFinSF2"] + d["BsmtUnfSF"] == d["TotalBsmtSF"],
}


def check_zero_share(df: pd.DataFrame, time_col: str, max_change: float = 0.2, min_rows: int = 30) -> list[Finding]:
    """Q4's missing check: the share of zeros per period vs overall (catches 'all zeros since 2010')."""
    sizes = df[time_col].value_counts()
    sub = df[df[time_col].isin(sizes[sizes >= min_rows].index)]
    out = []
    for col in sub.columns:
        if col == time_col or not is_numeric(sub[col]):
            continue
        is_zero = sub[col].eq(0)
        change = is_zero.groupby(sub[time_col]).mean() - is_zero.mean()
        worst = change.abs().idxmax()
        if abs(change[worst]) > max_change:
            out.append(Finding("consistency", col, "critical",
                               f"share of zeros in {time_col} = {worst} differs by {change[worst]:+.0%} from overall"))
    return out


def self_check() -> None:
    """Questions 2–5 of the notebook's ✅ Self-check, answered with numbers."""
    print("\n" + "=" * 100 + "\n✅ Self-check answers\n" + "=" * 100)
    ames = fetch_openml(data_id=42165, as_frame=True, parser="auto").frame
    titanic = learnkit.data.load_titanic()
    rng = np.random.default_rng(SEED)

    # Q2 — forgetting the folds
    roles = {c: column_role(titanic[c]) for c in titanic.columns}
    y = binary_target(titanic["survived"], "classification")
    in_sample = leakage_scores(titanic, "survived", roles, y, oof=False)
    oof = leakage_scores(titanic, "survived", roles, y)
    flagged_in, flagged_oof = sorted(in_sample.index[in_sample >= 0.9]), sorted(oof.index[oof >= 0.9])
    name_in = auc_by_ranks(y, encode(to_keys(titanic["name"]), y, None))
    print(f"Q2: in-sample encoding flags {flagged_in} (ticket {in_sample['ticket']:.3f} vs {oof['ticket']:.3f} out-of-fold);"
          f" out-of-fold only {flagged_oof}.\n    `name` is skipped as an identifier — in-sample it would score {name_in:.3f}.")
    learnkit.check(flagged_oof == ["boat"] and len(flagged_in) > 1,
                   "without folds, memorizing high-cardinality columns look like leaks (false alarms)")

    # Q3 — swapping YearBuilt with YrSold
    bad = ames.copy()
    swap = rng.random(len(bad)) < 0.10
    bad.loc[swap, ["YearBuilt", "YrSold"]] = bad.loc[swap, ["YrSold", "YearBuilt"]].to_numpy()
    roles = {c: column_role(bad[c]) for c in bad.columns}
    found = to_report(check_rules(bad, AMES_RULES) + check_stability(bad, "YrSold", roles))
    same = int((swap & (ames["YearBuilt"] == ames["YrSold"])).sum())
    kept = int(bad["YrSold"].map(bad["YrSold"].value_counts()).ge(30).sum())
    print(f"Q3: {int(swap.sum())} rows swapped; rules violated → {dict(zip(found['column'], found['detail'], strict=True))}")
    print(f"    {same} swapped houses were sold in the year they were built (swap changes nothing). The stability check\n"
          f"    groups by the corrupted YrSold: the swapped rows land in 'years' like 1965 with < 30 rows and are dropped\n"
          f"    ({kept:,} of 1,460 rows still analysed), so it sees no drift — the domain rule does the work.")
    learnkit.check("YearBuilt <= YrSold" in set(found["column"]), "Q3: 'YearBuilt <= YrSold' catches the swap")

    # Q4 — the cost of skipping zero-inflated columns
    zeroed = ames.copy()
    zeroed.loc[zeroed["YrSold"] == 2010, "WoodDeckSF"] = 0  # a pipeline writes 0 instead of the deck area
    roles = {c: column_role(zeroed[c]) for c in zeroed.columns}
    median_based = [f.column for f in check_stability(zeroed, "YrSold", roles)]
    zero_based = [f.column for f in check_zero_share(zeroed, "YrSold")]
    print(f"Q4: WoodDeckSF zeroed for 2010 ({int((ames['YrSold'] == 2010).sum())} sales, {ames['WoodDeckSF'].eq(0).mean():.0%} zeros"
          f" already) → median check flags {median_based}, zero-share check flags {zero_based}")
    learnkit.check(check_zero_share(ames, "YrSold") == [], "Q4: the zero-share check is quiet on clean Ames")
    learnkit.check("WoodDeckSF" not in median_based and "WoodDeckSF" in zero_based,
                   "Q4: the zero-share check catches what the median check skips")

    # Q5 — a garage built before the house?
    rule = {"GarageYrBlt >= YearBuilt": lambda d: (d["GarageYrBlt"] >= d["YearBuilt"]) | d["GarageYrBlt"].isna()}
    violators = ames.loc[~rule["GarageYrBlt >= YearBuilt"](ames), ["YearBuilt", "GarageYrBlt", "YearRemodAdd"]]
    gap = violators["YearBuilt"] - violators["GarageYrBlt"]
    print(f"Q5: {len(violators)} clean houses violate it; garage older by {gap.min():.0f}–{gap.max():.0f} years "
          f"(median {gap.median():.0f}). Small gaps look like recording noise, large ones like an old garage kept\n"
          f"    when the house was rebuilt — plausible, so 'warn and ask the data owner', not 'delete'.")
    learnkit.check(len(violators) == 9, "Q5: 9 clean rows violate GarageYrBlt >= YearBuilt")


if __name__ == "__main__":
    learnkit.setup()
    challenge_1()
    challenge_2()
    self_check()
    print("✅ All 01 challenges solved")
