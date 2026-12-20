"""Read CI eval runs from Postgres for the trends page and the trends chart.

CI saves one row per run in eval_runs and one row per (item, criterion) in eval_scores, labeled items only.
Reads NEON_DATABASE_URL (where CI writes) and falls back to DATABASE_URL.
"""

import os

import pandas as pd
import psycopg
from dotenv import load_dotenv

load_dotenv()

CRITERIA = ["faithfulness", "citation_support", "coverage"]
SQL = """
SELECT r.id AS run_id, r.git_sha, r.pr_number, r.branch, r.created_at,
       s.criterion, AVG(s.score)::float AS mean_score, COUNT(DISTINCT s.item_id) AS n_items,
       COUNT(*) FILTER (WHERE s.score < 3) AS n_below_3
FROM eval_runs r JOIN eval_scores s ON s.eval_run_id = r.id
WHERE s.score IS NOT NULL
GROUP BY r.id, s.criterion
ORDER BY r.id, s.criterion
"""


def database_url() -> str:
    url = os.environ.get("NEON_DATABASE_URL") or os.environ.get("DATABASE_URL")
    if not url:
        raise RuntimeError("Set NEON_DATABASE_URL (or DATABASE_URL) to read the CI eval runs.")
    return url


def run_label(pr_number, branch: str, git_sha: str) -> str:
    """A short x-axis label: the PR number or branch, then the first 7 characters of the commit."""
    where = f"PR {int(pr_number)}" if pr_number == pr_number and pr_number else branch  # NaN != NaN
    return f"{where}\n{git_sha[:7]}"


def fetch_runs(only_full: bool = True) -> pd.DataFrame:
    """One row per (run, criterion): mean score, items scored, items below 3.

    Runs where fewer items were scored than in the largest run (a crashed or cancelled job) are dropped
    when only_full is True, because their means are not comparable.
    """
    with psycopg.connect(database_url()) as conn:
        df = pd.DataFrame(conn.execute(SQL).fetchall(), columns=[d.name for d in conn.execute(SQL).description])
    if df.empty:
        return df
    df["label"] = [run_label(p, b, g) for p, b, g in zip(df.pr_number, df.branch, df.git_sha)]
    if only_full:
        df = df[df.groupby("run_id").n_items.transform("max") == df.n_items.max()]
    return df.reset_index(drop=True)
