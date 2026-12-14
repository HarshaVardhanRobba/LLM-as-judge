"""Agreement metrics between two lists of ordinal scores (here: judge scores and human labels)."""

import warnings

from scipy.stats import spearmanr
from sklearn.metrics import cohen_kappa_score

SCALE = [1, 2, 3]


def weighted_kappa(a: list[int], b: list[int]) -> float:
    """Quadratic weighted Cohen's kappa on the 1 to 3 scale. NaN when it is undefined.

    labels is passed explicitly so sklearn never guesses the scale from the data.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return float(cohen_kappa_score(a, b, weights="quadratic", labels=SCALE))


def spearman(a: list[int], b: list[int]) -> float:
    """Spearman rank correlation. NaN when either list is constant."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return float(spearmanr(a, b).statistic)


def exact_agreement(a: list[int], b: list[int]) -> float:
    return sum(x == y for x, y in zip(a, b)) / len(a)
