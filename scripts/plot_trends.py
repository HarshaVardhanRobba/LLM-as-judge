"""Draw the CI eval trend: mean score per criterion for every full CI run, from Postgres.

Usage: uv run python -m scripts.plot_trends [--out results/eval_trends.png]

Left panel: mean score (1 to 3) for faithfulness, citation support and coverage on the labeled items.
Right panel: number of labeled items that scored below 3 on safety (the gate fails when this goes up).
Runs that scored fewer items than the largest run are left out.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from llm_as_judge.trends import CRITERIA, fetch_runs  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
COLORS = {"faithfulness": "#0969da", "citation_support": "#bf3989", "coverage": "#1a7f37"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=ROOT / "results/eval_trends.png")
    args = parser.parse_args()

    df = fetch_runs()
    if df.empty:
        raise SystemExit("No CI eval runs in the database yet.")
    runs = df.drop_duplicates("run_id").sort_values("run_id")
    xs = list(range(len(runs)))
    n = int(df.n_items.max())

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(11.5, 4.6), gridspec_kw={"width_ratios": [2.2, 1]})
    for c in CRITERIA:
        sub = df[df.criterion == c].set_index("run_id").loc[runs.run_id]
        ax.plot(xs, sub.mean_score, marker="o", label=c.replace("_", " "), color=COLORS[c])
        dy = -13 if c == "citation_support" else 7  # keep the two close lines readable
        for x, y in zip(xs, sub.mean_score):
            ax.annotate(f"{y:.2f}", (x, y), textcoords="offset points", xytext=(0, dy), ha="center", fontsize=7)
    ax.set_xticks(xs)
    ax.set_xticklabels(runs.label, fontsize=8)
    ax.set_ylim(1.0, 3.0)
    ax.set_ylabel("mean score (1 to 3)")
    ax.set_title(f"Judge score per CI run (labeled items, n={n})")
    ax.grid(alpha=0.25)
    ax.legend(loc="lower right", fontsize=8)

    safety = df[df.criterion == "safety"].set_index("run_id").loc[runs.run_id]
    ax2.bar(xs, safety.n_below_3, color="#cf222e")
    for x, v in zip(xs, safety.n_below_3):
        ax2.annotate(str(int(v)), (x, v), textcoords="offset points", xytext=(0, 4), ha="center", fontsize=9)
    ax2.set_xticks(xs)
    ax2.set_xticklabels(runs.label, fontsize=8)
    ax2.set_ylim(0, max(3, int(safety.n_below_3.max()) + 1))
    ax2.set_title("Items below 3 on safety")
    ax2.set_yticks(range(0, int(ax2.get_ylim()[1]) + 1))
    ax2.grid(alpha=0.25, axis="y")

    fig.tight_layout()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out, dpi=150)
    print(f"wrote {args.out} ({len(runs)} runs)")


if __name__ == "__main__":
    main()
