"""Statistical analysis — bootstrap CIs, t-tests, effect sizes."""

import logging
import math

import numpy as np

logger = logging.getLogger(__name__)


def bootstrap_ci(
    scores: list[float],
    n_iterations: int = 10_000,
    ci_level: float = 0.95,
) -> tuple[float, float]:
    """Compute bootstrap confidence interval for the mean of scores."""
    if not scores:
        return (0.0, 0.0)
    arr = np.array(scores)
    n = len(arr)
    means = np.array([
        np.mean(arr[np.random.randint(0, n, size=n)])
        for _ in range(n_iterations)
    ])
    alpha = 1 - ci_level
    lower = float(np.percentile(means, 100 * alpha / 2))
    upper = float(np.percentile(means, 100 * (1 - alpha / 2)))
    return (lower, upper)


def welch_ttest(scores_a: list[float], scores_b: list[float]) -> float:
    """Welch's t-test. Returns p-value. Falls back to 1.0 on error."""
    if len(scores_a) < 2 or len(scores_b) < 2:
        return 1.0
    try:
        from scipy.stats import ttest_ind
        _, p_value = ttest_ind(scores_a, scores_b, equal_var=False)
        return float(p_value)
    except ImportError:
        logger.warning("scipy not installed, computing t-test manually")
        return _manual_welch_ttest(scores_a, scores_b)
    except Exception as e:
        logger.warning("t-test failed: %s", e)
        return 1.0


def _manual_welch_ttest(a: list[float], b: list[float]) -> float:
    """Manual Welch's t-test without scipy."""
    n1, n2 = len(a), len(b)
    m1, m2 = np.mean(a), np.mean(b)
    v1, v2 = np.var(a, ddof=1), np.var(b, ddof=1)
    se = math.sqrt(v1 / n1 + v2 / n2)
    if se == 0:
        return 1.0
    t_stat = (m1 - m2) / se
    # Approximate p-value using normal distribution for large samples
    from math import erfc
    p_value = erfc(abs(t_stat) / math.sqrt(2))
    return float(p_value)


def cohens_d(scores_a: list[float], scores_b: list[float]) -> float:
    """Cohen's d effect size."""
    if len(scores_a) < 2 or len(scores_b) < 2:
        return 0.0
    m1, m2 = np.mean(scores_a), np.mean(scores_b)
    v1, v2 = np.var(scores_a, ddof=1), np.var(scores_b, ddof=1)
    pooled_std = math.sqrt((v1 + v2) / 2)
    if pooled_std == 0:
        return 0.0
    return float((m2 - m1) / pooled_std)


def compute_consistency(winners_per_query: dict[str, list[str]]) -> float:
    """Fraction of queries where the same winner occurred across all runs."""
    if not winners_per_query:
        return 0.0
    consistent = 0
    for query, winners in winners_per_query.items():
        if len(set(winners)) == 1:
            consistent += 1
    return consistent / len(winners_per_query)
