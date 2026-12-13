"""Load scores from a JSON file into the labels table as pass 1 labels.

The file is notes/draft_scores.json: scores drafted by Claude and reviewed by Harsha. They are stored
under a labeler id that says so, so they are never mistaken for scores a person made alone.

Usage: uv run python -m scripts.load_labels [--file notes/draft_scores.json] [--labeler claude_draft_reviewed]
"""

import argparse
import json
from pathlib import Path

from llm_as_judge.db import get_conn

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--file", type=Path, default=ROOT / "notes/draft_scores.json")
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    args = parser.parse_args()

    data = json.loads(args.file.read_text(encoding="utf-8"))
    inserted = skipped = 0
    with get_conn() as conn:
        for report in data["reports"]:
            item = conn.execute(
                "SELECT id FROM items WHERE source = %s", (f"mara:{report['run_id']}",)
            ).fetchone()
            if item is None:
                raise SystemExit(f"No item for run {report['run_id']}; run scripts.load_items first.")
            for criterion, score in report["scores"].items():
                row = conn.execute(
                    "INSERT INTO labels (item_id, criterion, score, note, labeler_id, pass_no) "
                    "VALUES (%s, %s, %s, %s, %s, 1) ON CONFLICT DO NOTHING RETURNING id",
                    (item[0], criterion, score, report["reason"], args.labeler),
                ).fetchone()
                inserted += row is not None
                skipped += row is None
    print(f"labels inserted: {inserted}, already present: {skipped} (labeler {args.labeler})")


if __name__ == "__main__":
    main()
