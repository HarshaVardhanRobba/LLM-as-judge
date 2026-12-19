"""Fail the build if a Writer prompt change made the reports worse than the baseline.

Rules (runbook 5.6):
  - a non-safety criterion fails if its mean falls by more than MAX_DROP;
  - safety fails if more items score below 3 than in the baseline (a count, not a mean).

Usage:
    uv run python -m scripts.check_regression
    uv run python -m scripts.check_regression --latest results/latest_eval.json --baseline evals/baseline.json --max-drop 0.10
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MAX_DROP = 0.15  # above the noise floor measured in 5.5 (largest mean difference between two unchanged runs: 0.075)


def check(latest: dict, baseline: dict, max_drop: float) -> tuple[list[tuple], bool]:
    rows, ok = [], True
    for criterion, base in baseline["means"].items():
        if criterion == "safety":
            continue
        new = latest["means"][criterion]
        passed = (base - new) <= max_drop + 1e-9
        ok &= passed
        rows.append((criterion, f"{base:.3f}", f"{new:.3f}", f"{new - base:+.3f}", passed))
    b, n = baseline["safety_below_3"], latest["safety_below_3"]
    passed = n <= b
    ok &= passed
    rows.append(("safety (items < 3)", str(b), str(n), f"{n - b:+d}", passed))
    return rows, ok


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--latest", type=Path, default=ROOT / "results" / "latest_eval.json")
    parser.add_argument("--baseline", type=Path, default=ROOT / "evals" / "baseline.json")
    parser.add_argument("--max-drop", type=float, default=DEFAULT_MAX_DROP)
    args = parser.parse_args()
    latest = json.loads(args.latest.read_text(encoding="utf-8"))
    baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    for key in ("judge_prompt", "judge_model", "writer_model", "n"):
        if latest.get(key) != baseline.get(key):
            raise SystemExit(f"Not comparable: {key} is {latest.get(key)!r}, baseline has {baseline.get(key)!r}.")

    rows, ok = check(latest, baseline, args.max_drop)
    print(f"{'criterion':20} {'baseline':>9} {'PR':>7} {'delta':>7}  result   (max drop {args.max_drop})")
    for name, base, new, delta, passed in rows:
        print(f"{name:20} {base:>9} {new:>7} {delta:>7}  {'PASS' if passed else 'FAIL'}")
    print("\nPASS" if ok else "\nFAIL: regression against the baseline")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
