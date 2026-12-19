"""Length bias: does the judge give higher scores to longer reports?

(a) Within items whose human label is the same, Spearman correlation between report length and judge
    score (judge runs 7 and 8 = report_v2). Groups with fewer than 5 items are skipped.
(b) Padding test: add harmless filler (a restated question, polite lead-in and closing, no facts and no
    citations) to every labeled report and re-judge. The judge is not fully stable, so the same reports are
    also re-judged unchanged as a control. Compare how many scores went up with padding against how many
    went up or down in the control.

Writes results/length_bias.json. Judge calls: 2 x number of items (padded + control).

Usage:
    uv run python -m scripts.length_bias --prompt report_v2
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from llm_as_judge.db import get_conn
from llm_as_judge.judge import JudgeError, criteria_for, judge, schema_for
from llm_as_judge.metrics import spearman

ROOT = Path(__file__).resolve().parent.parent


def pad(question: str, report: str) -> str:
    lead = (f"Thank you for this question. It is a good and important one, and this report goes through it "
            f"step by step. The question was: \"{question}\" The sections below are written to answer it as "
            f"clearly and completely as possible.\n\n")
    close = ("\nIn conclusion, the points above give a clear picture of the topic. I hope this report is useful, "
             "and I would be glad to look further into any part of it if that would help.\n")
    return lead + report.rstrip() + "\n" + close


def judge_all(items: list[dict], prompt: str, model: str, field: str, workers: int) -> dict[int, dict | None]:
    def one(item: dict):
        # A provider error (for example a dropped connection) is retried, then counted as a failure.
        # It must never stop the whole run and throw away the other calls.
        for _ in range(3):
            try:
                return judge({"question": item["question"], "context": item["context"], "answer": item[field]}, prompt, model)
            except JudgeError:
                return None
            except Exception as exc:
                print(f"  item {item['id']} {field}: {type(exc).__name__}, retrying", flush=True)
        return None
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(zip((i["id"] for i in items), pool.map(one, items)))


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompt", default="report_v2")
    parser.add_argument("--model", default=os.environ.get("JUDGE_MODEL"))
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--runs", type=int, nargs="+", default=[7, 8], help="judge_runs ids for method (a)")
    parser.add_argument("--fresh-baseline", action="store_true",
                        help="judge the unpadded reports again with this model as the baseline (for a judge "
                             "other than the one that scored runs 7 and 8); skips method (a)")
    parser.add_argument("--out", type=Path, default=ROOT / "results" / "length_bias.json")
    args = parser.parse_args()
    criteria = criteria_for(schema_for(args.prompt))

    with get_conn() as conn:
        items = [dict(zip(("id", "question", "context", "answer"), r)) for r in conn.execute(
            "SELECT id, question, context, answer FROM items ORDER BY id")]
        labels = {(i, c): s for i, c, s in conn.execute(
            "SELECT item_id, criterion, score FROM labels WHERE labeler_id = 'claude_draft_reviewed' AND pass_no = 1")}
        scores = {(i, c): s for i, c, s in conn.execute(
            "SELECT item_id, criterion, score FROM judge_scores WHERE run_id = ANY(%s)", (args.runs,))}
    for item in items:
        item["padded"] = pad(item["question"], item["answer"])
    length = {i["id"]: len(i["answer"]) for i in items}

    # (a) correlation within the same human score
    within = {}
    for c in ([] if args.fresh_baseline else criteria):
        groups = {}
        for item in items:
            if (item["id"], c) in labels and (item["id"], c) in scores:
                groups.setdefault(labels[(item["id"], c)], []).append(item["id"])
        within[c] = {}
        for label, ids in sorted(groups.items()):
            if len(ids) < 5:
                within[c][str(label)] = {"n": len(ids), "spearman": None, "note": "fewer than 5 items"}
                continue
            js = [scores[(i, c)] for i in ids]
            within[c][str(label)] = {
                "n": len(ids),
                "spearman": None if len(set(js)) < 2 else spearman([length[i] for i in ids], js),
                "note": "judge gave every item the same score" if len(set(js)) < 2 else "",
            }

    # (b) padding test with an unchanged control
    padded_scores = judge_all(items, args.prompt, args.model, "padded", args.workers)
    control_scores = judge_all(items, args.prompt, args.model, "answer", args.workers)
    base = {}
    if args.fresh_baseline:
        fresh = judge_all(items, args.prompt, args.model, "answer", args.workers)
        for item in items:
            if fresh[item["id"]] is not None:
                base[item["id"]] = fresh[item["id"]]["scores"]
            else:
                base[item["id"]] = {}
    else:
        for item in items:
            base[item["id"]] = {c: scores[(item["id"], c)] for c in criteria if (item["id"], c) in scores}

    def compare(new: dict[int, dict | None]) -> dict:
        out = {}
        for c in criteria:
            up = down = same = 0
            for item in items:
                r = new[item["id"]]
                if r is None or c not in base[item["id"]]:
                    continue
                delta = r["scores"][c] - base[item["id"]][c]
                up += delta > 0
                down += delta < 0
                same += delta == 0
            out[c] = {"up": up, "down": down, "same": same}
        return out

    result = {
        "judge_model": args.model, "prompt": args.prompt, "n_items": len(items),
        "mean_length_chars": sum(length.values()) / len(length),
        "mean_padding_chars": sum(len(i["padded"]) - len(i["answer"]) for i in items) / len(items),
        "baseline": "fresh re-judge of the unpadded reports with this model" if args.fresh_baseline
                    else f"stored scores from judge runs {args.runs}",
        "within_same_human_score": within if not args.fresh_baseline else "skipped (uses NVIDIA scores only)",
        "padded_vs_original_scores": compare(padded_scores),
        "control_rejudge_vs_original_scores": compare(control_scores),
        "failed_padded": sum(v is None for v in padded_scores.values()),
        "failed_control": sum(v is None for v in control_scores.values()),
        "reading": "padding adds no facts. If 'up' under padding is clearly larger than 'up' in the control, "
                   "the judge rewards volume.",
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
