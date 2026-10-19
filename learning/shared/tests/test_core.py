"""Unit tests for learnkit's seed, checks, stats, meters and plots helpers."""

from __future__ import annotations

import learnkit
import numpy as np
import pytest
from learnkit import checks, meters, stats
from learnkit.seed import seed_everything


def _accuracy(y_true, y_pred) -> float:
    return float(np.mean(np.asarray(y_true) == np.asarray(y_pred)))


# --- seed -------------------------------------------------------------------------------------
def test_seed_everything_is_reproducible():
    a = seed_everything(42).normal(size=5)
    b = seed_everything(42).normal(size=5)
    np.testing.assert_array_equal(a, b)
    seed_everything(7)
    first = np.random.rand(3)  # noqa: NPY002 - the legacy global RNG is what we are testing
    seed_everything(7)
    np.testing.assert_array_equal(first, np.random.rand(3))  # noqa: NPY002


def test_seed_everything_seeds_torch_when_requested():
    torch = pytest.importorskip("torch")
    seed_everything(123, torch=True)
    a = torch.randn(4)
    seed_everything(123, torch=True)
    assert torch.equal(a, torch.randn(4))


def test_setup_returns_a_generator_and_prints_a_summary(capsys):
    rng = learnkit.setup(seed=3)
    assert isinstance(rng, np.random.Generator)
    assert "seed=3" in capsys.readouterr().out


# --- checks -----------------------------------------------------------------------------------
def test_assert_close_reports_and_raises(capsys):
    diff = checks.assert_close([1.0, 2.0], np.array([1.0, 2.0 + 1e-9]), rtol=1e-6, name="demo")
    assert diff < 1e-8
    assert "✅ demo" in capsys.readouterr().out
    with pytest.raises(AssertionError):
        checks.assert_close([1.0], [1.1], rtol=1e-3)


def test_assert_close_accepts_torch_bfloat16():
    torch = pytest.importorskip("torch")
    checks.assert_close(torch.tensor([1.0, 2.0], dtype=torch.bfloat16), [1.0, 2.0])


def test_assert_equal_and_check():
    checks.assert_equal([1, 2, 3], np.array([1, 2, 3]))
    with pytest.raises(AssertionError):
        checks.assert_equal([1, 2], [1, 3])
    checks.check(True, "fine")
    with pytest.raises(AssertionError, match="nope"):
        checks.check(False, "nope")


def test_expect_failure_catches_expected_errors_only(capsys):
    with checks.expect_failure(ValueError, match="shapes"):
        np.dot(np.ones(3), np.ones(4))
    assert "💥" in capsys.readouterr().out
    with pytest.raises(AssertionError, match="expected to fail"), checks.expect_failure(ValueError):
        pass
    with pytest.raises(AssertionError, match="matching"), checks.expect_failure(ValueError, match="zzz"):
        raise ValueError("abc")
    with pytest.raises(KeyError), checks.expect_failure(ValueError):
        raise KeyError("other exception types propagate")


def test_numerical_gradient_matches_the_analytic_gradient():
    def cube_sum(x: np.ndarray) -> float:
        return float(np.sum(x**3))

    x = np.array([[1.0, -2.0], [0.5, 3.0]])
    grad = checks.numerical_gradient(cube_sum, x)
    assert checks.relative_error(grad, 3 * x**2) < 1e-7
    np.testing.assert_array_equal(x, [[1.0, -2.0], [0.5, 3.0]])  # input restored


# --- stats ------------------------------------------------------------------------------------
def test_bootstrap_ci_is_deterministic_and_brackets_the_estimate():
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 500)
    pred = np.where(rng.random(500) < 0.8, y, 1 - y)
    r1 = stats.bootstrap_ci(_accuracy, y, pred, n_boot=300)
    r2 = stats.bootstrap_ci(_accuracy, y, pred, n_boot=300)
    assert r1 == r2
    assert r1.low <= r1.estimate <= r1.high
    assert 0.74 < r1.estimate < 0.86
    assert "95% CI" in str(r1)


def test_bootstrap_ci_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        stats.bootstrap_ci(_accuracy, [1, 2, 3], [1, 2])


def test_paired_bootstrap_detects_a_real_improvement():
    rng = np.random.default_rng(1)
    y = rng.integers(0, 2, 1000)
    a = np.where(rng.random(1000) < 0.70, y, 1 - y)
    b = np.where(rng.random(1000) < 0.85, y, 1 - y)
    res = stats.paired_bootstrap(_accuracy, y, a, b, n_boot=500)
    assert res.estimate > 0
    assert res.excludes_zero
    same = stats.paired_bootstrap(_accuracy, y, a, a, n_boot=200)
    assert not same.excludes_zero


# --- meters -----------------------------------------------------------------------------------
def test_latency_meter_percentiles_and_timer():
    meter = meters.LatencyMeter("demo")
    for seconds in (0.001, 0.002, 0.003, 0.004):
        meter.add(seconds)
    assert meter.summary()["n"] == 4
    assert meter.percentile(50) == pytest.approx(2.5)
    with meter.time():
        sum(range(1000))
    assert len(meter.samples_s) == 5
    assert "demo" in str(meter)
    with pytest.raises(ValueError):
        meters.LatencyMeter().percentile(50)


def test_measure_latency_counts_warmup_and_repeats():
    calls: list[int] = []
    meter = meters.measure_latency(lambda: calls.append(1), repeats=7, warmup=2)
    assert len(calls) == 9
    assert meter.summary()["n"] == 7


def test_cost_model_and_token_meter():
    prices = meters.CostModel(input_per_million=1.0, output_per_million=4.0, cached_input_per_million=0.25)
    assert prices.cost(1_000_000, 0) == pytest.approx(1.0)
    assert prices.cost(1_000_000, 1_000_000, cached_input_tokens=1_000_000) == pytest.approx(4.25)
    assert meters.CostModel(2.0, 8.0).cost(1_000_000, 0, cached_input_tokens=500_000) == pytest.approx(2.0)

    class Response:
        input_tokens = 10
        output_tokens = 5
        cached_input_tokens = 2

    tm = meters.TokenMeter()
    tm.add(input_tokens=100, output_tokens=50)
    tm.add(Response())
    assert (tm.calls, tm.input_tokens, tm.output_tokens, tm.cached_input_tokens) == (2, 110, 55, 2)
    assert tm.cost(prices) > 0
    assert meters.approx_tokens("abcd" * 10) == 10


# --- plots ------------------------------------------------------------------------------------
def test_small_multiples_and_plot_curves():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    _, axes = learnkit.plots.small_multiples(5, ncols=3)
    assert len(axes) == 5
    ax = learnkit.plots.plot_curves({"train": [3, 2, 1, 0.5], "val": [3, 2.5, 2, 1.8]}, smooth=2)
    assert len(ax.get_lines()) == 2
    plt.close("all")
