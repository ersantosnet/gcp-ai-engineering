# 01 · Exploratory Data Analysis

> **Core question:** *What is really in this data — and can I trust it enough to train on it, evaluate with it, or put it in front of an LLM?*

**Status:** ✅ Complete — 7 notebooks (three ⚡ express, one ☁️) · last verified 2026-10-18 · [roadmap §5](../roadmap.md#folder-01-exploratory-data-analysis)

## The idea in 60 seconds

Every model, dashboard and LLM application is only as good as the data behind it, and data fail *quietly*. A price
column switches from dollars to cents halfway through the year. "Unknown" gets stored as `-999`. The column that
predicts the label perfectly turns out to have been recorded *after* the outcome. Half of a fine-tuning set is
near-duplicates, and the benchmark's test questions are hiding in the training data. None of these raise an error.

Exploratory data analysis (EDA) is the habit of **interviewing a dataset before you trust it**. You look at its shape,
its gaps, its extremes, how its columns move together and how it changes over time. In this folder you turn that habit
into code:

- a checklist that produces ranked *findings*;
- from-scratch statistics, each verified against the library;
- a **data contract** that blocks a bad batch before a training job ever sees it;
- a **data card** that tells the next person what the data can and cannot be used for.

## Concept map

```mermaid
flowchart LR
    A["01 ⚡ First look: a 12-point EDA checklist"] --> B["02 Distributions, outliers, transforms"]
    A --> C["03 ⚡ Missingness: MCAR, MAR, MNAR"]
    B --> D["04 Relationships and leakage"]
    C --> D
    A --> E["05 ⚡ Text and LLM datasets"]
    D --> F["06 Findings become data contracts"]
    E --> F
    F --> G["07 ☁️ The same checks in BigQuery"]
    F --> H["🎯 Mini-project: dataset, contract, data card"]
```

## Why an AI engineer cares

1. **Offline wins that vanish in production.**
   - In notebook 04, Titanic's `boat` and `body` columns lift the test ROC-AUC to **0.993**, against **0.853**
     without them. Both were recorded after the outcome.
   - In notebook 03, imputing a feature *with the target* adds **+0.086 R²** offline. The same model scores **0.673**
     at serving time, when the target is unknown.
   - In notebook 04's support-ticket model, two fields written after the ticket was opened lift the offline ROC-AUC
     from 0.697 to **0.962**. At serving time, before those fields exist, the same model scores **0.627**, worse than
     the honest model. Routers, rankers and guardrail classifiers trained on logs fail in exactly this way.
2. **Evaluation sets and training corpora that mislead.**
   - In notebook 05, leaking 25% of a text-classification test set into the training data lifts a 1-NN classifier's
     accuracy by **+9.9 points** (paired 95% CI +8.55 to +11.3). A same-size control arm splits the gain: **+8.5
     points** (CI +6.9 to +10) are the leak itself and +1.4 (CI +0.6 to +2.3) are ordinary extra data. A 13-gram
     overlap scan finds 97.9% of the leaked posts, and it also reveals that 7.1% of the official 20 Newsgroups test
     split already overlaps the training split.
   - The median raw HTML page costs **10.6×** the tokens of the text it contains (9.1× over all pages); extracting the
     text brings it back to 1.00×. At an illustrative \$0.10 per million tokens, a million pages cost \$118 raw
     against \$13 cleaned.
   - Data teams take this seriously: FineWeb filtered roughly 36T tokens of Common Crawl text down to 15T, and its
     educational subset matched other open datasets with about 10× fewer tokens.
3. **Pipelines that drift silently.**
   - In notebook 06, next month's support-ticket export passes every schema and type check but fails **11 of 54**
     contract checks. The batch has duplicated ticket IDs, 11.6% missing customer IDs, a new channel and a new
     product, negative durations and much longer texts. The contract blocks it before the retraining job reads it.
   - At warehouse scale, a "just a peek" `LIMIT 10` query can bill the whole table. Notebook 07 stops it with a dry
     run and a byte cap.

## Notebooks

| # | Notebook | What you build | ⏱️ Time | FAST_MODE CPU run | Prerequisites |
| :---: | :--- | :--- | :---: | :---: | :--- |
| 1 ⚡ | [`01_first_look_and_eda_checklist.ipynb`](01_first_look_and_eda_checklist.ipynb) | A 12-point `eda_checklist(df)` that returns severity-ranked findings, verified against pandas, SciPy, scikit-learn and skrub. You run it on Ames, Titanic and Adult, then catch a `-999` sentinel, a unit change and swapped columns that `describe()` walks past | 60 min | ≈ 20 s | Python and basic pandas |
| 2 | [`02_distributions_outliers_and_transformations.ipynb`](02_distributions_outliers_and_transformations.ipynb) | Read a distribution three ways (Freedman–Diaconis histogram, ECDF, QQ-plot) and flag outliers with rules that cannot be masked. Build Box-Cox, Yeo-Johnson and quantile transforms from scratch and verify them against scikit-learn. Then watch a 1% unit bug wreck `StandardScaler` + kNN, and repair it | 60 min | ≈ 20 s | Concepts from 01 |
| 3 ⚡ | [`03_missingness_and_data_quality.ipynb`](03_missingness_and_data_quality.ipynb) | Simulate MCAR, MAR and MNAR, diagnose them with a missingness map, decile rates, SMD and mask AUC, and build mean/median, nan-Euclidean kNN and regression imputation from scratch (verified against `SimpleImputer`, `KNNImputer`, `MissingIndicator` and `IterativeImputer`). Then catch the impute-with-the-target leak: +0.086 R² offline, 0.673 at serving | 60 min | ≈ 1 min | Concepts from 01; a first look at `Pipeline` |
| 4 | [`04_relationships_correlation_and_leakage.ipynb`](04_relationships_correlation_and_leakage.ipynb) | Build Pearson, Spearman, binned and KSG mutual information and Cramér's V from scratch, and meet Simpson's paradox. Catch target leakage (Titanic `boat`/`body`: test AUC 0.853 → 0.993), time leakage (Bike Sharing, `TimeSeriesSplit`) and two late support-ticket fields that no single-feature scan fully catches | 75 min | ≈ 70 s | Concepts from 01, 02 and 03 |
| 5 ⚡ | [`05_eda_for_text_and_llm_datasets.ipynb`](05_eda_for_text_and_llm_datasets.ipynb) | Profile text and LLM datasets from scratch: token budgets with tiktoken, Zipf's and Heaps' laws, character-n-gram language ID, MinHash + LSH near-duplicates, regex + Luhn PII scans and FineWeb-style quality filters. Then measure how a contaminated eval set inflates a benchmark score (+9.9 points, 8.5 of them from the leak itself) and how HTML boilerplate inflates a token bill (10.6× for the median page) | 75 min | ≈ 100 s | Concepts from 01 |
| 6 | [`06_from_eda_to_data_contracts.ipynb`](06_from_eda_to_data_contracts.ipynb) | Build PSI and the KS statistic from scratch, plus a small data-contract library. Derive a contract from a reference batch, block a drifted support-ticket batch with a readable report, cross-check with pandera, and write a data card | 60 min | ≈ 20 s | Concepts from 02, 03 and 05 |
| 7 ☁️ | [`07_scale_on_gcp_bigquery_eda.ipynb`](07_scale_on_gcp_bigquery_eda.ipynb) | Run the checklist inside BigQuery with BigQuery DataFrames and `%%bqsql`. Profile a table with `ML.DESCRIBE_DATA`, explain a metric change with `AI.KEY_DRIVERS`, label free text with `AI.CLASSIFY` / `AI.GENERATE`, and stop a cost explosion with dry runs, `maximum_bytes_billed`, column pruning and sampling | 45 min | not run in CI (needs a billed project) | Concepts from 01 and 06; a Google Cloud project with billing |

⚡ marks the express path: three notebooks that tell the folder's story in about 45% of the time, each runnable on
its own. ☁️ marks the optional Google Cloud notebook, which needs a billing-enabled sandbox project; its pre-flight
cell prints a cost estimate before anything is billed.

**🎯 Mini-project — ship a dataset with a contract.** Pick a messy public dataset and deliver an EDA report, an
executable data contract and a one-page data card. The brief, the rubric and every 🧩 challenge with hints are in
[`challenges/README.md`](challenges/README.md).

## How to run

```bash
cd learning
uv sync --group eda                                          # notebooks 01–04 and 06
uv sync --group eda --group tokenization --group embeddings  # notebook 05 (tiktoken, datasketch)
uv sync --group gcp                                          # notebook 07 ☁️ (also needs learning/.env, see .env.example)
# or simply: uv sync --all-groups
uv run --group dev jupyter lab --ip 127.0.0.1 --port 8888 --no-browser   # open http://localhost:8888
```

`FAST_MODE=1` (the default) keeps every notebook to about a minute or less on a CPU. `FAST_MODE=0` runs the full
experiments: bigger sweeps and more seeds, with the same conclusions. All datasets come from the local cache under
`learning/.cache/`, and no notebook except ☁️ 07 needs the network.

To run the folder's checks yourself (every notebook carries its own assertions):

```bash
FAST_MODE=1 uv run --all-groups pytest --nbmake -n 2 --ignore-glob="*scale_on_gcp*" 01-exploratory-data-analysis
for f in 01-exploratory-data-analysis/challenges/solutions/*.py; do uv run python "$f" || echo "FAIL $f"; done
```

## Glossary

| Term | Meaning | Notebook |
| :--- | :--- | :---: |
| Adversarial validation | Train a classifier to tell two sets of rows apart (train vs test, 2011 vs 2012). An AUC near 0.5 means they look alike. Group the folds by the unit that leaks: in 04's 🧩 challenge, shuffled folds score 0.827 because they recognize days, while folds grouped by day score 0.545 | 04 |
| Breakdown point | The share of arbitrarily bad values a statistic can absorb before it can be dragged anywhere: 0% for the mean and the standard deviation, 50% for the median and the MAD | 02 |
| Benchmark contamination | Evaluation items that also appear, verbatim or nearly so, in the training data. The score then measures memory, not skill | 05 |
| Column pruning | Reading only the columns you need. On-demand BigQuery bills the columns a query scans, and `LIMIT` does not reduce that | 07 |
| Confounder · mediator · lurking variable | A *lurking variable* is left out of a comparison yet can create, hide or reverse a trend. A *confounder* drives both the "cause" and the outcome: in 04's router example, the ticket tier decides which router gets the traffic and how often it succeeds. A *mediator* sits on the path between them, like the department each Berkeley applicant chose (gender → department choice → admission) | 04 |
| Cramér's V | Association between two categorical columns, from 0 (independent) to 1 (one determines the other). It is built on the χ² statistic | 04 |
| Data card | A short document that ships with a dataset: source, collection, composition, intended and out-of-scope uses, known biases, PII and license | 06 |
| Data contract | Executable checks a batch must pass before anyone uses it: schema, ranges, null budgets, uniqueness, allowed values and drift. A unit test for data | 06 |
| Drift | A change in a column's distribution between a reference batch and a new batch. It can be a bug or a real-world change, and you must decide which | 06 |
| Dry run · `maximum_bytes_billed` | A dry run tells you for free how many bytes a BigQuery query would scan. A byte cap makes any query above it fail instead of billing | 07 |
| ECDF | Empirical cumulative distribution function: for each value x, the share of observations ≤ x. Unlike a histogram, it has no bins to choose | 02, 06 |
| EDA checklist · finding · severity | A fixed list of checks. Each check produces findings (check, column, severity, detail) ranked `critical` (fix before training), `warn` (decide) or `info` (note) | 01 |
| Identifier column | A column with a (nearly) unique value per row, such as an ID or a name. Never use it as a feature, and drop it before you look for duplicate rows | 01 |
| KS statistic | The largest vertical gap between two ECDFs, from 0 to 1. It is an effect size; its p-value is not | 06 |
| Leakage (target) | A feature that encodes the outcome, typically because it was recorded after the outcome (Titanic's `boat` and `body`) or after the moment of prediction (the support tickets' `resolution_minutes`). Only a prediction-time availability audit catches every case | 01, 04 |
| Leakage (time) | Validating on rows that are older than, or interleaved with, the training rows when the task is to predict the future | 04 |
| MAD · robust z-score | Median absolute deviation, scaled by 1.4826 to match σ on normal data. The robust z-score is (x − median) / scaled MAD; flag values above 3.5 | 02, 05 |
| Mask AUC | How well the observed columns predict *whether* a value is missing. 0.5 rules out MAR on those columns, but it can never rule out MNAR | 03 |
| Masking | Many outliers inflate the mean and the standard deviation so much that none of them gets a large z-score | 02 |
| MCAR · MAR · MNAR | Missing completely at random · missing at random given the observed columns · missing not at random (missingness depends on the hidden value itself) | 03 |
| MinHash · LSH | MinHash sketches estimate the Jaccard similarity of documents' n-gram sets. Banding (locality-sensitive hashing) finds near-duplicate candidates without comparing every pair. FineWeb uses 5-grams and 112 hashes in 14 bands × 8 | 05 |
| Missing indicator | An extra 0/1 column that marks where a value was imputed, so the model can use "was missing" as a signal | 03 |
| Multiple imputation · Rubin's rule | Impute m times, analyze each completed table, then pool: total variance = within + (1 + 1/m) × between | 03 |
| Mutual information | How much knowing one variable reduces the uncertainty about another, in nats (1 nat ≈ 1.44 bits). It is zero only under independence, so it also catches nonlinear dependence | 04 |
| Pearson r · Spearman ρ | Linear correlation · the correlation of ranks, which captures any monotonic relationship | 04 |
| PII | Personally identifiable information: e-mail addresses, phone numbers, card numbers, names. Mask it in outputs and remove it from training data | 01, 05, 06 |
| PSI | Population Stability Index, Σ (q − p) · ln(q / p) over the bins of a reference distribution p and a new distribution q. Below 0.1 is stable, 0.1–0.25 is a moderate shift, above 0.25 is a major shift | 06 |
| Sentinel value | A special number that means "missing" or "capped", such as `-999`, 99,999 or 99 hours | 01 |
| Simpson's paradox | A trend that holds inside every subgroup reverses when the groups are pooled, because a lurking variable (Berkeley: which department each applicant chose) is distributed differently across the groups | 04 |
| Skewness | The asymmetry of a distribution. A long right tail gives a positive skew | 01, 02 |
| Tokens | The sub-word units an LLM reads and bills you for. English text averages roughly 4 characters per token (4.06 on the support tickets with `o200k_base`) | 05, 06 |
| Train/serve skew | A feature computed one way at training time and another way at serving time, for example imputed with the target offline | 03 |
| Transforms: log, Box-Cox, Yeo-Johnson, quantile | Ways to reshape a skewed variable. Box-Cox needs positive values, Yeo-Johnson does not, and the quantile transform forces any shape (and erases gaps) | 02 |
| Tukey fences | Q1 − k·IQR and Q3 + k·IQR, with k = 1.5 for "outside" and k = 3 for "far out" | 01, 02 |
| Winsorizing | Clipping each column to percentiles learned on the training rows | 02 |
| Zipf's law · Heaps' law | A word's frequency falls roughly as 1 / rank^s · the vocabulary grows roughly as n^β with corpus size n | 05 |

## Common misconceptions

- ❌ "`df.describe()` shows me what is wrong" → ✅ three silent corruptions pass `describe()`: a `-999` sentinel, a
  unit change and swapped columns. The checklist, with domain rules, catches all three (01).
- ❌ "Skewness ≈ 0 means normal" → ✅ after Box-Cox, a bimodal sample has a skew of −0.007 and is still clearly not
  normal: its QQ correlation is only 0.833 (02).
- ❌ "z-scores catch outliers" → ✅ because of masking, z-score recall falls to 0.20 at 15% contamination, while the
  MAD rule stays at 0.99 (02).
- ❌ "`RobustScaler` removes outliers" → ✅ it only rescales them: the maximum of `AveOccup` is still 1,455 after
  scaling (02).
- ❌ "Imputation is neutral" → ✅ under MNAR, mean imputation keeps the −14.4% bias of the observed mean (03).
- ❌ "A mask AUC of 0.5 proves MCAR" → ✅ an MNAR mechanism can show an AUC of 0.505 while biasing the mean by 0.26
  standard deviations (03).
- ❌ "Correlation ≈ 0 means unrelated" → ✅ y = x² has Pearson r ≈ 0 but a mutual information of 1.021 nats (04).
- ❌ "The most predictive column is the best feature" → ✅ `boat` alone reaches an AUC of 0.971, and it is pure
  leakage (04).
- ❌ "Text is about 4 characters per token" → ✅ on 20 Newsgroups, the chars/4 rule under-counts the `cl100k_base`
  token bill by 11.0% (3.45 M estimated vs 3.87 M real). 25 posts with binary attachments cost 2.62× their estimate,
  and the same sentences cost 2.20× the English tokens in Russian (05).
- ❌ "A significant p-value means meaningful drift" → ✅ p = 1.3 × 10⁻⁸⁵ with a PSI of only 0.018. With enough rows,
  every difference is significant, so gate on effect sizes (06).
- ❌ "`LIMIT 10` makes a BigQuery query cheap" → ✅ on-demand pricing bills the columns scanned. The notebook's dry
  runs assert that `LIMIT` scans at least 99% of the bytes of `SELECT *` (07 ☁️).

## Data and model licenses

| Asset | Used in | Source | License |
| :--- | :--- | :--- | :--- |
| Ames Housing (OpenML 42165) | 01 | De Cock (2011), *Journal of Statistics Education* | Free for education (OpenML lists none) |
| Titanic (`learnkit.data.load_titanic`) | 01, 04 | Vanderbilt Biostatistics (F. Harrell), via OpenML | Public (OpenML) |
| Adult census (OpenML `adult` v2) | 01, 04 🧩, 🎯 | UCI Machine Learning Repository (Becker & Kohavi, 1996) | CC BY 4.0 (OpenML: Public) |
| California Housing | 02, 03 | StatLib (Pace & Barry, 1997), via scikit-learn | Public |
| Bike Sharing (OpenML `Bike_Sharing_Demand` v2) | 04, 06 🧩 | UCI (Fanaee-T & Gama, 2013) | CC BY 4.0 (OpenML: Public) |
| UC Berkeley 1973 admissions (6 departments) | 04 | Counts published in Bickel, Hammel & O'Connell (1975), *Science*, typed into the notebook | Published aggregate statistics |
| 20 Newsgroups | 05 | Ken Lang, distributed by scikit-learn | No explicit license; research and education use |
| Dolly-15k | 05 | Databricks (`databricks/databricks-dolly-15k`) | CC BY-SA 3.0 |
| freMTPL2freq (OpenML 41214) | 01 🧩, 🎯 | CASdatasets (French motor third-party liability) | OpenML: CC0. Check the CASdatasets terms before redistributing |
| Synthetic tickets, PII samples, web corpus (`learnkit.data`) | 01, 03, 04, 05, 06 | Generated by this repository (seeded) | Same as this repository |
| tiktoken encodings (`cl100k_base`, `o200k_base`) | 05, 06 🧩 | OpenAI `tiktoken` | MIT |
| BigQuery public datasets | 07 ☁️ | Google Cloud Public Datasets: `ml_datasets.census_adult_income` (UCI Adult), `iowa_liquor_sales.sales`, `bbc_news.fulltext`, `stackoverflow.posts_questions` | Adult: CC BY 4.0 · Iowa Liquor Sales: CC BY 4.0 (State of Iowa) · BBC News (Greene & Cunningham, 2006): non-commercial research only, article copyright BBC · Stack Overflow: CC BY-SA |

No model weights are used in this folder. 🧩 = a challenge; 🎯 = the mini-project.

## Official Documentation Links

| Topic | Official documentation | Notebook |
| :--- | :--- | :---: |
| Loading data and missing values in pandas | [Working with missing data](https://pandas.pydata.org/docs/user_guide/missing_data.html) · [`DataFrame.duplicated`](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.duplicated.html) · [`read_csv`](https://pandas.pydata.org/docs/reference/api/pandas.read_csv.html) | 01, 03 |
| Automatic table profiling | [skrub `TableReport`](https://skrub-data.org/stable/reference/generated/skrub.TableReport.html) | 01 |
| Public teaching datasets | [`fetch_openml`](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.fetch_openml.html) · [`fetch_20newsgroups`](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.fetch_20newsgroups.html) | 01, 05 |
| Scaling and transforms | [Preprocessing data (User Guide)](https://scikit-learn.org/stable/modules/preprocessing.html) · [`PowerTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.PowerTransformer.html) · [`QuantileTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.QuantileTransformer.html) · [`RobustScaler`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.RobustScaler.html) · [`FunctionTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.FunctionTransformer.html) | 02 |
| Scikit-learn examples behind notebook 02 | [Compare the effect of different scalers on data with outliers](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_all_scaling.html) · [Map data to a normal distribution](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_map_data_to_normal.html) | 02 |
| Distribution and robust statistics in SciPy | [`boxcox`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.boxcox.html) · [`yeojohnson`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.yeojohnson.html) · [`probplot`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.probplot.html) · [`ecdf`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ecdf.html) · [`median_abs_deviation`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.median_abs_deviation.html) · [`skew`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.skew.html) | 01, 02 |
| Imputation | [Imputation of missing values (User Guide)](https://scikit-learn.org/stable/modules/impute.html) · [`SimpleImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.SimpleImputer.html) · [`KNNImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.KNNImputer.html) · [`IterativeImputer`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.IterativeImputer.html) · [`MissingIndicator`](https://scikit-learn.org/stable/modules/generated/sklearn.impute.MissingIndicator.html) · [Imputing missing values before building an estimator](https://scikit-learn.org/stable/auto_examples/impute/plot_missing_values.html) | 03 |
| Data leakage | [Common pitfalls and recommended practices](https://scikit-learn.org/stable/common_pitfalls.html) · [`TargetEncoder`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.TargetEncoder.html) | 01, 03, 04 |
| Dependence measures | [`mutual_info_regression`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.mutual_info_regression.html) · [`mutual_info_classif`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_selection.mutual_info_classif.html) · [Comparison of F-test and mutual information](https://scikit-learn.org/stable/auto_examples/feature_selection/plot_f_test_vs_mi.html) · [`spearmanr`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html) · [`contingency.association`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.contingency.association.html) | 04 |
| Time-ordered validation | [Cross-validation of time series data](https://scikit-learn.org/stable/modules/cross_validation.html#time-series-split) · [`TimeSeriesSplit`](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) | 04 |
| Tokens, n-grams and near-duplicates | [tiktoken](https://github.com/openai/tiktoken) · [`CountVectorizer`](https://scikit-learn.org/stable/modules/generated/sklearn.feature_extraction.text.CountVectorizer.html) · [datasketch MinHash](https://ekzhu.com/datasketch/minhash.html) · [datasketch MinHash LSH](https://ekzhu.com/datasketch/lsh.html) · [Dolly-15k dataset card](https://huggingface.co/datasets/databricks/databricks-dolly-15k) | 05 |
| Drift statistics and contracts | [`ks_2samp`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.ks_2samp.html) · [pandera DataFrame schemas](https://pandera.readthedocs.io/en/stable/dataframe_schemas.html) · [pandera checks](https://pandera.readthedocs.io/en/stable/checks.html) · [pandera lazy validation](https://pandera.readthedocs.io/en/stable/lazy_validation.html) | 06 |
| EDA in BigQuery | [BigQuery DataFrames](https://docs.cloud.google.com/bigquery/docs/bigquery-dataframes-introduction) · [`ML.DESCRIBE_DATA`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-describe-data) · [Data insights](https://docs.cloud.google.com/bigquery/docs/data-insights) · [Data canvas](https://docs.cloud.google.com/bigquery/docs/data-canvas) · [Data profile scans](https://docs.cloud.google.com/bigquery/docs/data-profile-scan) | 07 |
| "What changed?" and AI functions in SQL | [Contribution analysis](https://docs.cloud.google.com/bigquery/docs/contribution-analysis) · [`AI.KEY_DRIVERS`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-key-drivers) · [`AI.CLASSIFY`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-classify) · [`AI.GENERATE`](https://docs.cloud.google.com/bigquery/docs/reference/standard-sql/bigqueryml-syntax-ai-generate) · [Generative AI overview](https://docs.cloud.google.com/bigquery/docs/generative-ai-overview) | 07 |
| Cost control and safe queries | [Cost best practices](https://docs.cloud.google.com/bigquery/docs/best-practices-costs) · [Controlling costs](https://docs.cloud.google.com/bigquery/docs/controlling-costs) · [Table sampling](https://docs.cloud.google.com/bigquery/docs/table-sampling) · [Parameterized queries](https://docs.cloud.google.com/bigquery/docs/parameterized-queries) · [Labels](https://docs.cloud.google.com/bigquery/docs/labels-intro) · [Pricing](https://cloud.google.com/bigquery/pricing) | 07 |

## Grounding

| Tier | Source | What it grounds |
| :--- | :--- | :--- |
| Tier 1 | NotebookLM `Scikit-Learn: Preprocessing, Pipelines & Metrics` (`cfcd4add-daa0-4799-a6bb-4d71b6f521bc`) | Scikit-learn's EDA utilities. The constructor parameters of `PowerTransformer`, `QuantileTransformer`, `RobustScaler` and `FunctionTransformer`. The doc examples *Compare the effect of different scalers on data with outliers* and *Map data to a normal distribution* (02). The parameters of `SimpleImputer`, `KNNImputer`, `IterativeImputer` and `MissingIndicator`, the example *Imputing missing values before building an estimator*, and imputing inside a `Pipeline` to avoid leakage (03) |
| Tier 1 | NotebookLM `Scikit-Learn: Supervised Learning & Examples` (`e0e1812b-a97e-4234-840a-c25fd8a04028`) | Mutual-information estimators vs F-tests, and `TimeSeriesSplit` (04). The answer cited no sources and described the *Comparison of F-test and mutual information* example incorrectly, so notebook 04 verified every fact against scikit-learn 1.9.1 and the official example page (Tier 2) |
| Tier 1 | NotebookLM `BigQuery Docs — P1: AI, BQML, Vector Search & BigFrames` (`12841aa1-4b61-4955-9146-ed32fafadf02`) | BigQuery DataFrames for EDA. The `ML.DESCRIBE_DATA` signature (its output column list was wrong: the reference page gives `top_values`). The `AI.KEY_DRIVERS` arguments (`metric_col`, `dimension_cols`, `interest_label_col`, `min_apriori_support`, `enable_pruning`). `AI.CLASSIFY` / `AI.GENERATE`, data insights and data canvas (07) |
| Tier 1 | NotebookLM `Building LLMs` (`ac67d8d6-58c1-4a3c-b4f9-44d2281de43c`) | The FineWeb pipeline: MinHash with 5-grams and 112 hashes in 14 bands × 8, per-crawl deduplication, the Gopher, C4 and FineWeb quality filters, and GneissWeb's tokens-per-character filter. n-gram decontamination (05). The 36T → 15T token figure and the FineWeb-Edu result (this README) |
| Tier 1 | NotebookLM `Google ADK + AI Engineering` (`d62a5c59-f34a-41f2-b678-0a98c6c50a5f`) | Data-quality dimensions for fine-tuning, RAG and evaluation data. Detecting contamination. What to monitor for drift. Data cards and datasheets, after Chip Huyen's *AI Engineering* (03, 05, 06) |
| Tier 2 | Official documentation (table above) and the installed libraries | Every API call in notebooks 01–06 was run against the installed versions: scikit-learn 1.9.1, pandas 3.0.6, SciPy 1.18, skrub 0.11, pandera 0.34.1, datasketch 2.0 and tiktoken 0.14. Notebook 07's calls were checked against the installed bigframes 2.51.0 and google-cloud-bigquery source and the BigQuery reference pages; they run for real only in a billed project. Every from-scratch method has a parity check against its library twin. Dataset licenses come from OpenML metadata and the publishers' pages. Papers are linked in each notebook's 📚 Go deeper section |
| Tier 3 | Pre-training memory | Pedagogy, analogies, glue code and the design of the synthetic break-it scenarios. Every number quoted in the notebooks is computed by the notebook, not recalled |

The Phase 1 notebooks `Scikit-Learn: Core & User Guides` (`ab0f0742-b5e2-4615-840a-3abea3d77ff7`) and `Scikit-Learn:
Release Notes, Dev & Applications` (`9aaa2c80-cb83-4671-a340-343b4898c25a`) ground Folder 02; this folder's facts did
not depend on them. Notebook 07 has been linted but not yet executed. Its BigQuery behaviour will be verified against
a live project in Phase 6.

## Go deeper in this repository

- [`../02-supervised-learning/`](../02-supervised-learning/) — the next folder. Models trained on the data you now
  know how to check, with leakage-free pipelines and honest evaluation.
- [`workshops/machine-learning/` · module 01](../../workshops/machine-learning/01-ml-foundations-and-eda/) — more
  scikit-learn EDA and ML-foundations exercises.
- [`demos/da-unstructured-insights/`](../../demos/da-unstructured-insights/) — unstructured customer-sentiment analysis
  with BigQuery AI (`AI.GENERATE`, `VECTOR_SEARCH`) and Streamlit, the production version of notebook 07's free-text
  exploration.
- [`workshops/bigquery-ai-ml-bigframes/`](../../workshops/bigquery-ai-ml-bigframes/) — a full workshop on BigQuery AI,
  BigQuery ML and BigFrames.
