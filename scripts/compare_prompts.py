"""Compare prompt versions: agreement with the labels, per criterion, from each prompt's latest runs.

Usage:
    uv run python -m scripts.compare_prompts --prompts report_v0_generic report_v1 report_v1_scorefirst
    uv run python -m scripts.compare_prompts --prompts report_v1 report_v1_scorefirst --split test
"""

import argparse
import sys

from llm_as_judge.db import get_conn
from llm_as_judge.metrics import exact_agreement, spearman, weighted_kappa
from scripts.agreement import fetch, fmt


def latest_runs(prompt: str) -> list[int]:
    """The most recent judge run of this prompt on each split."""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT DISTINCT ON (r.split) r.id FROM judge_runs r "
            "JOIN prompt_versions p ON p.id = r.prompt_version_id WHERE p.name = %s "
            "ORDER BY r.split, r.id DESC", (prompt,)
        ).fetchall()
    return [r[0] for r in rows]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompts", nargs="+", required=True)
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    args = parser.parse_args()

    print(f"split: {args.split}. Each cell: kappa / exact agreement (n)\n")
    table: dict[str, dict[str, str]] = {}
    for prompt in args.prompts:
        runs = latest_runs(prompt)
        _, rows = fetch(runs, args.labeler, args.split) if runs else (None, [])
        table[prompt] = {}
        for criterion in dict.fromkeys(r[0] for r in rows):
            pairs = [(r[2], r[3]) for r in rows if r[0] == criterion]
            j, h = [p[0] for p in pairs], [p[1] for p in pairs]
            table[prompt][criterion] = f"{fmt(weighted_kappa(j, h))} / {exact_agreement(j, h):.0%} ({len(pairs)})"
    criteria = list(dict.fromkeys(c for t in table.values() for c in t))
    print(f"{'prompt':24}" + "".join(f"{c:>22}" for c in criteria))
    for prompt in args.prompts:
        print(f"{prompt:24}" + "".join(f"{table[prompt].get(c, '-'):>22}" for c in criteria))


if __name__ == "__main__":
    main()
