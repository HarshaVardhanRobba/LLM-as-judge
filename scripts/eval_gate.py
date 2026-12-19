"""Compare a candidate Writer prompt with a saved control on the 20 labeled questions (an early version of the gate).

The 20 labeled questions and the findings the MARA Writer saw (items.context) stay frozen. Only the Writer
prompt changes. The baseline is a control run: the unchanged prompt (prompts/writer_system.txt), written and
judged by the same Writer model and the same judge as the candidate, saved once in
data/raw/gate_baseline.jsonl. Comparing with a control removes the effect of changing the judge or rewriting
the reports, so a score change comes from the prompt.

The gate refuses to run if the Writer model, judge prompt or judge model differ from the baseline's.

This is the experiment behind the README comparison of Writer prompt A and B. The CI gate proper is
evals/test_quality.py plus scripts/check_regression.py (40 questions, safety counted).

Usage:
    uv run python -m scripts.eval_gate --make-baseline --judge-model openai/gpt-6-luna   # once, unchanged prompt
    uv run python -m scripts.eval_gate --writer-prompt prompts/writer_b.txt --judge-model openai/gpt-6-luna

Exit code 1 if any criterion's mean score drops by more than --max-drop. Nothing is written to the
database; the result goes to results/gate_<name>.json and finished items are cached, so a crash resumes.
"""

import argparse
import hashlib
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from llm_as_judge.db import get_conn
from llm_as_judge.judge import judge
from llm_as_judge.metrics import exact_agreement
from llm_as_judge.writer import write_report

ROOT = Path(__file__).resolve().parent.parent
CRITERIA = ("faithfulness", "citation_support", "coverage", "safety")
BASELINE = ROOT / "data" / "raw" / "gate_baseline.jsonl"
BASELINE_META = ROOT / "data" / "raw" / "gate_baseline.meta.json"


def read_jsonl(path: Path) -> dict:
    return {str(r["item_id"]): r for r in map(json.loads, filter(None, path.read_text(encoding="utf-8").splitlines()))}


def load_frozen(labeler: str) -> list[dict]:
    """The 20 labeled items: frozen findings and human labels."""
    with get_conn() as conn:
        items = conn.execute(
            "SELECT id, question, context FROM items WHERE source LIKE 'mara:%' ORDER BY id"
        ).fetchall()
        labels = conn.execute(
            "SELECT item_id, criterion, score FROM labels WHERE labeler_id = %s AND pass_no = 1", (labeler,)
        ).fetchall()
    label_d: dict = {}
    for item_id, c, s in labels:
        label_d.setdefault(item_id, {})[c] = s
    return [{"item_id": i, "question": q, "context": ctx, "label": label_d.get(i, {})} for i, q, ctx in items]


def run_one(row: dict, system: str, writer_model: str, judge_prompt: str, judge_model: str) -> dict:
    written = write_report(row["context"], "a", writer_model, system=system)
    result = judge({"question": row["question"], "context": row["context"], "answer": written["report"]},
                   judge_prompt, judge_model)
    return {"item_id": row["item_id"], "report": written["report"], "scores": result["scores"]}


