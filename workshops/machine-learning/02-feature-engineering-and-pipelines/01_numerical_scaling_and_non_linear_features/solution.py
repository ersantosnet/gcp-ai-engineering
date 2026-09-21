"""Lesson 02.1 Solution: Power Transformation & B-Spline Regression Pipeline."""
import numpy as np
from scipy import stats
from sklearn.linear_model import Ridge
from sklearn.model_selection import KFold, cross_val_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PowerTransformer, SplineTransformer


def build_nonlinear_spline_pipeline(n_knots: int = 6, degree: int = 3, alpha: float = 0.5) -> Pipeline:
    """Construct a Scikit-Learn Pipeline with PowerTransformer, SplineTransformer, and Ridge."""
    return Pipeline([
        ("power", PowerTransformer(method="yeo-johnson")),
        ("spline", SplineTransformer(n_knots=n_knots, degree=degree, include_bias=False)),
        ("ridge", Ridge(alpha=alpha)),
    ])


if __name__ == "__main__":
    rng = np.random.default_rng(42)
    X_raw = rng.exponential(scale=4.0, size=(800, 2))
    y_raw = np.sin(np.log1p(X_raw[:, 0]) * 2.0) + np.cos(np.log1p(X_raw[:, 1])) + rng.normal(0, 0.1, size=800)

    pipe = build_nonlinear_spline_pipeline(n_knots=7, degree=3, alpha=0.2)
    assert list(pipe.named_steps.keys()) == ["power", "spline", "ridge"]

    X_powered = pipe.named_steps["power"].fit_transform(X_raw)
    assert abs(stats.skew(X_powered[:, 0])) < 0.25

    kf = KFold(n_splits=5, shuffle=True, random_state=42)
    rmse_linear = -cross_val_score(Ridge(alpha=0.2), X_raw, y_raw, cv=kf, scoring="neg_root_mean_squared_error").mean()
    rmse_spline = -cross_val_score(pipe, X_raw, y_raw, cv=kf, scoring="neg_root_mean_squared_error").mean()
    print(f"Linear Ridge RMSE: {rmse_linear:.4f} | Power+Spline Ridge RMSE: {rmse_spline:.4f}")
    assert rmse_spline < rmse_linear * 0.45
    print("All Lesson 02.1 Solution assertions passed!")
