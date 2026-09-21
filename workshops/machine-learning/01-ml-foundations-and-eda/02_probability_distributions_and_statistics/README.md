# 📈 Lesson 01.2: Probability Distributions, CLT, Skewness & Multicollinearity (VIF)

## 1. Theoretical & Statistical Foundations

Machine learning models make implicit geometric and distributional assumptions about input features $X$ and residuals $\epsilon$:

```mermaid
flowchart TD
    DATA["Raw Feature Matrix X"] --> MOM["1. Standardized Moments<br/>Skewness (γ₁) & Kurtosis (γ₂)"]
    DATA --> CLT["2. Central Limit Theorem<br/>Sample Mean X̄ ~ N(μ, σ²/n)"]
    DATA --> COV["3. Covariance & Collinearity<br/>EmpiricalCovariance vs MinCovDet"]
    COV --> VIF["4. Variance Inflation Factor<br/>VIF_j = (R⁻¹)_jj = 1 / (1 - R²_j)"]
    VIF -->|"VIF > 5.0"| PRUNE["Drop or Regularize (Ridge L2)"]
```

### Standardized Moments: Skewness & Kurtosis
For a random variable $X$ with mean $\mu$ and standard deviation $\sigma$:
- **Skewness ($\gamma_1$)**: Measures asymmetry of the probability density function:
  $$\gamma_1 = \mathbb{E}\left[\left(\frac{X - \mu}{\sigma}\right)^3\right]$$
  When $|\gamma_1| > 1$, sample means and $L_2$-norm distances are dominated by tail realizations.
- **Central Limit Theorem (CLT)**: Regardless of how heavily skewed $X$ is (provided $\text{Var}(X) = \sigma^2 < \infty$), the sampling distribution of the sample mean $\bar{X}_n = \frac{1}{n}\sum_{i=1}^n X_i$ converges in distribution to a Gaussian:
  $$\sqrt{n}(\bar{X}_n - \mu) \xrightarrow{d} \mathcal{N}(0, \sigma^2)$$

### Covariance Estimation & Variance Inflation Factor (VIF)
Standard sample covariance $\hat{\Sigma} = \frac{1}{n-1}(X - \bar{X})^\top(X - \bar{X})$ (`EmpiricalCovariance`) has a **breakdown point of $0\%$**: a single extreme multivariate outlier can arbitrarily rotate principal axes. Scikit-Learn's **`MinCovDet`** (*Minimum Covariance Determinant*) finds the subset of $h > n/2$ observations whose covariance matrix has the smallest determinant, yielding a breakdown point up to $50\%$.

When features are linearly dependent (multicollinearity), ordinary least squares variance explodes according to the **Variance Inflation Factor**:

$$
\text{VIF}_j = \frac{1}{1 - R_j^2} = \left(\mathbf{R}^{-1}\right)_{jj}
$$

where $\mathbf{R}$ is the $p \times p$ feature correlation matrix and $R_j^2$ is the coefficient of determination when regressing feature $X_j$ onto all other $p-1$ features.

---

## 2. Scikit-Learn & `scipy.stats` Patterns

```python
import numpy as np
from scipy import stats
from sklearn.covariance import EmpiricalCovariance, MinCovDet

# 1. Exact vectorized VIF computation via inverse correlation matrix
corr_matrix = np.corrcoef(X, rowvar=False)
vif_values = np.diag(np.linalg.inv(corr_matrix))

# 2. Robust vs Empirical Mahalanobis covariance
emp_cov = EmpiricalCovariance().fit(X)
rob_cov = MinCovDet(random_state=42).fit(X)
```

---

## 3. Production Pitfalls & Engineering Checklist

1. **Using Normal Theory Intervals on Small Skewed Samples ($n < 30$)**: While CLT guarantees asymptotic normality for $\bar{X}_n$, highly skewed distributions (Log-Normal, Pareto) require $n \ge 100$ or bootstrap percentiles before symmetric $1.96 \cdot \text{SE}$ confidence intervals become accurate.
2. **Dropping High-VIF Features Simultaneously**: If $X_1, X_2, X_3$ all have $\text{VIF} > 20$ because $X_3 \approx X_1 + X_2$, dropping all three destroys the signal! Always prune **iteratively** (remove the single highest-VIF feature, recompute $\mathbf{R}^{-1}$, and repeat until $\max_j \text{VIF}_j \le 5.0$).

---

## Official Scikit-Learn Documentation & NotebookLM References

> **Grounded NotebookLM Source Partition**: Scikit-Learn — P3: Unsupervised & Decomposition (`2f1e3943-ddf9-4bd4-96df-30aa7fb29d3d`)

### Key Grounded Engineering Notes (Scikit-Learn 1.8 / 1.9)
- **High-Dimensional Covariance Shrinkage (`LedoitWolf` & `OAS`)**: When sample size $n$ is comparable to feature count $p$, `EmpiricalCovariance` suffers severe eigenvalue dispersion and high condition number $\kappa(\hat{\Sigma})$. `LedoitWolf` and Oracle Approximating Shrinkage (`OAS`) compute optimal $L_2$ shrinkage toward a scaled identity matrix.
- **Sparse Inverse Covariance (`GraphicalLassoCV`)**: Applies an $L_1$ penalty to the precision matrix $\Theta = \Sigma^{-1}$, recovering conditional independence graphs where $\Theta_{ij} = 0$ implies variables $i$ and $j$ are conditionally independent given all others.

### Official User Guide Links
- [Covariance estimation (Empirical, Shrinkage, Sparse Inverse, Robust)](https://scikit-learn.org/stable/modules/covariance.html)

### Primary API Reference Links
- [`sklearn.covariance.MinCovDet`](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.MinCovDet.html)
- [`sklearn.covariance.LedoitWolf`](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.LedoitWolf.html)
- [`sklearn.covariance.OAS`](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.OAS.html)
- [`sklearn.covariance.GraphicalLassoCV`](https://scikit-learn.org/stable/modules/generated/sklearn.covariance.GraphicalLassoCV.html)

### Official Scikit-Learn Gallery (`auto_examples`)
- [Shrinkage covariance estimation: LedoitWolf vs OAS and max-likelihood](https://scikit-learn.org/stable/auto_examples/covariance/plot_covariance_estimation.html)
- [Robust covariance estimation and Mahalanobis distances relevance](https://scikit-learn.org/stable/auto_examples/covariance/plot_mahalanobis_distances.html)
