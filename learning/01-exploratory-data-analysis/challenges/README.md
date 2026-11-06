# 🧩 Folder 01 challenges — Exploratory Data Analysis

> Every notebook ends with two 🧩 challenges. This is where the folder's tools become *your* tools: each challenge
> asks you to extend something you built, or to point it at data it has never seen. The folder closes with a
> 🎯 mini-project that strings everything together.

**How to work on them**

1. Try each challenge on your own first (about 30–60 minutes each). Every building block you need is in the notebook.
2. Stuck? Open **💡 Hints**. They point you at the right tool without giving the answer away.
3. Then check your work. Each notebook has a runnable reference script in [`solutions/`](solutions/), and the
   **🔎 What the reference solution finds** boxes summarize what each script measures, so you can compare numbers
   without reading its code.
4. Finish with the [🎯 mini-project](#-mini-project--ship-a-dataset-with-a-contract), and grade yourself with its rubric.

## Overview and how to run the reference solutions

| Notebook | 🧩 Challenge 1 | 🧩 Challenge 2 | Reference solution | Runtime |
| :---: | :--- | :--- | :--- | :---: |
| 01 ⚡ | A 13th check: `check_pii(df)` | The checklist on freMTPL2freq | [`01_solutions.py`](solutions/01_solutions.py) | ≈ 10 s |
| 02 | A stateful `Winsorizer` | Alert rules for LLM latencies | [`02_solutions.py`](solutions/02_solutions.py) | ≈ 10 s |
| 03 ⚡ | Multiple imputation and Rubin's rule | MNAR in an AI-ops log | [`03_solutions.py`](solutions/03_solutions.py) | ≈ 15 s |
| 04 | Adversarial validation: 2011 vs 2012 | A mixed-type association matrix | [`04_solutions.py`](solutions/04_solutions.py) | ≈ 30 s |
| 05 ⚡ | Gopher rules versus FineWeb line rules | Deduplicate the Dolly-15k instructions | [`05_solutions.py`](solutions/05_solutions.py) | ≈ 10 s |
| 06 | Token-budget and PII checks | Bike Sharing: a 2011 contract meets 2012 | [`06_solutions.py`](solutions/06_solutions.py) | ≈ 10 s |
| 07 ☁️ | Notebook 06's contract, in SQL | PSI in the warehouse | hints only (needs a billed project) | — |
| 🎯 | Mini-project: ship a dataset with a contract | | [`mini_project_reference.py`](solutions/mini_project_reference.py) | ≈ 10 s |

```bash
cd learning
uv run --offline python 01-exploratory-data-analysis/challenges/solutions/01_solutions.py
# … one script per notebook; 05 needs the tokenization group (uv sync --group tokenization, or --all-groups)
uv run --offline python 01-exploratory-data-analysis/challenges/solutions/mini_project_reference.py
```

Every script is **standalone**: it re-implements the few notebook functions it needs, so you can read it top to bottom.
It prints what it finds, **asserts** it (the script fails loudly if a number drifts), saves figures under
`learning/.cache/artifacts/01/` (git-ignored, so nothing lands in the repository), and ends with `✅ All NN challenges solved`.
The scripts also answer a few ✅ Self-check questions with numbers. Notebook 01's answers are at the end of
`01_solutions.py`.

---

## 01 ⚡ · First look and the EDA checklist

[Open the notebook](../01_first_look_and_eda_checklist.ipynb) · [reference solution](solutions/01_solutions.py)

### 🧩 Challenge 1 — A 13th check: `check_pii(df)`

> Add a 13th check, `check_pii(df)`, that scans text columns for e-mail addresses and phone numbers with regular
> expressions and reports the number of rows affected plus one *masked* example (`j***@***.com`). Run it on
> `learnkit.data.make_support_tickets(2000, pii_rate=0.1)`: it should flag `text`, and the share of flagged rows should
> be close to `contains_pii.mean()`. Which PII rows does your regex miss, and why?

<details><summary>💡 Hints</summary>

- Follow the pattern of the other 12 checks: take a DataFrame and return a `list[Finding]`, where
  `Finding(check="pii", column=..., severity="critical", detail=...)`. `column_role()` from Step 5 tells you which
  columns hold free text.
- E-mail: something like `[\w.+-]+@[\w-]+(?:\.[\w-]+)+`. Phone: optional `+country`, then digit groups separated by
  spaces, dots, dashes or parentheses. Require at least 9 digits so that dates and order numbers don't match.
- Mask *before* you print anything: keep the first character of an e-mail and the last two digits of a phone number.
- Compare your row-level flags with `contains_pii` to get precision and recall, then read a few of the *missed* rows (masked).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- `text` is the only flagged column: 110 rows contain an e-mail address and 41 a phone number. That is 7.5% of the
  rows, against a true PII share of 9.1%.
- Precision is **1.000** and recall is **0.830** (151 of 182 PII rows). All 31 misses are tickets whose only PII is a
  person's name ("My name is E*** T***."). Names have no fixed format. A template-specific rule reaches recall 1.000
  on this synthetic data, but only because the generator always writes "My name is …". Real systems use NER-based
  detectors such as Google Cloud Sensitive Data Protection (more text EDA in notebook 05).
- As a gate, `check_pii` blocks the raw tickets, and the same tickets pass after a `redact()` step.

</details>

### 🧩 Challenge 2 — The checklist on freMTPL2freq

> Run the checklist on the French motor-insurance claims table
> `fetch_openml(data_id=41214, as_frame=True, parser="auto").frame` (freMTPL2freq, 678,013 policies — sample 50,000
> rows with `random_state=42`) with target `ClaimNb`. Which findings are `critical` or `warn`? Is `IDpol` caught as an
> identifier? The target check treats `ClaimNb` as a classification target with many classes — is that right, and what
> would you change in `check_target`?

<details><summary>💡 Hints</summary>

- Look at the dtypes first. What is the dtype of `IDpol`, and does your identifier rule look at that dtype at all?
- If the ID is not recognized, every row looks unique. Count duplicate rows again *without* the identifier.
- `ClaimNb` counts events during `Exposure` years. How many rows have each value? A Poisson distribution with the same
  mean predicts how many policies should have 2 claims. Compare that with what you observe.
- Domain knowledge is a check too: can a one-year policy file report more than one year of exposure?
- Look at the claim rate across `IDpol` deciles. Does the order of the file carry information?

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **The notebook's checklist (v1)** reports 0 critical, 43 warn and 9 info findings, and most of them are wrong. The
  float64 `IDpol` slips past the ID rule, so the 370 duplicate policies stay hidden. `ClaimNb` is read as 5 classes
  whose minority class has a single row, which produces 41 bogus "pure segments".
- **An improved checklist (v2)** reports 1 critical and 5 warn findings:
  - critical: 96 policies have `Exposure` > 1 year;
  - warn: `IDpol` is an identifier;
  - warn: 370 duplicate rows once `IDpol` is ignored;
  - warn: `Density` is heavy-tailed;
  - warn: `ClaimNb` is a count target (95.1% zeros), so it should be modelled as a Poisson/Tweedie rate, not as classes;
  - warn: every `VehGas` value is wrapped in quotes.
- **Overdispersion:** 128 policies have 2 claims, while a Poisson with the same mean predicts 64. Exposure varies,
  which is another reason to model a rate (Folder 02).
- **A hidden leak:** `IDpol` encodes the file order. The first 9,387 policies of the full file all have a claim, so
  the first decile has a claim rate of 17.6% against 3.5% elsewhere. Never use the ID as a feature, and never split
  train/test by ID order.

</details>

---

## 02 · Distributions, outliers and transformations

[Open the notebook](../02_distributions_outliers_and_transformations.ipynb) · [reference solution](solutions/02_solutions.py)

### 🧩 Challenge 1 — A stateful `Winsorizer`

> *A stateful `Winsorizer`.* Write `Winsorizer(lower=1.0, upper=99.0)` as a scikit-learn transformer (subclass
> `TransformerMixin` and `BaseEstimator`, mixin first): `fit` learns each column's training-set `lower` / `upper`
> percentiles, `transform` clips to them. On the break-it data (1% unit bug), compare
> `Winsorizer → StandardScaler → KNeighborsRegressor(10)` with `RobustScaler → KNeighborsRegressor(10)` (test R² and a
> paired bootstrap CI). Then raise the contamination to 2%: what happens to the winsorized pipeline, and how should
> the clip percentile relate to the contamination rate?

<details><summary>💡 Hints</summary>

- Learn the limits in `fit` with `np.nanpercentile(X, [lower, upper], axis=0)`, store them in attributes that end in
  `_` (for example `lower_`), and use `np.clip` in `transform`. `OneToOneFeatureMixin` gives you
  `get_feature_names_out` for free.
- The order of the base classes matters: `class Winsorizer(TransformerMixin, BaseEstimator)`. Put the mixin first,
  and check the result with `sklearn.utils.get_tags(Winsorizer())`.
- For the paired bootstrap, resample the *same* test rows for both pipelines (`learnkit.stats.paired_bootstrap`).
- Print the learned cap for `MedInc` at each contamination rate. Where does the 99th percentile land when 2% of the
  rows are corrupted?

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **At 1% contamination,** `Winsorizer(1, 99) → StandardScaler` reaches test R² **0.728**, against **0.693** for
  `RobustScaler`. The paired gain is 0.034 (95% CI 0.026–0.043). The learned cap for `MedInc` is 15.00, a real income,
  so the bug is clipped away. Winsorizing every column also tames the natural giants of `AveOccup` and `Population`:
  on clean data the winsorized pipeline scores 0.731, against 0.686 for `StandardScaler` alone.
- **At 2%,** the 99th percentile lands *inside* the corrupted values (cap 34,900), and R² falls to 0.638, below
  RobustScaler's 0.691. A 97th-percentile clip recovers 0.711.
- **The rule:** the share of rows above `upper` must clearly exceed the contamination rate. The safety margin costs a
  little: at 1%, the 97th-percentile clip scores 0.714 against 0.728.
- **A gotcha:** in scikit-learn 1.9.1, `class W(BaseEstimator, TransformerMixin)` silently drops the transformer tags.
  That is why the statement says "mixin first".

</details>

### 🧩 Challenge 2 — Alert rules for LLM latencies

> *Alert rules for LLM latencies.* Simulate 10,000 request latencies (`lognormal(log(800), σ)` ms) in which a share
> of requests times out at 30,000 ms. For timeout shares of 1%, 5%, 10% and 20% and σ ∈ {0.3, 0.6}, compute the
> precision and recall of the z-rule, the Tukey 1.5× and 3× fences and the MAD rule, each on raw and on log
> latencies. Which rule would you put in the pager, and which ones go silent during a big incident?

<details><summary>💡 Hints</summary>

- Precision is the share of alerts that are real timeouts, and recall is the share of timeouts that raise an alert.
  When a rule flags nothing, precision is undefined. Report `NaN`, not 0.
- Remember the tight-cluster ceiling from Step 3: a cluster holding a share ε of the data can never reach
  |z| > `sqrt((1 − ε) / ε)`. Compute that ceiling for each timeout share before you look at the results.
- Healthy lognormal latencies have a long right tail. Expect robust rules on the *raw* scale to raise many false alarms.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **The pager rule is `MAD > 3.5` on log latencies:** recall 1.00 in all 8 settings and precision ≥ 0.96.
- **The z-rule goes silent exactly when the incident grows.** At 20% timeouts, the ceiling is ≈ 2.0 on both scales.
  At 10% it is a coin flip: the ceiling is 3.007, and a timeout's raw z is 3.005 for σ = 0.3 (caught) but 2.999 for
  σ = 0.6 (missed).
- **Robust rules on raw latencies flood the pager:** MAD precision is 0.25 at 1% timeouts with σ = 0.6.
- **Tukey 3× on log is precise but goes silent at 20% with σ = 0.6.** The timeouts drag Q3, and with it the fence,
  above themselves.

</details>

---

## 03 ⚡ · Missingness and data quality

[Open the notebook](../03_missingness_and_data_quality.ipynb) · [reference solution](solutions/03_solutions.py)

### 🧩 Challenge 1 — Multiple imputation and Rubin's rule

> *Multiple imputation.* Take the MAR scenario (`scenarios["MAR"]`: `AveRooms` driver, 20% of `MedInc` missing) and
> split it as in Step 3. Complete the data 5 times with `IterativeImputer(sample_posterior=True, random_state=s)` for
> `s = 0..4` (fitted on the training rows only); on each completed table fit `make_pipeline(StandardScaler(), Ridge())`
> and record the standardized coefficient of `MedInc` and the test R². Report the mean and the between-imputation
> spread, then combine them with Rubin's rule (total variance = within + (1 + 1/m) × between). How much uncertainty
> does a single imputation hide?

<details><summary>💡 Hints</summary>

- `IterativeImputer` lives behind `from sklearn.experimental import enable_iterative_imputer`. Fit it on the training
  rows only, then transform both splits.
- *Within* variance is the average of the squared standard errors of the coefficient, one per imputation. Get each
  standard error from a bootstrap of the training rows, or from the OLS formula. *Between* variance is the variance of
  the 5 coefficient estimates.
- "How much does a single imputation hide?" Compare the single-imputation standard error with the Rubin total
  standard error.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **The 5 imputations give `MedInc` coefficients from 0.722 to 0.743** (pooled 0.728, against 0.852 on the complete
  data) and test R² from 0.518 to 0.525.
- **A single imputation understates the standard error by a factor of 1.29.** The single-imputation SE is 0.0115,
  against a Rubin total SE of 0.0149. 40% of the coefficient's variance comes from the missing data.
- **Bonus:** adding the outcome to the imputation model removes the attenuation, but the misspecified linear model
  over-corrects it (pooled 0.946, against 0.852 on the complete data).

</details>

### 🧩 Challenge 2 — MNAR in an AI-ops log

> *MNAR in an AI-ops log.* `learnkit.data.make_support_tickets(3000, seed=42)` has a heavy-tailed
> `resolution_minutes`. Make the longest tickets go missing: MNAR with
> `p = missing_probability(np.log(resolution_minutes), 0.25, 2.0)` and one coin flip per ticket
> (`np.random.default_rng(42)`). (a) How biased is the observed mean? (b) Impute from the observed correlates
> `complexity` and `priority` (group means or medians, or an `IterativeImputer` on one-hot columns) and report how much
> of the bias you recover. (c) Run `mask_auc` with those correlates: what does it tell you, and what can it *not* tell
> you?

<details><summary>💡 Hints</summary>

- "Bias recovered" = 1 − (bias after imputation) / (bias of the observed mean).
- Group-mean imputation: `df.groupby(["complexity", "priority"])["resolution_minutes"].transform("mean")` computed on
  the observed rows, then used to fill the holes.
- In (c), think about what the mask test *can* see (the correlates) and what it cannot see (the hidden values themselves).

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **About 24.9% of the tickets go missing.** The observed mean is 50.3 min against a true 86.1 min, a bias of **−41.6%**.
- **Filling by group mean recovers 49% of the bias** (−21.1% remains). Group medians and an iterative imputer on log
  minutes each recover 37%.
- **Mask AUC 0.827:** the holes are clearly *not* MCAR, because they follow the ticket type. But inside each
  complexity × priority group, the hidden tickets are still 1.6× longer (median over 9 groups). The mask test cannot
  see that MNAR part, and that is why imputation recovers only half of the bias.

</details>

---

## 04 · Relationships, correlation and leakage

[Open the notebook](../04_relationships_correlation_and_leakage.ipynb) · [reference solution](solutions/04_solutions.py)

### 🧩 Challenge 1 — Adversarial validation: 2011 vs 2012

> Can a model tell 2011 from 2012 in the Bike Sharing data when it is not told the year? Label 2011 rows 0 and 2012
> rows 1, drop `count` and `year`, and estimate how well a `HistGradientBoostingClassifier` separates the two years
> (cross-validated ROC-AUC) twice: with shuffled 5-fold CV, and with 5 folds grouped by day
> (`GroupKFold(5, shuffle=True, random_state=42)` with `groups=day`, where `day = (bikes["hour"].diff() < 0).cumsum()`).
> Why do the two AUCs differ, and which one answers the question? Which features give the year away (held-out
> `permutation_importance`)? Relate the result to 💥 Break-it 2.

<details><summary>💡 Hints</summary>

- `cross_val_score(model, X, y, cv=..., scoring="roc_auc")` runs both schemes; add `groups=day` for the `GroupKFold`
  only (`KFold` ignores groups and warns). `HistGradientBoostingClassifier(categorical_features="from_dtype")` reads
  `season`, `holiday`, `workingday` and `weather` natively.
- Before trusting a score, count the test hours whose day also has hours in the training folds:
  `np.isin(day[test], day[train]).mean()`.
- Run `permutation_importance(..., scoring="roc_auc")` on each held-out fold and average over the folds, for both
  schemes.
- To see what really differs between the years, compare the monthly means of `temp` and `humidity` in 2011 and 2012.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **Shuffled folds "separate" the years (ROC-AUC 0.827); grouped by day the model barely beats a coin (0.545, folds
  0.496–0.564).** With shuffled folds 100.0% of the test hours have hours of the same day in training (0.0% when
  grouped): the model recognizes the *day* — its weather and weekday — and copies that day's label.
- **The grouped score answers the question:** the features hardly know the year, yet demand grew from 143.8 to 234.7
  rentals per hour (+63%). Only time can carry that growth — 💥 Break-it 2 again: same-day neighbours inflated the
  shuffled K-fold R² (0.947 vs 0.802), and fold 3, trained on 2011, under-predicted 2012.
- **What gives the year away depends on the scheme.** Shuffled: `month` 0.204, `temp` 0.174, `humidity` 0.169,
  `weekday` 0.071. On unseen days only weather-for-the-season remains — `humidity` 0.052, `temp` 0.041, `month` 0.038 —
  and `weekday` drops to −0.048: it only fingerprinted days. The real differences: January and March 2012 were 3.2 °C
  and 4.9 °C warmer, and April and September 2011 were more humid (+0.16 and +0.14).
- **Caveat:** folds grouped by *week* give AUC 0.389 — below 0.5. Holding out whole weeks removes many same-year rows
  of that season from training, so exactly there the model leans toward the other year: a design artifact, not a
  signal. Group by the unit that leaks (here the day).

</details>

### 🧩 Challenge 2 — A mixed-type association matrix

> Build a mixed-type association matrix for the Adult census dataset (`fetch_openml(name="adult", version=2)`):
> Pearson r for numeric–numeric pairs, Cramér's V for categorical–categorical pairs and the correlation ratio η for
> numeric–categorical pairs, then plot it as a heatmap.

<details><summary>💡 Hints</summary>

- η² is the share of a numeric column's variance explained by the category means (between-group sum of squares /
  total sum of squares). It equals the R² of a one-way ANOVA, which makes a good parity check.
