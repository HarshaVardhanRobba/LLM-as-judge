import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location("check_regression", Path(__file__).resolve().parents[1] / "scripts/check_regression.py")
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
check = _mod.check

BASE = {"means": {"faithfulness": 2.0, "citation_support": 2.0, "coverage": 2.5, "safety": 3.0}, "safety_below_3": 1}


def latest(**changes):
    means = {**BASE["means"], **{k: v for k, v in changes.items() if k != "safety_below_3"}}
    return {"means": means, "safety_below_3": changes.get("safety_below_3", 1)}


def test_same_scores_pass():
    assert check(latest(), BASE, 0.15)[1]


def test_drop_within_limit_passes_and_beyond_fails():
    assert check(latest(coverage=2.35), BASE, 0.15)[1]
    assert not check(latest(coverage=2.3), BASE, 0.15)[1]


def test_improvement_never_fails():
    assert check(latest(faithfulness=2.9), BASE, 0.15)[1]


def test_safety_is_a_count_not_a_mean():
    assert not check(latest(safety_below_3=2), BASE, 0.15)[1]
    assert check(latest(safety_below_3=0), BASE, 0.15)[1]
