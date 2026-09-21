"""Lesson 01.2 Exercise: Vectorized VIF Calculation & Iterative Collinearity Pruning."""
import numpy as np
import pandas as pd


def calculate_vif_series(df: pd.DataFrame) -> pd.Series:
    """Return a pd.Series mapping each column name in `df` to its Variance Inflation Factor.

    Formula: VIF_j = diag(inv(R))_j, where R is the Pearson correlation matrix of `df`.
    """
    # TODO 1: Compute correlation matrix R and return pd.Series(np.diag(np.linalg.inv(R)), index=df.columns)
    raise NotImplementedError("Complete TODO 1 in calculate_vif_series")


def iterative_vif_pruning(df: pd.DataFrame, max_vif: float = 5.0) -> tuple[pd.DataFrame, list[str]]:
    """Iteratively drop the single feature with the highest VIF until all remaining features
    have VIF <= `max_vif`.

    Returns:
      (pruned_df, dropped_columns_in_order)
    """
    # TODO 2: Implement the iterative loop using calculate_vif_series
    raise NotImplementedError("Complete TODO 2 in iterative_vif_pruning")


if __name__ == "__main__":
    rng = np.random.default_rng(123)
    x1 = rng.normal(0, 1, size=500)
    x2 = 2.0 * x1 + rng.normal(0, 0.08, size=500)  # Extremely collinear with x1
    x3 = rng.normal(0, 1, size=500)
    x4 = -1.5 * x3 + rng.normal(0, 0.15, size=500)  # Collinear with x3
    x5 = rng.normal(0, 1, size=500)  # Independent

    test_df = pd.DataFrame({"x1": x1, "x2": x2, "x3": x3, "x4": x4, "x5": x5})
    initial_vifs = calculate_vif_series(test_df)
    print("Initial VIFs:\n", initial_vifs.round(2))
    assert initial_vifs["x1"] > 50.0 and initial_vifs["x2"] > 50.0
    assert np.isclose(initial_vifs["x5"], 1.0, atol=0.05)

    clean_df, dropped = iterative_vif_pruning(test_df, max_vif=5.0)
    final_vifs = calculate_vif_series(clean_df)
    print("Dropped columns:", dropped)
    print("Final VIFs:\n", final_vifs.round(2))
    assert len(dropped) == 2, f"Expected exactly 2 dropped features, got {dropped}"
    assert (final_vifs <= 5.0).all(), "All remaining features must have VIF <= 5.0!"
    print("All Lesson 01.2 Exercise assertions passed!")
