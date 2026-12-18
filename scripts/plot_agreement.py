"""Plot agreement with the labels for each prompt version: x is the version, y is weighted kappa.

Usage: uv run python -m scripts.plot_agreement [--prompts report_v0_generic report_v1 report_v2 report_v3]

Two panels: the test split only, and all reports. Safety is left out because every score is 3 and
kappa is undefined. There is no ceiling line yet: it needs the re-labeling pass (runbook 2.6).
"""

import argparse
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from llm_as_judge.metrics import weighted_kappa  # noqa: E402
from scripts.agreement import fetch  # noqa: E402
from scripts.compare_prompts import latest_runs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ["report_v0_generic", "report_v1", "report_v2", "report_v3"]
LABELS = {"report_v0_generic": "v0\nno rubric", "report_v1": "v1\nrubric", "report_v2": "v2\nwording", "report_v3": "v3\n+ examples"}
CRITERIA = ["faithfulness", "citation_support", "coverage"]
COLORS = {"faithfulness": "#0969da", "citation_support": "#bf3989", "coverage": "#1a7f37"}


def kappas(prompt: str, split: str, labeler: str) -> dict[str, tuple[float, int]]:
    runs = latest_runs(prompt)
    _, rows = fetch(runs, labeler, split) if runs else (None, [])
    out = {}
    for c in CRITERIA:
        pairs = [(r[2], r[3]) for r in rows if r[0] == c]
        if pairs:
            out[c] = (weighted_kappa([p[0] for p in pairs], [p[1] for p in pairs]), len(pairs))
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--prompts", nargs="+", default=DEFAULT)
    parser.add_argument("--labeler", default="claude_draft_reviewed")
    parser.add_argument("--out", type=Path, default=ROOT / "results/agreement_curve.png")
    args = parser.parse_args()

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, split, title in ((axes[0], "test", "Test split"), (axes[1], "all", "All reports")):
        data = {p: kappas(p, split, args.labeler) for p in args.prompts}
        n = max((v[1] for d in data.values() for v in d.values()), default=0)
        xs = range(len(args.prompts))
        for c in CRITERIA:
            ys = [data[p].get(c, (math.nan, 0))[0] for p in args.prompts]
            ax.plot(xs, ys, marker="o", label=c.replace("_", " "), color=COLORS[c])
        ax.set_xticks(list(xs))
        ax.set_xticklabels([LABELS.get(p, p) for p in args.prompts])
        ax.set_title(f"{title} (n={n})")
        ax.set_ylim(-0.2, 1.0)
        ax.axhline(0, color="#999", linewidth=0.8)
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("weighted kappa vs labels")
    axes[1].legend(loc="lower right")
    fig.suptitle("Judge agreement with labels by prompt version (safety omitted: no variance)", fontsize=11)
    fig.text(0.5, 0.005, "Labels: Claude drafts reviewed by Harsha. v2 and v3 were written after reading these reports.",
             ha="center", fontsize=8, color="#555")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    args.out.parent.mkdir(exist_ok=True)
    fig.savefig(args.out, dpi=130)
    print(f"saved {args.out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
