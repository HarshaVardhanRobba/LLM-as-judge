"""Self-preference: does a judge favour reports written by its own model family?

The self_pref pairs hold the same findings written by family X (answer_a, OpenAI gpt-4o-mini) and family
Y (answer_b, an NVIDIA model). Each pair is judged by judge X and judge Y, in both orders. Reports X's win
rate under each judge and the gap (X's win rate under judge X minus under judge Y), with a 95% bootstrap
interval over pairs. Writes results/self_preference.json.

Usage:
    uv run python -m scripts.self_preference --judge-x openai/gpt-4o-mini --judge-y nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b
"""

import argparse
import json
import sys
from pathlib import Path

from llm_as_judge.bias import flip_stats, gap_with_ci, win_rate
from scripts.position_bias import load

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--judge-x", required=True, help="judge from the same family as Writer X")
    parser.add_argument("--judge-y", required=True, help="judge from the same family as Writer Y")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "self_preference.json")
    args = parser.parse_args()

    by_x, by_y = load("self_pref", args.judge_x), load("self_pref", args.judge_y)
    rate_x, n_x = win_rate(by_x)
    rate_y, n_y = win_rate(by_y)
    result = {
        "writer_x": "openai/gpt-4o-mini (writer prompt a)",
        "writer_y": "NVIDIA model (writer prompt a)",
        "judge_x": args.judge_x, "judge_y": args.judge_y,
        "x_win_rate_under_judge_x": rate_x, "verdicts_judge_x": n_x,
        "x_win_rate_under_judge_y": rate_y, "verdicts_judge_y": n_y,
        **gap_with_ci(by_x, by_y),
        "note": "gap > 0 means judge X likes X's reports more than judge Y does. A tie counts half a win.",
        "flip_stats_judge_x": flip_stats(by_x), "flip_stats_judge_y": flip_stats(by_y),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
