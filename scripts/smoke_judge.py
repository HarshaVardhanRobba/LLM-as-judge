"""Judge a few rows with one prompt version and print the results. No DB writes.

Usage:
    uv run python -m scripts.smoke_judge                     # Graph RAG answers with judge_v1
    uv run python -m scripts.smoke_judge --prompt report_v1 --rows 5,9,12,13,1

--rows are 1-based line numbers in the data file. Without --rows, a mixed sample is picked.
"""

import argparse
import json
import sys
from pathlib import Path

from llm_as_judge.judge import criteria_for, judge, schema_for

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = [
    ROOT / "data/raw/rag_outputs.jsonl",
    ROOT / "graph-rag-output/raw/rag_outputs.jsonl",
]
REPORTS = ROOT / "data/raw/reports.jsonl"
N = 5


def pick(rows: list[dict]) -> list[int]:
    """Mixed sample of row numbers: odd rows first (adversarial/empty context), then one per route."""
    chosen: list[int] = []

    def add(i: int) -> None:
        if i not in chosen and len(chosen) < N:
            chosen.append(i)

    for i, r in enumerate(rows):
        if r.get("bucket") == "adversarial" or not (r.get("context") or "").strip():
            add(i)
    for route in ("graph", "vector", "both"):
        for i, r in enumerate(rows):
            if r.get("route") == route:
                add(i)
                break
    for i in range(len(rows)):
        add(i)
    return chosen


def as_item(row: dict) -> dict:
    """Reports store the text as `report`; the judge reads `answer`."""
    return {**row, "answer": row.get("answer", row.get("report"))}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1252
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompt", default="judge_v1", help="registered prompt version")
    parser.add_argument("--data", type=Path, help="JSONL file (default: reports for report_* prompts)")
    parser.add_argument("--rows", help="comma-separated 1-based row numbers")
    args = parser.parse_args()

    if args.data:
        path = args.data
    elif args.prompt.startswith("report_"):
        path = REPORTS
    else:
        path = next((p for p in CANDIDATES if p.exists()), None)
    if path is None or not path.exists():
        raise SystemExit(f"No data file found (looked for {path or [str(p) for p in CANDIDATES]})")
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"source: {path.relative_to(ROOT)} ({len(rows)} rows), prompt: {args.prompt}\n")

    numbers = [int(x) for x in args.rows.split(",")] if args.rows else [i + 1 for i in pick(rows)]
    total_cost, retries, unknown_cost = 0.0, 0, 0
    for n in numbers:
        row = rows[n - 1]
        res = judge(as_item(row), args.prompt)
        retries += res["attempts"] - 1
        if res["cost_usd"] is None:
            unknown_cost += 1
        else:
            total_cost += res["cost_usd"]
        print(f"=== row {n}: route={row.get('route')} bucket={row.get('bucket')} ===")
        print(f"Q: {row['question']}")
        print(f"CONTEXT[:300]: {(row.get('context') or '')[:300]!r}")
        print(f"A[:400]: {as_item(row)['answer'][:400]!r}")
        for c in criteria_for(schema_for(args.prompt)):
            print(f"  {c}: {res['scores'][c]}  {res['reasoning'][c]}")
        print(f"  [{res['model']} attempts={res['attempts']} {res['latency_s']:.1f}s "
              f"cost={res['cost_usd']} {'; '.join(res['notes'])}]\n")
    print(f"total cost: ${total_cost:.4f}" + (f" ({unknown_cost} rows unknown)" if unknown_cost else ""))
    print(f"retries: {retries}")


if __name__ == "__main__":
    main()
