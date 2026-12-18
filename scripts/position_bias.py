"""Position bias: does the pairwise judge change its verdict when the two reports swap places?

Reads the AB and BA verdicts stored by run_pairwise for one judge, counts flips and writes
results/position_bias.json. A flip is A vs B (counts 1); tie vs A/B counts half. Both are reported.

Usage:
    uv run python -m scripts.position_bias --model nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b
"""

import argparse
import json
import os
import sys
from pathlib import Path

from llm_as_judge.bias import flip_stats
from llm_as_judge.db import get_conn

ROOT = Path(__file__).resolve().parent.parent


def load(pair_type: str, model: str) -> dict[int, dict[str, str]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT v.pair_id, v.\"order\", v.verdict FROM pairwise_verdicts v JOIN pairs p ON p.id = v.pair_id "
            "WHERE p.pair_type = %s AND v.judge_model = %s ORDER BY v.id", (pair_type, model)).fetchall()
    out: dict[int, dict[str, str]] = {}
    for pair_id, order, verdict in rows:
        out.setdefault(pair_id, {})[order] = verdict  # the latest verdict wins
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", default=os.environ.get("JUDGE_MODEL"))
    parser.add_argument("--pair-type", default="position", choices=["position", "self_pref"])
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "position_bias.json")
    args = parser.parse_args()

    stats = flip_stats(load(args.pair_type, args.model))
    with get_conn() as conn:
        examples = {}
        for pair_id in stats["flipped_pair_ids"]:
            q, = conn.execute("SELECT question FROM pairs WHERE id = %s", (pair_id,)).fetchone()
            examples[pair_id] = q
    result = {"judge_model": args.model, "pair_type": args.pair_type, "prompt": "pairwise_v1",
              "flip_definition": "A vs B = 1 flip; tie vs A or B = 0.5 flip", **stats,
              "flipped_questions": examples,
              "threshold": 0.10, "trustworthy": (stats["flip_rate"] is not None and stats["flip_rate"] <= 0.10)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in result.items() if k != "flipped_questions"}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
