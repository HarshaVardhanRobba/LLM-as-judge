"""Load exported reports into the items table and assign a dev/test split.

The split is stratified by bucket with a fixed seed, so re-running gives the same assignment.
About 30% of each bucket goes to dev (at least one item per bucket). Rows already loaded are skipped.

Usage: uv run python -m scripts.load_items [--file data/raw/reports.jsonl] [--seed 42]
"""

import argparse
import json
from pathlib import Path

from llm_as_judge.db import get_conn
from llm_as_judge.splits import assign_splits

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", type=Path, default=ROOT / "data/raw/reports.jsonl")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    rows = [json.loads(l) for l in args.file.read_text(encoding="utf-8").splitlines() if l.strip()]
    splits = assign_splits(rows, args.seed)
    inserted = 0
    with get_conn() as conn:
        for row in rows:
            source = f"mara:{row['run_id']}"
            exists = conn.execute("SELECT 1 FROM items WHERE source = %s", (source,)).fetchone()
            if exists:
                continue
            conn.execute(
                "INSERT INTO items (question, context, answer, bucket, split, source) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (row["question"], row["context"], row["report"], row["bucket"], splits[row["run_id"]], source),
            )
            inserted += 1
        counts = conn.execute(
            "SELECT split, bucket, count(*) FROM items GROUP BY 1, 2 ORDER BY 1, 2"
        ).fetchall()
    print(f"inserted {inserted} item(s), skipped {len(rows) - inserted}")
    for split, bucket, n in counts:
        print(f"  {split:4} {bucket:12} {n}")


if __name__ == "__main__":
    main()
