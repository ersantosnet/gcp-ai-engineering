"""Lesson 01.2 Demo: Probability Distributions, Central Limit Theorem, Robust Covariance & VIF."""
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.covariance import EmpiricalCovariance, GraphicalLassoCV, LedoitWolf, MinCovDet, OAS
from sklearn.linear_model import LinearRegression


def compute_vif_table(df: pd.DataFrame) -> pd.DataFrame:
    """Compute exact Variance Inflation Factors via the inverse correlation matrix."""
    corr = np.corrcoef(df.to_numpy(dtype=float), rowvar=False)
    inv_corr = np.linalg.inv(corr)
    vifs = np.diag(inv_corr)
    return pd.DataFrame({
        "Feature": df.columns,
        "VIF": vifs,
        "R2_with_others": 1.0 - (1.0 / vifs),
    }).sort_values("VIF", ascending=False)


def main() -> None:
    print("=" * 78)
    print("LESSON 01.2: DISTRIBUTIONS, CENTRAL LIMIT THEOREM, COVARIANCE & VIF")
    print("=" * 78)
    rng = np.random.default_rng(42)

    # 1. Empirical Distributions & Skewness
    population = rng.lognormal(mean=2.0, sigma=1.1, size=50_000)
    print("--- PART 1: LOG-NORMAL CLOUD LATENCY POPULATION ---")
    print(f"Population Mean: {population.mean():.2f} ms | Median: {np.median(population):.2f} ms")
    print(f"Skewness: {stats.skew(population):.2f} | Excess Kurtosis: {stats.kurtosis(population):.2f}\n")

    # 2. Central Limit Theorem Verification across sample sizes n
    print("--- PART 2: CENTRAL LIMIT THEOREM (1,000 MONTE CARLO SAMPLES) ---")
    clt_rows = []
    for n in [5, 25, 100, 400]:
        sample_means = np.array([rng.choice(population, size=n, replace=False).mean() for _ in range(1000)])
        theoretical_se = population.std() / np.sqrt(n)
        _, shapiro_p = stats.shapiro(sample_means[:500])
        clt_rows.append({
            "Sample Size (n)": n,
            "Empirical SE": f"{sample_means.std():.4f}",
            "Theoretical SE (σ/√n)": f"{theoretical_se:.4f}",
            "Sample Mean Skewness": f"{stats.skew(sample_means):.3f}",
            "Shapiro-Wilk p-val": f"{shapiro_p:.4f}",
        })
    print(pd.DataFrame(clt_rows).to_string(index=False))

    # 3. Robust Covariance (MinCovDet) vs EmpiricalCovariance under 5% Outliers
    print("\n--- PART 3: ROBUST COVARIANCE (MinCovDet) VS EMPIRICAL COVARIANCE ---")
    true_cov = np.array([[4.0, 3.2], [3.2, 4.0]])
    clean_data = rng.multivariate_normal([0.0, 0.0], true_cov, size=950)
    outliers = rng.multivariate_normal([15.0, -15.0], [[1.0, 0.0], [0.0, 1.0]], size=50)
    contaminated = np.vstack([clean_data, outliers])

    emp_cov = EmpiricalCovariance().fit(contaminated).covariance_
    mcd_cov = MinCovDet(random_state=42).fit(contaminated).covariance_
    print(f"True Correlation: {true_cov[0,1] / 4.0:.3f}")
    print(f"Empirical Correlation (corrupted by 5% outliers): {emp_cov[0,1] / np.sqrt(emp_cov[0,0]*emp_cov[1,1]):.3f}")
    print(f"MinCovDet Correlation (robust recovery):          {mcd_cov[0,1] / np.sqrt(mcd_cov[0,0]*mcd_cov[1,1]):.3f}")

    # 4. Multicollinearity & Iterative VIF Pruning
    print("\n--- PART 4: VARIANCE INFLATION FACTOR (VIF) & PARAMETER STABILITY ---")
    n_obs = 600
    cpu_cores = rng.uniform(2, 64, size=n_obs)
    ram_gb = 4.0 * cpu_cores + rng.normal(0, 2.5, size=n_obs)  # Highly collinear with cpu_cores!
    disk_iops = rng.uniform(100, 5000, size=n_obs)
    net_mbps = 0.5 * disk_iops + rng.normal(0, 30.0, size=n_obs)  # Collinear with disk_iops!
    independent_load = rng.normal(50, 10, size=n_obs)

    X_df = pd.DataFrame({
        "cpu_cores": cpu_cores,
        "ram_gb": ram_gb,
        "disk_iops": disk_iops,
        "net_mbps": net_mbps,
        "independent_load": independent_load,
    })
    print("Initial VIF Audit:")
    print(compute_vif_table(X_df).to_string(index=False))

    # Prune iteratively until max VIF <= 5.0
    pruned_df = X_df.copy()
    while True:
        vif_tbl = compute_vif_table(pruned_df)
        if vif_tbl.iloc[0]["VIF"] <= 5.0:
            break
        drop_col = vif_tbl.iloc[0]["Feature"]
        print(f"-> Dropping collinear feature '{drop_col}' (VIF={vif_tbl.iloc[0]['VIF']:.2f})")
        pruned_df = pruned_df.drop(columns=[drop_col])

    print("\nPost-Pruning VIF Audit:")
    print(compute_vif_table(pruned_df).to_string(index=False))

    # 5. NotebookLM P3 Grounding — High-Dimensional Shrinkage (LedoitWolf, OAS) & GraphicalLassoCV
    print("\n--- PART 5: HIGH-DIMENSIONAL COVARIANCE SHRINKAGE (LedoitWolf, OAS) & GRAPHICAL LASSO ---")
    n_hd, p_hd = 40, 25  # Small n relative to p causes severe eigenvalue dispersion in EmpiricalCovariance
    # Construct sparse tridiagonal true precision matrix Theta = Sigma^-1
    true_prec = np.eye(p_hd)
    for idx in range(p_hd - 1):
        true_prec[idx, idx + 1] = -0.35
        true_prec[idx + 1, idx] = -0.35
    true_sigma_hd = np.linalg.inv(true_prec)
    X_hd = rng.multivariate_normal(np.zeros(p_hd), true_sigma_hd, size=n_hd)

    emp_hd = EmpiricalCovariance().fit(X_hd)
    lw_hd = LedoitWolf().fit(X_hd)
    oas_hd = OAS().fit(X_hd)
    glasso_hd = GraphicalLassoCV(cv=3).fit(X_hd)

    cov_rows = []
    for name, est, shrink in [
        ("EmpiricalCovariance (Unregularized)", emp_hd, 0.0),
        ("LedoitWolf (Analytical L2 Shrinkage)", lw_hd, float(lw_hd.shrinkage_)),
        ("OAS (Oracle Approximating Shrinkage)", oas_hd, float(oas_hd.shrinkage_)),
        (f"GraphicalLassoCV (L1 alpha={glasso_hd.alpha_:.3f})", glasso_hd, np.nan),
    ]:
        frob_err = np.linalg.norm(est.covariance_ - true_sigma_hd, ord="fro")
        cond_num = np.linalg.cond(est.covariance_)
        prec_zeros = float(np.mean(np.abs(est.precision_) < 1e-3))
        cov_rows.append({
            "Estimator (n=40, p=25)": name,
            "Shrinkage Coeff": f"{shrink:.3f}" if not np.isnan(shrink) else "L1 Sparse",
            "Frobenius Error vs True Σ": f"{frob_err:.3f}",
            "Condition Number κ(Σ̂)": f"{cond_num:8.1f}",
            "Precision Sparsity (% Zero)": f"{prec_zeros:.1%}",
        })
    print(pd.DataFrame(cov_rows).to_string(index=False))


if __name__ == "__main__":
    main()