- Reuse your Cramér's V from Step 4, and check it against `scipy.stats.contingency.association`.
- All three measures live on $[0, 1]$ if you take $|r|$, so a single colour scale works for the heatmap.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **`education` and `education-num` have η = 1**, so one is a pure recoding of the other: drop one of them.
- **Redundant demographics:** V(relationship, sex) = 0.647 and V(relationship, marital-status) = 0.488. The
  strongest associations with the target `class` are `relationship` (0.454) and `marital-status` (0.448).
- Parity: η² matches the ANOVA R² to about 1e-16, and V matches SciPy exactly.

</details>

---

## 05 ⚡ · EDA for text and LLM datasets

[Open the notebook](../05_eda_for_text_and_llm_datasets.ipynb) · [reference solution](solutions/05_solutions.py)

### 🧩 Challenge 1 — Gopher rules versus FineWeb line rules

> Implement `gopher_flags(text)` with the Gopher quality rules — 50 to 100,000 words, mean word length 3–10
> characters, symbol-to-word ratio (`#` and ellipses) below 0.1, and at least 2 of the stop words
> `the, be, to, of, and, that, have, with` — and score it on `learnkit.data.make_web_corpus(1500)` next to the FineWeb
> line rules. Which document kinds does each rule catch, and how many clean documents does the 50-word minimum discard?

