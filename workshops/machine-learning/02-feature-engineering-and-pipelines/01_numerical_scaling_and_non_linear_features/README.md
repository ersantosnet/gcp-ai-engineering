# 📏 Lesson 02.1: Numerical Scaling, Power Transforms & Non-Linear B-Splines

## 1. Theoretical Foundations: Feature Geometry & Non-Linear Basis Expansion

Gradient-based estimators (`LogisticRegression`, `Ridge`, `MLPClassifier`), distance-based models (`KNeighborsClassifier`, `SVC`), and principal component projections (`PCA`) are **not scale-invariant**. If feature $X_1$ is measured in milliseconds ($[0, 10^5]$) and $X_2$ is a utilization ratio ($[0, 1]$), Euclidean distances and $L_2$ regularization penalties $\lambda \|\mathbf{w}\|_2^2$ are completely dominated by $X_1$.

```mermaid
flowchart TD
    RAW["Raw Numerical Feature X_j"] --> DIST{"Inspect Distribution<br/>& Skewness (γ₁)"}
    DIST -->|"Gaussian, No Outliers"| STD["StandardScaler<br/>(x - μ) / σ"]
    DIST -->|"Outliers Present"| ROB["RobustScaler<br/>(x - Q₅₀) / (Q₇₅ - Q₂₅)"]
    DIST -->|"Heavy Skew (abs(γ₁) > 1)"| POW["PowerTransformer (Yeo-Johnson)<br/>or QuantileTransformer"]
    STD & ROB & POW --> NONLIN{"Requires Smooth<br/>Non-Linearity?"}
    NONLIN -->|"Avoid High-Degree Polynomials!"| SPLINE["SplineTransformer(n_knots=6, degree=3)<br/>Piecewise Cubic B-Splines"]
    NONLIN -->|"Cross-Product Interactions"| POLY["PolynomialFeatures(degree=2, interaction_only=True)"]
```

### Parametric & Non-Parametric Gaussianization
1. **`StandardScaler`**: Centers via sample mean $\mu$ and scales via sample standard deviation $\sigma$. Highly sensitive to outliers.
2. **`RobustScaler`**: Uses median $Q_{50}$ and interquartile range $\text{IQR} = Q_{75} - Q_{25}$, resisting extreme tail contamination.
3. **`PowerTransformer(method='yeo-johnson')`**: Learns an optimal monotonic power parameter $\lambda_j$ via Maximum Likelihood Estimation to stabilize variance and minimize skewness across both positive and negative values:
   $$\psi(\lambda, x) = \begin{cases} \frac{(x+1)^\lambda - 1}{\lambda} & x \ge 0, \lambda \ne 0 \\ \ln(x+1) & x \ge 0, \lambda = 0 \\ -\frac{(-x+1)^{2-\lambda} - 1}{2-\lambda} & x < 0, \lambda \ne 2 \\ -\ln(-x+1) & x < 0, \lambda = 2 \end{cases}$$
4. **`QuantileTransformer(output_distribution='normal')`**: Maps empirical quantiles $F_n(x)$ to $\Phi^{-1}(F_n(x))$. Force-maps any multimodal or heavy-tailed variable to an exact Gaussian, though it alters relative linear distances between points.

### Why `SplineTransformer` Beats High-Degree `PolynomialFeatures`
Global high-degree polynomials ($1, x, x^2, \dots, x^d$) suffer from **Runge's Phenomenon**: changing a single data point near the boundary causes wild oscillations across the entire domain. **`SplineTransformer`** constructs **B-splines** (piecewise polynomials of degree $d=3$ joined smoothly with $C^2$ continuity at knot locations), ensuring **compact local support** and linear/constant extrapolation (`extrapolation="continue"` or `"constant"`).

---

## 2. Production Pitfalls & Engineering Checklist

1. **Using `method='box-cox'` on Zero or Negative Values**: Box-Cox requires strictly positive inputs ($x > 0$) and will crash at inference time if a test observation is $0$ or negative. Prefer `PowerTransformer(method="yeo-johnson")`.
2. **Setting `n_quantiles` Higher Than `n_samples_train`**: Always set `n_quantiles=min(1000, len(X_train))` in `QuantileTransformer` to avoid interpolation warnings.

---

## Official Scikit-Learn Documentation & NotebookLM References

> **Grounded NotebookLM Source Partition**: Scikit-Learn — P4: Preprocessing, Pipelines & Metrics (`cfcd4add-daa0-4799-a6bb-4d71b6f521bc`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **Native Missing-Value Routing in B-Splines (`SplineTransformer(handle_missing='zeros')`)**: Modern Scikit-Learn allows `SplineTransformer` to natively encode `NaN` values as all-zero basis rows (`0.0` across all B-spline knots), allowing linear models to learn a dedicated baseline offset when combined with `MissingIndicator`.

### Official User Guide Links
- [Preprocessing data: Standardization, Non-linear transformation & B-Splines](https://scikit-learn.org/stable/modules/preprocessing.html)

### Primary API Reference Links
- [`sklearn.preprocessing.RobustScaler`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.RobustScaler.html)
- [`sklearn.preprocessing.PowerTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.PowerTransformer.html)
- [`sklearn.preprocessing.QuantileTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.QuantileTransformer.html)
- [`sklearn.preprocessing.SplineTransformer`](https://scikit-learn.org/stable/modules/generated/sklearn.preprocessing.SplineTransformer.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Map data to a normal distribution](https://scikit-learn.org/stable/auto_examples/preprocessing/plot_map_data_to_normal.html)
- [Polynomial and Spline interpolation](https://scikit-learn.org/stable/auto_examples/linear_model/plot_polynomial_interpolation.html)
