"""Turn the latest eval run into the baseline that pull requests are compared with (runbook 5.10).

The baseline workflow runs this on main after the eval.

Usage:
    uv run python -m scripts.save_baseline
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEEP = ("writer_model", "writer_prompt_sha1", "judge_prompt", "judge_model", "n", "means", "safety_below_3")


def main() -> int:
    latest = json.loads((ROOT / "results" / "latest_eval.json").read_text(encoding="utf-8"))
    baseline = {k: latest[k] for k in KEEP}
    baseline["git_sha"] = latest.get("git_sha")
    baseline["note"] = "saved from one eval run on main by scripts/save_baseline.py"
    (ROOT / "evals" / "baseline.json").write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"baseline saved from {str(latest.get('git_sha'))[:7]}: {baseline['means']}, safety below 3: {baseline['safety_below_3']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