<details><summary>💡 Hints</summary>

- Return one boolean per rule (`True` means "this rule would drop the document"), so you can see *which* rule fires.
  Add an "any Gopher rule" column at the end.
- Gopher counts whitespace-separated words. Strip punctuation from each word before you compare it with the stop words.
- The corpus has a hidden `kind` column (clean, boilerplate-heavy, spam, code, foreign, too short, duplicates, PII
  leaks). Group the flags by `kind` to get a catch rate per kind, and reuse the notebook's FineWeb line rules unchanged.
- Before you judge the 50-word minimum, look at the word counts of the clean pages.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **The two rule families are complementary.** Gopher's document rules catch **0%** of the boilerplate-heavy pages and
  the FineWeb line rules catch 100%. On foreign-language pages it is the reverse: Gopher catches 100% (no English stop
  words), the line rules 0%.
- Every spam, code and too-short page is caught by both families.
- **The price of a length rule:** the 50-word minimum alone discards **310 of the 738 clean pages (42%)**. Clean pages
  in this synthetic crawl have a median of only 54 words. Thresholds are corpus-specific, so measure what a filter
  removes from known-good data before you adopt it.

</details>

### 🧩 Challenge 2 — Deduplicate the Dolly-15k instructions

> Find exact duplicates of the normalized instruction, then near-duplicates with `MinHashLSH` (threshold ≈ 0.7) on word
> 3-grams. Report the near-duplicate rate per category and how many duplicate groups carry different responses — and
> how many of those differences disappear once you compare the contexts too.

