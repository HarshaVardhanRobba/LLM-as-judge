# Testing

[← Back to README](../README.md)

## Offline tests

```bash
uv run pytest -q
```

Last run (2026-12-20): **42 passed**. `litellm.completion` and the prompt lookup are faked, so no keys, network or
database are needed.

| File | Cases | Covers |
|---|---|---|
| `tests/test_schemas.py` | 7 | a valid reply parses; scores 0 and 4, a missing criterion and extra fields are rejected; the report schemas use the report criteria and reject the Graph RAG ones |
| `tests/test_prompt_fill.py` | 4 | placeholders filled, JSON braces kept, item text not expanded again, unknown placeholder fails |
| `tests/test_judge.py` | 7 | valid reply, invalid then valid, three invalid replies, schema choice, rejected temperature, report prompts use report criteria |
| `tests/test_metrics.py` | 5 | weighted kappa, Spearman and exact agreement, undefined cases return NaN, the dev/test split is stable and stratified |
| `tests/test_build_prompt.py` | 4 | the prompt builder reproduces the registered `report_v1` files exactly, v2 and v3 match their sources, every report prompt has exactly the three placeholders, v3 adds examples and v2 does not |
| `tests/test_check_regression.py` | 4 | the CI regression check: a drop larger than 0.15 fails, a smaller one passes, more safety items below 3 fail, a different judge or item count is refused |
| `tests/test_trends.py` | 2 | the run labels on the trends chart: PR number and short commit, or the branch when there is no PR |
| `tests/test_bias.py` | 9 | flip rate (A against B counts 1, a tie counts 0.5), first-slot win rate, win rate, gap with an interval, mapping a verdict back to the pair's labels, the pairwise placeholders filled in one pass, citation cleaning and report rendering in the Writer |

Not covered: `register_prompt.py`, the database lookup, `run_judge.py`, `run_pairwise.py`, the experiment scripts that
read the database, the real model calls, and the SQL schema. The experiment scripts were checked by running them.

## Smoke script

```bash
uv run python -m scripts.smoke_judge
uv run python -m scripts.smoke_judge --prompt report_v2 --data data/raw/reports.jsonl --rows 5
```

Needs the database running, the prompt registered and a provider key. It makes real model calls and writes nothing.

- Without arguments it reads `data/raw/rag_outputs.jsonl`, else `graph-rag-output/raw/rag_outputs.jsonl`, and judges 5 Graph RAG rows with `judge_v1`.
- With `--prompt report_v...` it judges reports (the `report` field is the answer).
- Picks rows with adversarial or empty-context rows first, then a spread, then the rest.
- Prints each question, the first 300 characters of context, the answer, and each criterion's score and reasoning.
- Ends with total cost and the number of retries.

### First recorded run (2026-12-06, Graph RAG rows)

| | |
|---|---|
| Model | `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` |
| Prompt | `judge_v1` (the older rubric, which ignores citations) |
| Rows | 5, all in the `easy` bucket: 1 graph, 3 vector, 1 both |
| Scores | 19 of 20 were 3; one Completeness was 2 |
| Retries | 0 |
| Time per row | 15.7 to 39.1 s |

This is a check that the pipeline runs, not a measure of the judge. The printed cost of $0.0000 is not meaningful (see
[API.md](API.md#output)).

## Experiment runs

The numbers in [RESULTS.md](RESULTS.md) come from these scripts, run once each against the real database and models.
They are not part of the offline suite, because they need keys, the database and, for the bias tests, minutes to hours
of model time.

| Script | What it checks |
|---|---|
| `scripts/run_judge.py` then `scripts/agreement.py` | judge scores against the labels, per criterion |
| `scripts/compare_prompts.py`, `scripts/disagreements.py` | prompt versions side by side, and where judge and label differ on `dev` items |
| `scripts/make_pairs.py`, `scripts/run_pairwise.py`, `scripts/position_bias.py` | position bias |
| `scripts/self_preference.py` | self-preference between two writer families |
| `scripts/length_bias.py` | length bias by padding and re-judging |
| `uv run deepeval test run evals/test_quality.py`, `scripts/check_regression.py` | the CI gate; runs on every pull request, see [CI.md](CI.md) |
| `scripts/plot_trends.py` | draws `results/eval_trends.png` from the saved CI runs |

A re-run of a judge is not guaranteed to give the same scores: 2 of 15 scores changed when 5 reports were scored twice.
