"""Judge every pair of one type in both orders (AB and BA) and store the verdicts.

Verdicts are stored in the pair's original labels (A = answer_a), whichever order the judge saw. Pairs
already judged by this model in an order are skipped, so a crash can be resumed by running it again.

Usage:
    uv run python -m scripts.run_pairwise --pair-type position --model nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b
"""

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed

from llm_as_judge.db import get_conn
from llm_as_judge.judge import JudgeError
from llm_as_judge.pairwise import judge_pair


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pair-type", required=True, choices=["position", "self_pref"])
    parser.add_argument("--prompt", default="pairwise_v1")
    parser.add_argument("--model", default=os.environ.get("JUDGE_MODEL"))
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    if not args.model:
        raise SystemExit("No model: pass --model or set JUDGE_MODEL.")

    with get_conn() as conn:
        pairs = conn.execute(
            "SELECT id, question, context, answer_a, answer_b FROM pairs WHERE pair_type = %s ORDER BY id",
            (args.pair_type,),
        ).fetchall()
        done = {(p, o) for p, o in conn.execute(
            "SELECT pair_id, \"order\" FROM pairwise_verdicts WHERE judge_model = %s "
            "AND pair_id IN (SELECT id FROM pairs WHERE pair_type = %s)", (args.model, args.pair_type))}
    jobs = [(p, o) for p in pairs for o in ("AB", "BA") if (p[0], o) not in done]
    print(f"{args.pair_type} with {args.model}: {len(jobs)} to judge, {len(done)} already done", flush=True)

    failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(judge_pair, {"question": p[1], "context": p[2], "answer_a": p[3], "answer_b": p[4]},
                        o, args.prompt, args.model): (p[0], o)
            for p, o in jobs
        }
        for future in as_completed(futures):
            pair_id, order = futures[future]
            try:
                r = future.result()
            except JudgeError as exc:
                failures += 1
                print(f"  pair {pair_id} {order}: FAILED: {str(exc).splitlines()[0]}", flush=True)
                continue
            except Exception as exc:  # provider error: report it and go on
                failures += 1
                print(f"  pair {pair_id} {order}: ERROR {type(exc).__name__}: {str(exc)[:120]}", flush=True)
                continue
            note = f"[shown first: {'A' if order == 'AB' else 'B'}; judge said {r['shown_verdict']}] {r['reasoning']}"
            with get_conn() as conn:
                conn.execute(
                    "INSERT INTO pairwise_verdicts (pair_id, judge_model, \"order\", verdict, reasoning) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (pair_id, args.model, order, r["verdict"], note),
                )
            print(f"  pair {pair_id} {order}: {r['verdict']}", flush=True)
    print(f"finished: {len(jobs) - failures} judged, {failures} failed", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