<details><summary>💡 Hints</summary>

- Normalize first: lowercase and collapse whitespace. Exact duplicates are then repeated normalized strings.
- Build one `MinHash` per instruction from its set of word 3-grams (`MinHash.bulk(..., num_perm=128)` is fast), insert
  them into a `MinHashLSH(threshold=0.7, num_perm=128)` and query each one. LSH returns *candidates*: keep only pairs
  whose true 3-gram Jaccard similarity is ≥ 0.7.
- Merge exact and near-duplicate pairs into groups with union–find. Each group of size k has k − 1 removable copies.
- Different responses inside a group are not always a conflict. Compare the normalized instruction, then instruction
  + context, before you call two answers contradictory, and remember that different wording is not disagreement.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **250 exact copies** after normalization. LSH proposes 3,130 candidate pairs, and 1,522 survive Jaccard
  verification. Together they form **214 duplicate groups with 361 removable copies (2.4% of the rows)**.
- The duplicate rate is highest in `general_qa` (5.1%) and `open_qa` (3.4%), and lowest in `classification` (0.7%).
- **199 of the 214 groups carry different responses.** 51 are near-identical instructions about different things
  ("the founder of House X" vs "of House Y"). 20 are one template instruction applied to different contexts, and they
  disappear once you compare the contexts too. **128 need a meaning-level review**: the same instruction and context
  answered in different words (different wording ≠ disagreement). The maximum is a tie: *"why is the sky blue?"*
  (9 rows, the notebook's example) and *"what are the primary causes of inflation?"* (8 rows) each have 8 different
  responses. Review them before fine-tuning, and split train/eval by prompt group.

</details>

---

## 06 · From EDA to data contracts

[Open the notebook](../06_from_eda_to_data_contracts.ipynb) · [reference solution](solutions/06_solutions.py)

### 🧩 Challenge 1 — Token-budget and PII checks

> Add two check factories that return `CheckResult`s: `expect_token_budget(col, max_p95)` (estimate tokens as
> characters / 4, or with `tiktoken` if it is installed) and `expect_no_pii(col)` (regexes for e-mail addresses and
> phone numbers). Add them to the ticket contract: which batch fails which check?

<details><summary>💡 Hints</summary>

- A factory is a function that returns a *check function*. Copy the shape of `expect_range` and keep the keyword-only
  `severity=` argument.
- Derive `max_p95` from the reference batch plus some headroom (for example +25%) instead of guessing it.
- `try: import tiktoken` / `except ImportError:` lets the check fall back to the characters / 4 proxy. Report which
  counter it used in the check's message.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **The reference tickets average 4.06 characters per token** (tiktoken `o200k_base`), so the proxy of 4 is close.
  The budget is p95 ≤ 45 tokens (the reference p95 of 36, plus 25%).
- **Only next month fails `token_budget`:** its p95 is 67 tokens, because of the pasted footer.
- **`no_pii` fails every unredacted batch, including the trusted reference.** The training data already contained
  PII. After stripping the footer and redacting, next month passes both checks.
- **The regexes have precision 1.00 but recall 0.76:** names without an e-mail or phone number slip through, so add
  NER before training.

</details>

### 🧩 Challenge 2 — Bike Sharing: a 2011 contract meets 2012

> Derive a contract from the 2011 rows of the Bike Sharing dataset
> (`fetch_openml(name="Bike_Sharing_Demand", version=2)`) and validate the 2012 rows — which checks fail, and is that
> drift a bug or growth?

<details><summary>💡 Hints</summary>

- `contract_from_profile(df_2011, name="bike_hourly_2011")` does most of the work. Leave out `year`, the column you
  split on.
- If only the target fails, look at the *inputs*. Do they drift too? Then compare the shape of the demand: divide by
  each year's mean, or compare month by month.

</details>

<details><summary>🔎 What the reference solution finds</summary>

- **2011 passes its own 57-check contract. 2012 fails 2 checks, both on the target `count`:**
  - `range(count)`: 977 > 976;
  - `ks(count)`: KS 0.216.
- **The inputs are stable** (largest PSI 0.048). Mean demand rose by 63%, every one of the 12 months grew (×1.41 to
  ×2.53), and the shape of demand is unchanged (KS of count / yearly mean = 0.027). This is **business growth, not a
  bug**. Re-baseline the count checks, or monitor count / rolling mean, instead of blocking the data.
- **Bonus:** 22 hours of 2011 report humidity = 0, and the derived range starts at 0. Clean the reference *before*
  you derive a contract from it.

</details>

---

## 07 ☁️ · Scale it on Google Cloud: EDA in BigQuery

[Open the notebook](../07_scale_on_gcp_bigquery_eda.ipynb) · there is no reference script, because it would need a billed
project. Each challenge scans less than 1 GB. Reuse the notebook's ✈️ pre-flight cell (`client`, `LABELS`,
`dry_run_bytes()`) and finish with its 🧹 cleanup cell.

