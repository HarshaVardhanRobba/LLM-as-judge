"""Judge 5 rows from the RAG outputs with judge_v1 and print the results. No DB writes.

Usage: uv run python -m scripts.smoke_judge
"""

import json
import sys
from pathlib import Path

from llm_as_judge.judge import CRITERIA, judge

ROOT = Path(__file__).resolve().parents[1]
CANDIDATES = [ROOT / "data/raw/rag_outputs.jsonl", ROOT / "graph-rag-output/raw/rag_outputs.jsonl"]
N = 5


def pick(rows: list[dict]) -> list[dict]:
    """Mixed sample: odd rows first (adversarial/empty context), then one per route, then fill."""
    chosen: list[dict] = []

    def add(row: dict) -> None:
        if row not in chosen and len(chosen) < N:
            chosen.append(row)

    for r in rows:
        if r.get("bucket") == "adversarial" or not (r.get("context") or "").strip():
            add(r)
    for route in ("graph", "vector", "both"):
        for r in rows:
            if r.get("route") == route:
                add(r)
                break
    for r in rows:
        add(r)
    return chosen


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # Windows console defaults to cp1252
    path = next((p for p in CANDIDATES if p.exists()), None)
    if path is None:
        raise SystemExit(f"No rag_outputs.jsonl found in: {[str(p) for p in CANDIDATES]}")
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    print(f"source: {path.relative_to(ROOT)} ({len(rows)} rows)\n")

    total_cost, retries, unknown_cost = 0.0, 0, 0
    for i, row in enumerate(pick(rows), 1):
        res = judge(row, "judge_v1")
        retries += res["attempts"] - 1
        if res["cost_usd"] is None:
            unknown_cost += 1
        else:
            total_cost += res["cost_usd"]
        print(f"=== {i}. route={row.get('route')} bucket={row.get('bucket')} ===")
        print(f"Q: {row['question']}")
        print(f"CONTEXT[:300]: {(row.get('context') or '')[:300]!r}")
        print(f"A: {row['answer']}")
        for c in CRITERIA:
            print(f"  {c}: {res['scores'][c]}  {res['reasoning'][c]}")
        print(f"  [{res['model']} attempts={res['attempts']} {res['latency_s']:.1f}s "
              f"cost={res['cost_usd']} {'; '.join(res['notes'])}]\n")
    print(f"total cost: ${total_cost:.4f}" + (f" ({unknown_cost} rows unknown)" if unknown_cost else ""))
    print(f"retries: {retries}")


if __name__ == "__main__":
    main()
