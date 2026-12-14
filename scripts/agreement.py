"""Compare a judge run with human labels, per criterion, and append the result to a CSV.

Usage:
    uv run python -m scripts.agreement --run 1 2 --split all     # runs on dev and test
    uv run python -m scripts.agreement --prompt report_v2 --split test   # latest runs of a prompt

Columns: weighted kappa, Spearman, exact agreement and n. Kappa is NaN when it is undefined,
for example when every score on one side is the same (safety, while every report scores 3).
"""

import argparse
import csv
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

from llm_as_judge.db import get_conn
from llm_as_judge.metrics import exact_agreement, spearman, weighted_kappa

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / "results/agreement_history.csv"
FIELDS = ["time", "run_id", "prompt_version", "model", "split", "labeler", "criterion",
          "n", "kappa", "spearman", "exact"]


def fetch(run_ids: list[int], labeler: str, split: str):
    with get_conn() as conn:
        runs = conn.execute(
            "SELECT r.id, p.name, r.model FROM judge_runs r JOIN prompt_versions p ON p.id = r.prompt_version_id "
            "WHERE r.id = ANY(%s)", (run_ids,)
        ).fetchall()
        rows = conn.execute(
            "SELECT s.criterion, s.item_id, s.score, l.score, i.question, s.reasoning, l.note "
            "FROM judge_scores s "
            "JOIN labels l ON l.item_id = s.item_id AND l.criterion = s.criterion "
            "                 AND l.labeler_id = %s AND l.pass_no = 1 "
            "JOIN items i ON i.id = s.item_id "
            "WHERE s.run_id = ANY(%s) AND (%s = 'all' OR i.split = %s) "
            "ORDER BY s.criterion, s.item_id",
            (labeler, run_ids, split, split),
        ).fetchall()
    return runs, rows


def fmt(x: float) -> str:
    return "n/a" if math.isnan(x) else f"{x:.2f}"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=int, nargs="+", help="judge_runs id(s); several to cover dev and test")
    parser.add_argument("--prompt", help="use the latest runs of this prompt version instead of --run")
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    parser.add_argument("--show-disagreements", action="store_true")
    args = parser.parse_args()

    if args.prompt:
        from scripts.compare_prompts import latest_runs  # imported here: compare_prompts imports this module

        args.run = latest_runs(args.prompt)
    if not args.run:
        raise SystemExit("Pass --run or --prompt (and check the prompt has judge runs).")
    runs, rows = fetch(args.run, args.labeler, args.split)
    if not rows:
        raise SystemExit("No overlapping judge scores and labels found.")
    prompts = sorted({r[1] for r in runs})
    models = sorted({r[2] for r in runs})
    print(f"runs {args.run}: prompt {prompts}, model {models}, split {args.split}, labels from {args.labeler}\n")
    print(f"{'criterion':18} {'n':>3} {'kappa':>6} {'spearman':>9} {'exact':>6}")

    out = []
    for criterion in dict.fromkeys(r[0] for r in rows):
        pairs = [(r[2], r[3]) for r in rows if r[0] == criterion]
        judge_scores, human_scores = [p[0] for p in pairs], [p[1] for p in pairs]
        k, s, e = weighted_kappa(judge_scores, human_scores), spearman(judge_scores, human_scores), exact_agreement(judge_scores, human_scores)
        print(f"{criterion:18} {len(pairs):>3} {fmt(k):>6} {fmt(s):>9} {e:>6.0%}")
        out.append({"criterion": criterion, "n": len(pairs), "kappa": fmt(k), "spearman": fmt(s), "exact": f"{e:.2f}"})

    HISTORY.parent.mkdir(exist_ok=True)
    new = not HISTORY.exists()
    with HISTORY.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, FIELDS)
        if new:
            writer.writeheader()
        for o in out:
            writer.writerow({"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "run_id": "+".join(map(str, args.run)), "prompt_version": "+".join(prompts),
                             "model": "+".join(models), "split": args.split, "labeler": args.labeler, **o})
    print(f"\nappended to {HISTORY.relative_to(ROOT)}")

    if args.show_disagreements:
        print("\nWhere the judge and the labels differ:")
        for criterion, item_id, js, hs, q, reasoning, note in rows:
            if js != hs:
                print(f"- item {item_id}, {criterion}: judge {js}, label {hs}. {q[:70]}\n    judge: {reasoning[:260]}")


if __name__ == "__main__":
    main()