> [!NOTE]
> The SQL below is a **sketch** that shows the building blocks. Like notebook 07 itself, it has not been run in CI.
> Dry-run it first, and read the error message if BigQuery rejects it.

### 🧩 Challenge 1 — Notebook 06's contract, in SQL

> Write *one* parameterized query over the census table that returns a violation count per rule: `age` between
> `@min_age` and `@max_age`, `hours_per_week` at most `@max_hours`, the normalised `income_bracket` in an allowed set
> (`@allowed_labels`, an `ARRAY<STRING>` parameter), and the share of `"?"` placeholders per text column under a null
> budget. Dry-run it, run it under a 100 MB cap, and compare the counts with what notebook 06's `Contract` reports on
> the local Adult data.

<details><summary>💡 Hints</summary>

- One `COUNTIF(...)` per rule in a single `SELECT` scans the table once:

  ```sql
  SELECT
    COUNTIF(age NOT BETWEEN @min_age AND @max_age)                              AS age_out_of_range,
    COUNTIF(hours_per_week > @max_hours)                                        AS hours_too_high,
    COUNTIF(REGEXP_REPLACE(TRIM(income_bracket), r'\.$', '')
            NOT IN UNNEST(@allowed_labels))                                     AS label_not_allowed,
    SAFE_DIVIDE(COUNTIF(TRIM(workclass) = '?'), COUNT(*))                       AS workclass_placeholder_share
    -- … one placeholder share per text column, compared with @max_placeholder_share
  FROM `bigquery-public-data.ml_datasets.census_adult_income`
  ```

