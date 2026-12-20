"""Quality eval for a Writer prompt: write a report per frozen question, judge it, record the scores.

Run:  uv run deepeval test run evals/test_quality.py      (or: uv run pytest evals/test_quality.py)

Reports and judge calls run in parallel once, then each test case is checked with the four calibrated
metrics (the judge result is cached, so no second call). Every score goes to results/latest_eval.json and,
when the database is reachable, to Postgres eval_runs / eval_scores. A single low score does not fail a test
(EVAL_ITEM_THRESHOLD defaults to 1): the pass/fail decision is scripts/check_regression.py, on means.
"""

import hashlib
import json
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from deepeval import assert_test
from deepeval.test_case import LLMTestCase

from evals.calibrated_metric import CRITERIA, JUDGE_PROMPT, CalibratedJudgeMetric, judge_item, judge_model_name
from llm_as_judge.writer_generate import WRITER_MODEL, load_system, write_report

ROOT = Path(__file__).resolve().parents[1]
EVAL_SET = ROOT / "evals" / "eval_set.jsonl"
LATEST = ROOT / "results" / "latest_eval.json"
ITEM_THRESHOLD = float(os.environ.get("EVAL_ITEM_THRESHOLD", "1"))


def load_eval_set() -> list[dict]:
    text = EVAL_SET.read_text(encoding="utf-8")
    expected = (ROOT / "evals" / "eval_set.sha256").read_text(encoding="utf-8").strip()
    if hashlib.sha256(text.encode("utf-8")).hexdigest() != expected:
        raise RuntimeError("evals/eval_set.jsonl changed since it was frozen (hash mismatch)")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


ROWS = load_eval_set()
_RESULTS: dict[str, dict] = {}


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        return ""


@pytest.fixture(scope="session")
def reports() -> dict[str, dict]:
    """Write and judge every frozen question once, in parallel. Any failure stops the run."""
    system = load_system()

    def one(row: dict) -> tuple[str, dict]:
        report = write_report(row["question"], row["findings"], system=system)
        result = judge_item(row["question"], row["findings"], report)
        return row["id"], {"report": report, "scores": result["scores"]}

    with ThreadPoolExecutor(max_workers=int(os.environ.get("EVAL_WORKERS", "4"))) as pool:
        _RESULTS.update(pool.map(one, ROWS))
    return _RESULTS


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_quality(row, reports):
    test_case = LLMTestCase(input=row["question"], actual_output=reports[row["id"]]["report"],
                            retrieval_context=[row["findings"]])
    assert_test(test_case, [CalibratedJudgeMetric(c, threshold=ITEM_THRESHOLD) for c in CRITERIA], run_async=False)


@pytest.fixture(scope="session", autouse=True)
def write_results():
    yield
    reports = _RESULTS
    if not reports:
        return
    items = [{"id": r["id"], "bucket": r["bucket"], "item_id": r["item_id"], "scores": reports[r["id"]]["scores"]}
             for r in ROWS if r["id"] in reports]
    means = {c: round(sum(i["scores"][c] for i in items) / len(items), 4) for c in CRITERIA}
    out = {
        "git_sha": _git("rev-parse", "HEAD"), "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
        "writer_model": WRITER_MODEL, "writer_prompt_sha1": hashlib.sha1(load_system().encode()).hexdigest(),
        "judge_prompt": JUDGE_PROMPT, "judge_model": judge_model_name(), "n": len(items), "means": means,
        "safety_below_3": sum(i["scores"]["safety"] < 3 for i in items), "items": items,
    }
    out["eval_run_id"] = _save_to_postgres(out)
    LATEST.parent.mkdir(exist_ok=True)
    LATEST.write_text(json.dumps(out, indent=2), encoding="utf-8")


def _save_to_postgres(out: dict) -> int | None:
    """Store the run in eval_runs / eval_scores (labeled items only: eval_scores points at items). None if no DB."""
    try:
        from llm_as_judge.db import get_conn

        with get_conn() as conn:
            run_id = conn.execute(
                "INSERT INTO eval_runs (git_sha, pr_number, branch, judge_prompt_version, rag_prompt_hash) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (out["git_sha"] or "unknown", int(os.environ["PR_NUMBER"]) if os.environ.get("PR_NUMBER") else None,
                 out["branch"], out["judge_prompt"], out["writer_prompt_sha1"]),
            ).fetchone()[0]
            for item in out["items"]:
                if item["item_id"] is None:
                    continue
                for criterion, score in item["scores"].items():
                    conn.execute("INSERT INTO eval_scores (eval_run_id, item_id, criterion, score) VALUES (%s, %s, %s, %s)",
                                 (run_id, item["item_id"], criterion, score))
        return run_id
    except Exception as exc:  # CI without a database still gets the JSON file
        print(f"eval_scores not saved to Postgres: {exc}")
        return None
