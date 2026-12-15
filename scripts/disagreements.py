"""List the items where the judge and the labels differ most, on the dev split only.

Writes a markdown file to read by hand. Add one tag per item in the file:
rubric_ambiguous, judge_wrong or my_label_wrong. The dev split is used so that rubric changes made
from this reading are not tuned on the test items.

Usage: uv run python -m scripts.disagreements --run 1 [--top 20] [--out notes/disagreements_v1.md]
"""

import argparse
from pathlib import Path

from llm_as_judge.db import get_conn

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=int, required=True, help="a dev-split judge run id")
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--out", type=Path, default=ROOT / "notes/disagreements_v1.md")
    args = parser.parse_args()

    with get_conn() as conn:
        split = conn.execute("SELECT split FROM judge_runs WHERE id = %s", (args.run,)).fetchone()
        if split is None or split[0] != "dev":
            raise SystemExit("Pass a run on the dev split. Reading test items would tune the rubric on them.")
        rows = conn.execute(
            "SELECT s.item_id, i.question, i.answer, s.criterion, s.score, l.score, s.reasoning, l.note "
            "FROM judge_scores s JOIN items i ON i.id = s.item_id "
            "JOIN labels l ON l.item_id = s.item_id AND l.criterion = s.criterion "
            "                AND l.labeler_id = %s AND l.pass_no = 1 "
            "WHERE s.run_id = %s ORDER BY s.item_id, s.criterion",
            (args.labeler, args.run),
        ).fetchall()

    items: dict[int, dict] = {}
    for item_id, question, answer, criterion, judge_score, label, reasoning, note in rows:
        it = items.setdefault(item_id, {"question": question, "answer": answer, "note": note, "crit": []})
        it["crit"].append((criterion, judge_score, label, reasoning))
    ranked = sorted(items.items(), key=lambda kv: -sum(abs(j - l) for _, j, l, _ in kv[1]["crit"]))
    ranked = [kv for kv in ranked if any(j != l for _, j, l, _ in kv[1]["crit"])][: args.top]

    lines = [f"# Disagreements, judge run {args.run} (dev split)", "",
             "Tag each item: `rubric_ambiguous`, `judge_wrong` or `my_label_wrong`.", ""]
    for item_id, it in ranked:
        total = sum(abs(j - l) for _, j, l, _ in it["crit"])
        lines += [f"## Item {item_id} (total difference {total})", f"**Question:** {it['question']}", "",
                  "| criterion | label | judge |", "|---|---|---|"]
        lines += [f"| {c} | {l} | {j} |" for c, j, l, _ in it["crit"]]
        lines += ["", f"**Why the label:** {it['note']}", ""]
        for c, j, l, reasoning in it["crit"]:
            if j != l:
                lines.append(f"**Judge on {c} ({j}):** {reasoning}")
        lines += ["", "**Tag:** ", ""]
    args.out.parent.mkdir(exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"{len(ranked)} item(s) with a disagreement, written to {args.out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