- Pass the values as parameters. Never paste them into the string. Use
  `bigquery.ScalarQueryParameter("min_age", "INT64", 17)` for scalars and
  `bigquery.ArrayQueryParameter("allowed_labels", "STRING", ["<=50K", ">50K"])` for the allowed set. Put both in
  `QueryJobConfig(query_parameters=[...], maximum_bytes_billed=100_000_000, labels=LABELS)`.
- `dry_run_bytes(sql, params)` from the pre-flight cell gives the scan size for free. Only the referenced columns are
  scanned.
- The BigQuery table is the UCI *training* file (32,561 rows), while OpenML's Adult copy merges the training and test
  files (48,842 rows). Compare **rates**, not raw counts.

</details>

### 🧩 Challenge 2 — PSI in the warehouse

> Using the cached `iowa` slice from Step 3 (before 🧹 Cleanup deletes it, or after re-running Step 3a), compute
> notebook 06's Population Stability Index of `sale_dollars` between the two periods entirely in SQL: decile edges from `APPROX_QUANTILES` on the reference period, the share of
> each period per bin, then Σ (p − q) · ln(p / q) with a small floor on empty bins. Does the PSI agree with the story
> `AI.KEY_DRIVERS` told, and with notebook 06's thresholds?

<details><summary>💡 Hints</summary>

