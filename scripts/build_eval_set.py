"""Freeze the CI eval set: evals/eval_set.jsonl, plus a hash file that detects later edits.

Rows come from data/raw/reports.jsonl (20 labeled questions) and data/raw/pair_reports.jsonl (20 more).
Each row keeps the findings the MARA Writer saw ("findings"), so CI never repeats the research.

Usage:
    uv run python -m scripts.build_eval_set
"""

import hashlib
import json
import sys
from pathlib import Path

from llm_as_judge.db import get_conn

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "evals" / "eval_set.jsonl"
HASH = ROOT / "evals" / "eval_set.sha256"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with get_conn() as conn:
        db_ids = {src: i for i, src in conn.execute("SELECT id, source FROM items WHERE source LIKE 'mara:%'").fetchall()}
    rows = []
    for name, prefix, labeled in (("reports.jsonl", "L", True), ("pair_reports.jsonl", "P", False)):
        for n, line in enumerate(filter(None, (ROOT / "data" / "raw" / name).read_text(encoding="utf-8").splitlines()), 1):
            r = json.loads(line)
            rows.append({
                "id": f"{prefix}{n:02d}", "question": r["question"], "bucket": r["bucket"],
                "findings": r["context"], "labeled": labeled,
                "item_id": db_ids.get(f"mara:{r['run_id']}") if labeled else None,
            })
    assert len({r["question"] for r in rows}) == len(rows), "duplicate question in the eval set"
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    OUT.write_text(text, encoding="utf-8", newline="\n")
    HASH.write_text(hashlib.sha256(text.encode("utf-8")).hexdigest() + "\n", encoding="utf-8")
    buckets = {b: sum(r["bucket"] == b for r in rows) for b in sorted({r["bucket"] for r in rows})}
    print(f"{len(rows)} rows -> {OUT.name}; buckets {buckets}; {sum(r['labeled'] for r in rows)} labeled")


if __name__ == "__main__":
    main()
