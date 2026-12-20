"""CI eval trends: how the judge's scores moved from run to run.

Run: uv run streamlit run app/pages/trends.py
Reads eval_runs and eval_scores from NEON_DATABASE_URL (or DATABASE_URL).
"""

import streamlit as st

from llm_as_judge.trends import CRITERIA, fetch_runs

st.set_page_config(page_title="CI eval trends", layout="wide")
st.title("CI eval trends")
st.caption(
    "Mean judge score on the labeled items for every CI run. The CI gate itself uses all 40 frozen questions, "
    "so these means differ from evals/baseline.json."
)

include_partial = st.checkbox("Include runs that scored fewer items (crashed or cancelled jobs)", value=False)
try:
    df = fetch_runs(only_full=not include_partial)
except Exception as exc:  # no URL, no network, tables missing
    st.error(f"Could not read the eval runs: {exc}")
    st.stop()

if df.empty:
    st.info("No CI eval runs saved yet. Open a PR and let the eval workflow finish.")
    st.stop()

runs = df.drop_duplicates("run_id").sort_values("run_id")
order = [lbl.replace("\n", " ") for lbl in runs.label]
df["run"] = df.label.str.replace("\n", " ")
means = df[df.criterion.isin(CRITERIA)].pivot(index="run", columns="criterion", values="mean_score").loc[order]

st.subheader("Mean score per criterion (1 to 3)")
st.line_chart(means)

st.subheader("Items below 3 on safety")
safety = df[df.criterion == "safety"].set_index("run")["n_below_3"].loc[order]
st.bar_chart(safety)

st.subheader("Runs")
table = runs[["run_id", "label", "branch", "created_at", "n_items"]].copy()
table["label"] = table.label.str.replace("\n", " ")
st.dataframe(table, hide_index=True)
