import math

from llm_as_judge.metrics import exact_agreement, spearman, weighted_kappa
from llm_as_judge.splits import assign_splits


def test_identical_lists_agree_perfectly():
    a = [1, 2, 3, 3, 2, 1]
    assert weighted_kappa(a, a) == 1.0
    assert spearman(a, a) == 1.0
    assert exact_agreement(a, a) == 1.0


def test_judge_always_one_higher_ranks_the_same_but_is_not_kappa_one():
    human = [1, 1, 2, 2, 1, 2]
    judge = [2, 2, 3, 3, 2, 3]
    assert spearman(judge, human) == 1.0
    assert weighted_kappa(judge, human) < 1.0
    assert exact_agreement(judge, human) == 0.0


def test_near_misses_hurt_less_than_far_misses():
    human = [1, 2, 3, 1, 2, 3]
    near = [2, 2, 3, 1, 3, 3]  # two errors, each one step off
    far = [3, 2, 3, 1, 2, 1]   # two errors, each two steps off
    assert weighted_kappa(near, human) > weighted_kappa(far, human)


def test_undefined_cases_return_nan_instead_of_failing():
    assert math.isnan(spearman([3, 3, 3, 3], [3, 3, 3, 3]))
    assert math.isnan(weighted_kappa([3, 3, 3, 3], [3, 3, 3, 3]))


def test_splits_are_stable_stratified_and_never_empty():
    rows = [{"run_id": f"run_{i:02d}", "bucket": b}
            for i, b in enumerate(["easy"] * 8 + ["hard"] * 7 + ["adversarial"] * 5)]
    first = assign_splits(rows, seed=42)
    assert first == assign_splits(list(reversed(rows)), seed=42)
    assert set(first.values()) == {"dev", "test"}
    for bucket in ("easy", "hard", "adversarial"):
        ids = [r["run_id"] for r in rows if r["bucket"] == bucket]
        assert {first[i] for i in ids} == {"dev", "test"}
