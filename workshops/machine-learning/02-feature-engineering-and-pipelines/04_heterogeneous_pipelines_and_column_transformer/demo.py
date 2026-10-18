"""Lesson 02.4 Demo: Heterogeneous ColumnTransformer DAGs with set_output(transform='pandas')."""
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer, make_column_selector
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, PowerTransformer, TargetEncoder


def create_heterogeneous_enterprise_df(n: int = 2000, random_state: int = 42) -> pd.DataFrame:
    """Create a mixed-type DataFrame with numeric, ordinal, low-card nominal, and high-card IDs."""
    rng = np.random.default_rng(random_state)
    annual_spend = rng.lognormal(mean=8.2, sigma=1.0, size=n)
    usage_hours = rng.exponential(scale=45.0, size=n)
    # Inject 10% MAR/MNAR missing values in numeric columns
    annual_spend[rng.choice(n, size=int(0.10 * n), replace=False)] = np.nan
    usage_hours[rng.choice(n, size=int(0.08 * n), replace=False)] = np.nan

    cloud_region = rng.choice(
        ["us-east1", "europe-west1", "asia-east1", "sa-east1", "me-central1"],
        size=n,
        p=[0.45, 0.30, 0.18, 0.05, 0.02],
    )
    support_sla = rng.choice(
        ["basic", "standard", "premier", "mission_critical"],
        size=n,
        p=[0.4, 0.35, 0.2, 0.05],
    )
    partner_id = [f"PARTNER_{i:03d}" for i in rng.integers(0, 120, size=n)]

    logit = (
        -1.5
        + 0.45 * (np.nan_to_num(np.log1p(annual_spend), nan=9.5) - 8.2)
        + 0.015 * np.nan_to_num(usage_hours, nan=10.0)
        + np.where(support_sla == "mission_critical", 1.1, 0.0)
    )
    expanded = rng.binomial(1, 1.0 / (1.0 + np.exp(-logit)))

    return pd.DataFrame(
        {
            "annual_spend": annual_spend,
            "usage_hours": usage_hours,
            "cloud_region": cloud_region,
            "support_sla": support_sla,
            "partner_id": partner_id,
            "expanded": expanded,
        }
    )


def build_heterogeneous_pipeline() -> Pipeline:
    """Build a multi-branch ColumnTransformer pipeline with Pandas DataFrame output preservation."""
    numeric_branch = Pipeline(
        [
            ("impute", IterativeImputer(max_iter=10, add_indicator=True, random_state=42)),
            ("power", PowerTransformer(method="yeo-johnson")),
        ]
    )

    low_card_nominal_branch = Pipeline(
        [
            ("impute", SimpleImputer(strategy="most_frequent")),
            (
                "ohe",
                OneHotEncoder(
                    handle_unknown="infrequent_if_exist",
                    min_frequency=60,
                    sparse_output=False,
                ),
            ),
        ]
    )

    ordinal_branch = Pipeline(
        [
            ("impute", SimpleImputer(strategy="constant", fill_value="basic")),
            (
                "ord",
                OrdinalEncoder(
                    categories=[["basic", "standard", "premier", "mission_critical"]],
                    handle_unknown="use_encoded_value",
                    unknown_value=-1,
                ),
            ),
        ]
    )

    high_card_branch = Pipeline(
        [
            ("te", TargetEncoder(cv=5, smooth="auto")),
        ]
    )

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_branch, make_column_selector(dtype_include=np.number)),
            ("nom", low_card_nominal_branch, ["cloud_region"]),
            ("ord", ordinal_branch, ["support_sla"]),
            ("high_card", high_card_branch, ["partner_id"]),
        ],
        remainder="drop",
    )

    full_pipe = Pipeline(
        [
            ("preprocessor", preprocessor),
            ("classifier", LogisticRegression(max_iter=500, random_state=42)),
        ]
    )
    full_pipe.set_output(transform="pandas")
    return full_pipe


def main() -> None:
    print("=" * 78)
    print("LESSON 02.4: HETEROGENEOUS PIPELINES, COLUMNTRANSFORMER & PANDAS OUTPUT")
    print("=" * 78)
    df = create_heterogeneous_enterprise_df()
    X = df.drop(columns=["expanded"])
    y = df["expanded"].to_numpy()

    # Split BEFORE fitting any preprocessor or pipeline (Zero Data Leakage)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, stratify=y, random_state=42
    )

    pipe = build_heterogeneous_pipeline()
    pipe.fit(X_train, y_train)
    X_transformed_df = pipe.named_steps["preprocessor"].transform(X_test)

    print(f"Input Train/Test Shapes:     {X_train.shape} / {X_test.shape}")
    print(f"Transformed DataFrame Type:  {type(X_transformed_df).__name__}")
    print(f"Transformed DataFrame Shape: {X_transformed_df.shape}")
    print("\nTransformed Held-Out Test DataFrame Columns & First 3 Rows:")
    print(X_transformed_df.iloc[:3].round(3).to_string())

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    cv_auc = cross_val_score(pipe, X_train, y_train, cv=cv, scoring="roc_auc")
    print(f"\n5-Fold Leakage-Free Pipeline ROC-AUC: {cv_auc.mean():.4f} (+/- {cv_auc.std():.4f})")

    # Theme P1 & P5 Grounding: Native Polars DataFrame Output (`set_output(transform="polars")`)
    print("\n--- PART 2: NATIVE POLARS DATAFRAME OUTPUT (`set_output(transform='polars')`) ---")
    polars_pre = pipe.named_steps["preprocessor"].set_output(transform="polars")
    X_polars_df = polars_pre.transform(X_test)
    print(
        f"    Polars Output Container Type : {type(X_polars_df).__module__}.{type(X_polars_df).__name__}"
    )
    print(
        f"    Polars Output Shape & Schema : {X_polars_df.shape} | Columns={X_polars_df.columns[:4]}..."
    )
    # Reset back to pandas for downstream compatibility
    pipe.set_output(transform="pandas")


if __name__ == "__main__":
    main()
