"""Judge every item in a split with one prompt version and store the scores.

Creates a judge_runs row, calls judge() for each item, and writes judge_scores rows as results arrive.
A crash can be resumed with --resume RUN_ID: items already fully scored in that run are skipped.

Usage:
    uv run python -m scripts.run_judge --prompt report_v1 --split all
    uv run python -m scripts.run_judge --prompt report_v1 --resume 3
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from llm_as_judge.db import get_conn
from llm_as_judge.judge import JudgeError, criteria_for, judge, schema_for


def scored_item_ids(run_id: int, n_criteria: int) -> set[int]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT item_id FROM judge_scores WHERE run_id = %s GROUP BY item_id HAVING count(*) = %s",
            (run_id, n_criteria),
        ).fetchall()
    return {r[0] for r in rows}


def save(run_id: int, item_id: int, result: dict) -> None:
    raw = json.dumps(result["raw_json"])
    with get_conn() as conn:
        for criterion, score in result["scores"].items():
            conn.execute(
                "INSERT INTO judge_scores (run_id, item_id, criterion, score, reasoning, raw_json) "
                "VALUES (%s, %s, %s, %s, %s, %s::jsonb) "
                "ON CONFLICT (run_id, item_id, criterion) DO UPDATE "
                "SET score = EXCLUDED.score, reasoning = EXCLUDED.reasoning, raw_json = EXCLUDED.raw_json",
                (run_id, item_id, criterion, score, result["reasoning"][criterion], raw),
            )


def run_split(args, prompt_id: int, model: str, temperature: float, split: str, run_id: int | None) -> int:
    criteria = criteria_for(schema_for(args.prompt))
    with get_conn() as conn:
        if run_id is None:
            run_id = conn.execute(
                "INSERT INTO judge_runs (prompt_version_id, model, temperature, split) "
                "VALUES (%s, %s, %s, %s) RETURNING id",
                (prompt_id, model, temperature, split),
            ).fetchone()[0]
        items = conn.execute(
            "SELECT id, question, context, answer FROM items WHERE split = %s ORDER BY id", (split,)
        ).fetchall()
    done = scored_item_ids(run_id, len(criteria))
    todo = [i for i in items if i[0] not in done]
    print(f"run {run_id}: {args.prompt} on {split}: {len(todo)} to judge, {len(done)} already done", flush=True)

    failures, retries = 0, 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(judge, {"question": q, "context": c, "answer": a}, args.prompt, model): item_id
            for item_id, q, c, a in todo
        }
        for future in as_completed(futures):
            item_id = futures[future]
            try:
                result = future.result()
            except JudgeError as exc:
                failures += 1
                print(f"  item {item_id}: FAILED: {str(exc).splitlines()[0]}", flush=True)
                continue
            save(run_id, item_id, result)
            retries += result["attempts"] - 1
            print(f"  item {item_id}: {result['scores']} ({result['latency_s']:.0f}s)", flush=True)
    print(f"run {run_id} finished: {len(todo) - failures} scored, {failures} failed, {retries} retries", flush=True)
    return failures


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompt", required=True, help="registered prompt version")
    parser.add_argument("--model", default=os.environ.get("JUDGE_MODEL"))
    parser.add_argument("--split", choices=["dev", "test", "all"], default="all")
    parser.add_argument("--workers", type=int, default=3, help="calls in flight at once")
    parser.add_argument("--resume", type=int, help="continue this judge_runs id")
    args = parser.parse_args()
    if not args.model:
        raise SystemExit("No model: pass --model or set JUDGE_MODEL.")
    # judge() reads JUDGE_TEMPERATURE itself. This is what is recorded, even if the model ignores it.
    temperature = float(os.environ.get("JUDGE_TEMPERATURE", "0"))

    with get_conn() as conn:
        row = conn.execute("SELECT id FROM prompt_versions WHERE name = %s", (args.prompt,)).fetchone()
        if row is None:
            raise SystemExit(f"Prompt '{args.prompt}' is not registered.")
        prompt_id = row[0]
        resumed = None
        if args.resume:
            resumed = conn.execute(
                "SELECT split, model, prompt_version_id FROM judge_runs WHERE id = %s", (args.resume,)
            ).fetchone()
            if resumed is None or resumed[2] != prompt_id:
                raise SystemExit(f"Run {args.resume} does not exist or used a different prompt.")

    if resumed:
        return run_split(args, prompt_id, resumed[1], temperature, resumed[0], args.resume)
    splits = ["dev", "test"] if args.split == "all" else [args.split]
    return sum(run_split(args, prompt_id, args.model, temperature, s, None) for s in splits)


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
