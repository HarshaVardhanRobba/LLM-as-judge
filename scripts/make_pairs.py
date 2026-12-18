"""Build report pairs for the bias tests from frozen findings and store them in the pairs table.

For every question in the MARA export, the findings the Writer saw (the "context") stay fixed and only the
Writer changes:

    position pair   gpt-4o-mini + Writer prompt a   vs   gpt-4o-mini + Writer prompt b
    self_pref pair  gpt-4o-mini + Writer prompt a   vs   NVIDIA model  + Writer prompt a

Every report is written by scripts here (writer.py), so all reports go through the same code and the
provider is pinned by the model string. Generated reports are cached in a file, so a re-run only writes
what is missing. Pairs already in the table are skipped.

Usage:
    uv run python -m scripts.make_pairs --reports data/raw/pair_reports.jsonl
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from llm_as_judge.db import get_conn
from llm_as_judge.writer import WriterError, write_report

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data" / "raw" / "pair_generated.jsonl"


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reports", type=Path, default=ROOT / "data" / "raw" / "pair_reports.jsonl")
    parser.add_argument("--model-x", default="openai/gpt-4o-mini", help="Writer family X (OpenAI)")
    parser.add_argument("--model-y", default=os.environ.get("JUDGE_MODEL"), help="Writer family Y (not OpenAI)")
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if not args.model_y:
        raise SystemExit("No Writer Y model: pass --model-y or set JUDGE_MODEL.")

    rows = read_jsonl(args.reports)
    cache = {(r["question"], r["variant"], r["model"]): r for r in read_jsonl(CACHE)}
    wanted = [(row, variant, model) for row in rows
              for variant, model in (("a", args.model_x), ("b", args.model_x), ("a", args.model_y))]
    todo = [(row, v, m) for row, v, m in wanted if (row["question"], v, m) not in cache]
    print(f"{len(rows)} questions, {len(wanted)} reports wanted, {len(todo)} to write", flush=True)

    failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(write_report, row["context"], v, m): (row, v, m) for row, v, m in todo}
        for future in as_completed(futures):
            row, v, m = futures[future]
            try:
                out = future.result()
            except Exception as exc:  # one bad report must not stop the rest
                failures += 1
                print(f"  FAILED {m} variant {v}: {str(exc).splitlines()[0]}", flush=True)
                continue
            record = {"question": row["question"], "variant": v, "model": m, "report": out["report"],
                      "attempts": out["attempts"]}
            cache[(row["question"], v, m)] = record
            with CACHE.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"  wrote {m} variant {v}: {len(out['report'])} chars", flush=True)

    inserted = 0
    with get_conn() as conn:
        for row in rows:
            q, ctx = row["question"], row["context"]
            x_a = cache.get((q, "a", args.model_x))
            x_b = cache.get((q, "b", args.model_x))
            y_a = cache.get((q, "a", args.model_y))
            for pair_type, first, second in (("position", x_a, x_b), ("self_pref", x_a, y_a)):
                if not first or not second:
                    continue
                src_a = f"{first['model']}|writer_{first['variant']}"
                src_b = f"{second['model']}|writer_{second['variant']}"
                exists = conn.execute(
                    "SELECT 1 FROM pairs WHERE pair_type=%s AND question=%s AND source_a=%s AND source_b=%s",
                    (pair_type, q, src_a, src_b),
                ).fetchone()
                if exists:
                    continue
                conn.execute(
                    "INSERT INTO pairs (question, context, answer_a, answer_b, source_a, source_b, pair_type) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    (q, ctx, first["report"], second["report"], src_a, src_b, pair_type),
                )
                inserted += 1
    print(f"inserted {inserted} pairs, {failures} reports failed", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
