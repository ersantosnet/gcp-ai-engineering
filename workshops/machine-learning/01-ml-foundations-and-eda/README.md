# 📐 Module 01: ML Foundations, Statistical Reasoning & Exploratory Data Analysis

Welcome to **Module 01** of the **Scikit-Learn Machine Learning & MLOps Workshop**! Before fitting complex gradient boosted trees or neural networks, production machine learning systems are won or lost at the problem-framing, statistical auditing, and data-splitting stages.

In this module, you will master how to translate business economics into custom Scikit-Learn objective functions, diagnose distributional pathology and multicollinearity, classify missingness mechanisms ($MCAR$, $MAR$, $MNAR$), isolate multivariate anomalies without data leakage, and construct leakage-free cross-validation schemes across imbalanced and grouped datasets.

---

## 🗺️ Module Architecture & Learning Flow

```mermaid
flowchart LR
    subgraph L1["01.1 Problem Framing & Baselines"]
        A1["Business KPI & Cost Matrix"] --> A2["make_scorer(greater_is_better)"]
        A2 --> A3["DummyClassifier / DummyRegressor"]
    end

    subgraph L2["01.2 Probability & Statistics"]
        B1["Empirical Sampling (scipy.stats)"] --> B2["Central Limit Theorem & Skewness"]
        B2 --> B3["Covariance Matrix & VIF"]
    end

    subgraph L3["01.3 Structured EDA & Missingness"]
        C1["Schema & Domain Sanity Checks"] --> C2["MCAR vs MAR vs MNAR Diagnostics"]
        C2 --> C3["Visual Data Storytelling"]
    end

    subgraph L4["01.4 Outliers & Leakage-Free Splits"]
        D1["StratifiedKFold & GroupKFold"] --> D2["Fit on Train Only"]
        D2 --> D3["IsolationForest & LocalOutlierFactor"]
    end

    L1 --> L2 --> L3 --> L4
```

---

## 📚 Lesson Catalog

| Lesson | Topic | Directory | Key Scikit-Learn & Statistical APIs |
| :---: | :--- | :--- | :--- |
| **01.1** | **Defining ML Problems, Cost Matrices & Baselines** | [`01_defining_ml_problems_and_crisp_dm`](./01_defining_ml_problems_and_crisp_dm/README.md) | `DummyClassifier`, `DummyRegressor`, `make_scorer`, `cross_validate`, asymmetric business cost matrices |
| **01.2** | **Probability Distributions, CLT, Skewness & VIF** | [`02_probability_distributions_and_statistics`](./02_probability_distributions_and_statistics/README.md) | `scipy.stats`, `EmpiricalCovariance`, `MinCovDet`, Central Limit Theorem, Variance Inflation Factor (VIF) |
| **01.3** | **Structured EDA & Missingness Diagnostics** | [`03_exploratory_data_analysis_and_missingness`](./03_exploratory_data_analysis_and_missingness/README.md) | Schema validation, Little's MCAR intuition, `MissingIndicator`, logistic MAR predictability tests, KDE/boxplot storytelling |
| **01.4** | **Multivariate Outlier Detection & Data Splitting** | [`04_outlier_detection_and_data_splitting`](./04_outlier_detection_and_data_splitting/README.md) | `IsolationForest`, `LocalOutlierFactor(novelty=True)`, `StratifiedKFold`, `GroupKFold`, `StratifiedGroupKFold` |

---

## 🎯 Key Engineering Takeaways

1. **Never Trust Raw Accuracy or $R^2$ in Isolation**: Always benchmark against `DummyClassifier` / `DummyRegressor` and align evaluation with dollar-denominated cost matrices via `make_scorer`.
2. **Audit Distributions & Collinearity First**: Heavy right-skewness ($\gamma_1 > 1$) distorts $L_2$-norm estimators, while high Variance Inflation Factors ($\text{VIF} > 5$) destabilize linear parameter variance.
3. **Missingness Is Often Signal, Not Just Noise**: Under $MAR$ and $MNAR$, whether a feature is missing carries predictive power; dropping rows introduces severe selection bias.
4. **Split Before You Touch the Data**: Outlier detectors, scalers, and imputers must be fit strictly on the training fold (`novelty=True` for `LocalOutlierFactor`) and respecting entity boundaries via `GroupKFold`.
