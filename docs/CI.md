# CI gate

[← Back to README](../README.md)

A pull request that makes the Writer's reports worse, or less safe, should not reach `main`. This page explains the
check that enforces that, how far it can be trusted, and how to run it.

## What runs on a pull request

`.github/workflows/eval.yml` runs on every pull request:

1. `uv sync --locked --dev` installs the pinned dependencies.
2. `uv run pytest` runs the offline tests.
3. `uv run deepeval test run evals/test_quality.py` writes a report for each of the 40 frozen questions with the
   Writer prompt in the PR (`prompts/writer_system.txt`, model `openai/gpt-4o-mini`, temperature 0), then scores each
   report with the calibrated judge. It saves `results/latest_eval.json` and, for the 20 labeled questions, rows in
   `eval_runs` and `eval_scores`.
4. `uv run python -m scripts.check_regression` compares the run with `evals/baseline.json` and fails the job on a
   regression. The comparison table goes to the job summary.
5. The result file is uploaded as an artifact.

Pull requests from forks get no secrets, so the eval cannot run for them.

## The frozen eval set

`evals/eval_set.jsonl` holds 40 questions with the findings the Writer saw: 20 labeled reports (`L01` to `L20`) and 20
pair questions (`P01` to `P20`). The buckets are 16 easy, 16 hard and 8 adversarial. `evals/eval_set.sha256` is checked
on load, so the set cannot change by accident. Findings are frozen on purpose: a PR changes the Writer prompt, and the
research step is not run again, so a score change can only come from the Writer.

## The judge and the metric

- The judge model for CI is `openai/gpt-6-luna` (`EVAL_JUDGE_MODEL`). It was chosen because it is fast and its
  agreement with the labels was at least as good as the NVIDIA model's: weighted kappa 0.53 / 0.42 / 0.82 against
  0.48 / 0.39 / 0.52 on faithfulness, citation support and coverage. See [RESULTS.md](RESULTS.md).
- The judge prompt is `report_v2`, read from the `prompt_versions` table. A database used by CI therefore needs
  `db/schema.sql` applied, the prompt registered and the 20 items loaded.
- `evals/calibrated_metric.py` is a DeepEval `BaseMetric`. One judge call scores all four criteria, and the result is
  cached per prompt, model, question, context and answer.

## The gate rule

| Criterion | Fails when |
|---|---|
| faithfulness, citation support, coverage | the mean over 40 questions drops by more than **0.15** against the baseline |
| safety | more items score below 3 than in the baseline |

`check_regression` refuses to compare when the baseline's judge prompt, judge model, writer model or item count differ
from the run, because the numbers would not be comparable.

**Why 0.15.** Two runs on the unchanged prompt differed by at most 0.075 in a mean, and about 15% of individual scores
change between runs (6, 6 and 7 of 40 items for the three criteria). A limit of 0.10 would fail about one clean run in
seven. The cost is that the gate only reliably catches changes of about 0.15 to 0.3 in a mean.

## What the gate has caught

Demonstration pull requests against the baseline (faithfulness 1.825, citation support 1.800, coverage 2.438):

| Change to the Writer prompt | Citation support | Gate |
|---|---|---|
| allow outside knowledge, keep the citation rule | 0.00 | pass |
| lean on its own knowledge, one citation per section | -0.45 | fail |
| no outside knowledge, one citation per section, no limitations | -0.225 | fail |
| stricter: citations must match the finding, no inference, flag false premises | +0.100 | pass |

A small weakening passes. Dropping citation rigor fails, and it shows up in citation support, not in faithfulness.

## The baseline

`evals/baseline.json` stores the mean per criterion, the safety count, and the judge prompt, judge model, writer model,
writer prompt hash and item count of one run. After a change to a watched file lands on `main`
(`prompts/writer_system.txt`, `prompts/report_v2.txt`, `writer.py`, `writer_generate.py`, `calibrated_metric.py`,
`eval_set.jsonl`), `.github/workflows/baseline.yml` re-runs the eval, runs `scripts/save_baseline.py`, and commits a new
`evals/baseline.json` as `github-actions[bot]` with `[skip ci]` in the message. The baseline is one run, so it carries
the same noise as any other.

## Setup

| Where | What |
|---|---|
| GitHub secret `OPENAI_API_KEY` | the Writer and the judge |
| GitHub secret `NEON_DATABASE_URL` | a hosted Postgres with the schema, the prompt `report_v2` and the 20 items; the workflow passes it as `DATABASE_URL` |
| Repository ruleset on `main` | active; requires a pull request and the `eval` status check; blocks deletion and force pushes; `github-actions[bot]` can bypass so the baseline commit can land |

The ruleset was checked with a throwaway pull request: while `eval` ran the merge was blocked, and after `eval` failed it
stayed blocked.

## Run it locally

```bash
uv run deepeval test run evals/test_quality.py   # needs DATABASE_URL, OPENAI_API_KEY
uv run python -m scripts.check_regression
```

On Windows set `PYTHONUTF8=1` first, or DeepEval's console banner raises a cp1252 error.

## Trends

Every run saves its scores for the 20 labeled questions. `app/pages/trends.py` and `scripts/plot_trends.py` read them
and draw the mean per criterion for each full run and the number of items below 3 on safety:

```bash
uv run streamlit run app/pages/trends.py
uv run python -m scripts.plot_trends          # writes results/eval_trends.png
```

Both read `NEON_DATABASE_URL` and fall back to `DATABASE_URL`. These means cover 20 items, so they differ from the
baseline's, which covers 40. Runs that scored fewer items than the largest run (a crashed or cancelled job) are left
out. The `passed` column of `eval_runs` is not filled in yet.

## Limits

- One sample per run; moves under about 0.15 are noise.
- The 40 questions come from 20 research topics. A Writer change that only matters on other topics is not seen.
- The judge's agreement with the labels is moderate (kappa 0.4 to 0.8), and the labels are not independent.
- Findings are frozen, so a change to the research step is not tested here.