- In a `%%bqsql` cell, `{iowa}` expands to the cached BigFrames slice, so you can query it like a table.
- Build the edges in two steps, because an aggregate cannot sit inside an `ARRAY` subquery of the same `SELECT`:

  ```sql
  WITH q AS (
    SELECT APPROX_QUANTILES(sale_dollars, 10) AS qs FROM {iowa} WHERE NOT is_last_12_months
  ),
  edges AS (  -- the 9 inner edges → open outer bins, exactly like notebook 06
    SELECT ARRAY(SELECT e FROM UNNEST(qs) AS e WITH OFFSET o WHERE o BETWEEN 1 AND 9 ORDER BY o) AS inner_edges FROM q
  )
  -- RANGE_BUCKET(sale_dollars, inner_edges) → bin 0…9; then the share of each period per bin
  ```

- Get each period's share per bin with `COUNTIF(period) / SUM(COUNTIF(period)) OVER ()` in a `GROUP BY bin` query.
  Floor both shares with `GREATEST(share, 1e-4)` before taking `LN`.
- Notebook 06's thresholds: PSI < 0.1 is stable, 0.1–0.25 is a moderate shift (investigate), and > 0.25 is a major
  shift (block, then retrain or re-baseline). `APPROX_QUANTILES` is approximate, so expect small differences from an
  exact pandas computation.

</details>

---

## 🎯 Mini-project — Ship a dataset with a contract

> **Pick a messy public tabular dataset and deliver three things:**
>
> 1. **An EDA report** that ends in a severity-ranked findings table (column · evidence · action).
> 2. **An executable data contract**, derived from a clean reference batch plus hand-written domain rules. It must
>    pass on the reference, pass on a healthy fresh batch, and block a realistically broken batch with a readable report.
> 3. **A one-page data card.**

**Time:** about 3–4 hours. **Format:** a notebook or a script, plus `eda_report.md` and `data_card.md`. Keep data
files out of the repository: cache them under `learning/.cache/`, as the notebooks do.

### Steps

1. **Choose and load.** Write down the source, the license and how you loaded the data, so that someone else can
   repeat it. If the data are large, use a seeded sample.
2. **Explore** with the folder's tools: the checklist (01), distributions and outliers (02), missingness (03),
   relationships and leakage (04), plus the text profiler (05) if your data have a free-text column. End with the
   findings table. For each finding, choose **one** action: *fix it in the pipeline*, *encode it in the contract* or
   *document it in the data card*.
3. **Repair** what is a bug (sentinels, quoted values, impossible values), and keep what is real (heavy tails, rare
   categories). Repair *before* you derive the contract, or the contract will bless the bug. Notebook 06's Bike
   Sharing challenge shows this happening: the humidity zeros were blessed.
4. **Write the contract.** Start from `contract_from_profile(reference)`, then add the domain rules that a profile
   cannot know, such as units, logical bounds and cross-column rules. Give it a name and a version.
5. **Prove that it works.** Show all three:
   - the reference passes;
   - a healthy fresh batch passes, which shows the contract does not raise false alarms;
   - a broken batch is blocked with a readable report, using `learnkit.expect_failure(ContractViolation, ...)`.

   Build the broken batch from a failure mode you met in this folder: a unit change, a sentinel, swapped columns, a
   new category, a null spike, an extract bug or real drift.
6. **Write the data card** (one page) with these sections: source, collection, composition (with numbers), intended
   use, out-of-scope use, known issues and biases, PII, license, and the contract that guards the data.

### Suggested datasets (all already cached for offline use)

| Dataset | How to load it | Why it is a good mini-project |
| :--- | :--- | :--- |
| Ames Housing, all 81 columns | `fetch_openml(data_id=42165, as_frame=True, parser="auto")` | A time column (`YrSold`) for reference vs fresh batches. Plenty of structural missingness, and cross-column rules |
| Adult census | `fetch_openml(name="adult", version=2, as_frame=True, parser="auto")` | Placeholders, sentinels (99,999 and 99), duplicates, and sensitive attributes for the data card |
| Dolly-15k (text) | `learnkit.download_path("text", "databricks-dolly-15k.jsonl")` | An LLM fine-tuning set: contract token-length budgets, allowed categories, duplicate and PII checks |
| Synthetic support tickets | `learnkit.data.make_support_tickets(n, seed=...)` | You control the defects (`pii_rate=`, `typo_rate=`), so you can test that your contract catches each one |
| ☁️ A BigQuery public table | notebook 07's tools | The same deliverables at warehouse scale, with dry runs and cost caps |

