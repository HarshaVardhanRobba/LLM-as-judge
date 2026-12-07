# Testing

[← Back to README](../README.md)

## Offline tests

```bash
uv run pytest -q
```

Last run (2026-12-07): **14 passed**. `litellm.completion` and the prompt lookup are faked, so no keys, network or
database are needed.

| File | Cases | Covers |
|---|---|---|
| `tests/test_schemas.py` | 5 | a valid reply parses; scores 0 and 4, a missing criterion and extra fields are rejected |
| `tests/test_prompt_fill.py` | 4 | placeholders filled, JSON braces kept, item text not expanded again, unknown placeholder fails |
| `tests/test_judge.py` | 5 | valid reply, invalid then valid, three invalid replies, schema choice, rejected temperature |

Not covered: `register_prompt.py`, the database lookup, the smoke script and the SQL schema.

## Smoke script

```bash
uv run python -m scripts.smoke_judge
```

Needs the database running, `judge_v1` registered and a provider key. It makes real model calls and writes nothing.

- Reads `data/raw/rag_outputs.jsonl`, else `graph-rag-output/raw/rag_outputs.jsonl`.
- Picks 5 rows: adversarial or empty-context rows first, then one per route (graph, vector, both), then the rest.
- Prints each question, the first 300 characters of context, the answer, and each criterion's score and reasoning.
- Ends with total cost and the number of retries.

### Last recorded run (2026-12-06)

| | |
|---|---|
| Model | `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` |
| Prompt | `judge_v1` (the older rubric, which ignores citations) |
| Rows | 5, all in the `easy` bucket: 1 graph, 3 vector, 1 both |
| Scores | 19 of 20 were 3; one Completeness was 2 |
| Retries | 0 |
| Time per row | 15.7 to 39.1 s |

This is a check that the pipeline runs, not a measure of the judge. The sample has no hard, adversarial, broken or
empty-context rows, and no human has labeled it. The printed cost of $0.0000 is not meaningful (see
[API.md](API.md#output)).