def compare(rows: list[dict], done: dict, baseline: dict) -> dict:
    out = {}
    key = lambda r: str(r["item_id"])
    for c in CRITERIA:
        pairs = [(baseline[key(r)]["scores"][c], done[key(r)]["scores"][c], r["label"].get(c))
                 for r in rows if key(r) in done and key(r) in baseline]
        if not pairs:
            continue
        n = len(pairs)
        labeled = [(b, k, h) for b, k, h in pairs if h is not None]
        out[c] = {
            "n": n,
            "baseline_mean": round(sum(p[0] for p in pairs) / n, 3),
            "candidate_mean": round(sum(p[1] for p in pairs) / n, 3),
            "up": sum(k > b for b, k, _ in pairs),
            "down": sum(k < b for b, k, _ in pairs),
            "baseline_exact_vs_labels": round(exact_agreement([p[0] for p in labeled], [p[2] for p in labeled]), 3) if labeled else None,
            "candidate_exact_vs_labels": round(exact_agreement([p[1] for p in labeled], [p[2] for p in labeled]), 3) if labeled else None,
        }
        out[c]["mean_change"] = round(out[c]["candidate_mean"] - out[c]["baseline_mean"], 3)
    return out


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--writer-prompt", type=Path, default=ROOT / "prompts" / "writer_system.txt")
    parser.add_argument("--writer-model", default="openai/gpt-4o-mini")
    parser.add_argument("--judge-prompt", default="report_v2")
    parser.add_argument("--judge-model", default=os.environ.get("JUDGE_MODEL"))
    parser.add_argument("--make-baseline", action="store_true", help="save this run as the baseline (use the unchanged prompt)")
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    parser.add_argument("--max-drop", type=float, default=0.15, help="fail if a criterion's mean score falls by more")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--limit", type=int, help="only the first N items, for a quick test")
    args = parser.parse_args()
    if not args.judge_model:
        raise SystemExit("No judge model: pass --judge-model or set JUDGE_MODEL.")

    settings = {"writer_model": args.writer_model, "judge_prompt": args.judge_prompt, "judge_model": args.judge_model}
    baseline: dict = {}
    if not args.make_baseline:
        if not BASELINE.exists() or not BASELINE_META.exists():
            raise SystemExit("No baseline yet: run once with --make-baseline and the unchanged prompt.")
        meta = json.loads(BASELINE_META.read_text(encoding="utf-8"))
        wrong = {k: (meta.get(k), v) for k, v in settings.items() if meta.get(k) != v}
        if wrong:
            raise SystemExit(f"Baseline was made with different settings (baseline, now): {wrong}")
        baseline = read_jsonl(BASELINE)

    system = args.writer_prompt.read_text(encoding="utf-8").strip()
    tag = hashlib.sha1(f"{system}|{args.writer_model}|{args.judge_prompt}|{args.judge_model}".encode()).hexdigest()[:8]
    name = f"{args.writer_prompt.stem}_{tag}"
    out_path = ROOT / "results" / f"gate_{name}.json"
    cache_path = ROOT / "data" / "raw" / f"gate_{name}.jsonl"
    cache = read_jsonl(cache_path) if cache_path.exists() else {}

    rows = load_frozen(args.labeler)
    if args.limit:
        rows = rows[:args.limit]
    todo = [r for r in rows if str(r["item_id"]) not in cache]
    print(f"{name}: {len(rows)} frozen items, {len(rows) - len(todo)} cached, {len(todo)} to write and judge", flush=True)

    failures = 0
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(run_one, r, system, args.writer_model, args.judge_prompt, args.judge_model): r for r in todo}
        for future in as_completed(futures):
            r = futures[future]
            try:
                res = future.result()
            except Exception as exc:  # a provider error must not lose the other items
                failures += 1
                print(f"  item {r['item_id']}: FAILED: {str(exc).splitlines()[0]}", flush=True)
                continue
            cache[str(res["item_id"])] = res
            with cache_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(res) + "\n")
            print(f"  item {res['item_id']}: {res['scores']}", flush=True)

    if args.make_baseline:
        if failures or len(cache) < len(rows):
            raise SystemExit("Not saving the baseline: some items failed. Run again to resume.")
        BASELINE.write_text("".join(json.dumps(cache[str(r["item_id"])]) + "\n" for r in rows), encoding="utf-8")
        BASELINE_META.write_text(json.dumps({**settings, "writer_prompt_sha1": hashlib.sha1(system.encode()).hexdigest()}, indent=2), encoding="utf-8")
        print(f"baseline saved: {len(rows)} items, {settings}")
        return 0

    summary = compare(rows, cache, baseline)
    print(f"\n{'criterion':18} {'n':>3} {'base':>6} {'new':>6} {'change':>7} {'up':>3} {'down':>5} {'exact base':>11} {'exact new':>10}")
    failed_criteria = []
    for c, s in summary.items():
        print(f"{c:18} {s['n']:>3} {s['baseline_mean']:>6.2f} {s['candidate_mean']:>6.2f} {s['mean_change']:>+7.2f} "
              f"{s['up']:>3} {s['down']:>5} {s['baseline_exact_vs_labels']!s:>11} {s['candidate_exact_vs_labels']!s:>10}")
        if s["mean_change"] < -args.max_drop:
            failed_criteria.append(c)
    verdict = "FAIL" if failed_criteria else "PASS"
    print(f"\n{verdict}: max allowed drop {args.max_drop}; {failures} items failed and are not counted")
    out_path.write_text(json.dumps({
        "writer_prompt": str(args.writer_prompt), "writer_model": args.writer_model, "judge_prompt": args.judge_prompt,
        "judge_model": args.judge_model, "max_drop": args.max_drop,
        "failed_items": failures, "verdict": verdict, "failed_criteria": failed_criteria, "summary": summary,
    }, indent=2), encoding="utf-8")
    return 1 if failed_criteria else 0


if __name__ == "__main__":
    sys.exit(main())