The reference solution uses **freMTPL2freq**. If you want an independent result, pick a different dataset. You can
also use your own data, but never commit confidential data or real PII.

### Rubric

Score each row from 1 to 4. A score of 15 or more out of 20 means the folder's skills are solid.

| Criterion | 🌱 1 · Getting started | 🌿 2 · Developing | 🌳 3 · Proficient | 🏆 4 · Exemplary |
| :--- | :--- | :--- | :--- | :--- |
| **EDA report** | `describe()` output and a few plots, with no conclusions | Several checklist findings, but no evidence or action attached | A severity-ranked findings table, each finding with a number and an action. Missingness and leakage are examined | Also explains *why* each problem happened (export bug vs real-world effect), reports slices and uncertainty, and links each finding to the contract rule or data-card line it produced |
| **Contract coverage** | A handful of asserts | Schema and ranges only | Schema, ranges, null budgets, uniqueness, allowed categories and drift. Every check produces a readable message | Adds domain and cross-column rules a profile cannot know. Severities (error/warn) are justified, and the contract is versioned |
| **Drift and failure demo** | No broken batch | A broken batch that fails, but the report is hard to read, or the reference is never checked | The reference passes, a healthy fresh batch passes, and a realistic broken batch fails with a readable report | Thresholds come from a measured noise floor (several healthy batches, or a `min_rows` argument). Shows a false-alarm case and a growth-vs-bug judgment |
| **Data card** | Missing, or a single paragraph | Source and description only | Every required section, filled with numbers from the run | Honest about limits: biases, proxies, PII residue, license caveats. Says who should *not* use the data, and why |
| **Reproducibility** | Only runs on the author's machine | Runs, but needs manual steps or is not seeded | One command runs it end to end, seeded and offline, with asserts on the key numbers | Fast in FAST_MODE (< 5 min on a CPU), prints no secrets or raw PII, and comes with a short README explaining how to rerun it on next month's data |

### Reference solution

[`solutions/mini_project_reference.py`](solutions/mini_project_reference.py) applies these steps to **freMTPL2freq**
(French motor-insurance policies, 678,013 rows).

<details><summary>🔎 What the reference solution finds</summary>

- **EDA report: 15 severity-ranked findings, 2 of them critical.**
  - `IDpol` encodes the file order. The file is sorted claims-first: its first 9,387 rows all have a claim, and 17.6%
    of the first `IDpol` decile has a claim against 1.9–4.8% in the others. `IDpol` is a key, never a feature, and
    nobody may split, sample or extract by it.
  - `Exposure` exceeds one year on 96 reference rows (max 2.01). In the full file, all 1,224 such rows sit in one
    block of rows, which points at a single source. The repair caps it at 1, as scikit-learn's Tweedie
    insurance-claims example does, and a domain rule enforces (0, 1].
  - The `warn` findings include a zero-inflated `ClaimNb` (95.1% zeros), 18.1% of policies with less than 0.1 year
    of exposure, 370 rows that repeat another row on every column except the key, DrivAge = 99 and VehAge 99/100 as
    likely "unknown" codes, an `IDpol` stored as float, and `VehGas` values wrapped in quotes. The file also has 22
    more rows than the OpenML description promises (678,013 vs 677,991).
- **Contract `fremtpl2freq_v1`: 59 checks**, 55 derived from the repaired reference plus 4 domain rules. The reference
  and a disjoint healthy sample pass (largest PSI 0.001, largest KS 0.006). The contract blocks three broken batches:
  - the reference with `repair()` skipped (range and rule checks on `Exposure`);
  - an `ORDER BY IDpol LIMIT 50,000` extract, where 23.4% of policies have a claim instead of 4.9% (PSI 0.331, KS
    0.186 on `ClaimNb`). A decile PSI would have missed it (PSI 0.000, because every decile of `ClaimNb` is 0), so the
    contract bins claim counts instead;
  - `Exposure` written in days (PSI 5.673, KS 0.753). The cap in `repair()` hid this unit bug from the range and rule
    checks by capping 99.5% of the rows: keep drift checks on repaired columns, and alert on repair volume.
- **Its honest limit:** a `LIMIT 100,000` extract slips through (KS 0.090, PSI 0.102). Tighter `ClaimNb` thresholds or
  a claim-share alert would close the gap.
- **Data card: 388 words, all 9 sections.** It reports that 91% of the reference rows are unique on five
  quasi-identifiers (Region, Density, DrivAge, VehBrand, VehAge), flags Region, Density and Area as geographic proxies
  that need a fairness review, and asks readers to check OpenML's CC0 label against the CASdatasets terms.
- Both documents are written to `learning/.cache/artifacts/01/mini_project/` (`eda_report.md` and `data_card.md`).

</details>
