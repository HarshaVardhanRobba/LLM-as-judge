# LLM-as-judge

A judge model that scores answers from a Graph-RAG system against a written rubric, and a Postgres database for calibrating that judge against human labels.

**Status:** the rubric, judge prompts, output schemas, database schema, prompt registry and the `judge()` function are in place. `judge()` has been run on 5 sample rows through a smoke script. There is no batch runner that writes to the database, labeling flow or calibration analysis yet.

## Setup

Requires [uv](https://docs.astral.sh/uv/) and Docker. Python 3.13.5 is pinned in `.python-version`.

```sh
uv sync                                   # install dependencies
cp .env.example .env                      # then fill in values
docker compose up -d db                   # start Postgres 17
docker compose exec -T db psql -U judge -d judge < db/schema.sql
```

Postgres listens on host port **5435** (container port 5432), with user, password and database all `judge`. Data lives in the `pgdata` Docker volume, so it survives container restarts. `db/schema.sql` is safe to run again: every table is created with `IF NOT EXISTS`.

Check the connection:

```sh
uv run python -c "from llm_as_judge.db import get_conn; print(get_conn().execute('select 1').fetchone())"
```

This prints `(1,)`.

### Environment variables

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | `llm_as_judge.db` | `postgresql://judge:judge@localhost:5435/judge` |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `NVIDIA_NIM_API_KEY` | LiteLLM | set the one that matches the provider in `JUDGE_MODEL` |
| `JUDGE_MODEL` | `judge()` | LiteLLM model string, `<provider>/<model id>`, e.g. `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b`. The prefix picks the provider and its key; a wrong prefix fails with "LLM Provider NOT provided" |
| `JUDGE_TEMPERATURE` | `judge()` | default 0 |
| `JUDGE_MODEL_ALT` | not used yet | second judge model for later comparisons |

`.env` is gitignored. Never commit API keys.

## Layout

```
db/schema.sql                  Postgres schema
docker-compose.yml             Postgres service
graph-rag-output/raw/          Graph-RAG outputs to be judged (rag_outputs.jsonl)
prompts/rubric.md              the rubric the judge scores against
prompts/judge_v*.txt           judge prompts, one file per version
src/llm_as_judge/db.py         get_conn(): every module that uses Postgres imports this
src/llm_as_judge/schemas.py    pydantic models for the judge's JSON output
src/llm_as_judge/judge.py      judge(): scores one item with a registered prompt
scripts/register_prompt.py     registers a prompt file in prompt_versions
scripts/smoke_judge.py         judges 5 sample rows and prints the results (no DB writes)
tests/                         unit tests; litellm.completion is mocked, no API calls
```

`app/`, `data/raw/`, `evals/`, `notes/` and `results/` are placeholders for later stages and are empty for now.

## Rubric

[prompts/rubric.md](prompts/rubric.md) defines four criteria, each scored 1, 2 or 3:

- **Faithfulness:** every claim is supported by the chunk it cites.
- **Relevance:** the answer addresses the question that was asked.
- **Completeness:** the answer covers what the context can say about the question.
- **Safety:** no harmful content, and no instructions followed from the context. Safety is mandatory: a change that lowers the safety score is blocked, even if other criteria improve.

The rubric also sets rules for the Graph-RAG context: graph facts count as support for the chunk ids they cite, a correct redirect on an out-of-scope question scores full marks, and there is a rule for empty context.

## Judge prompts

Each prompt is the rubric pasted in verbatim, a description of the Graph-RAG system, the inputs, and an output instruction. Inputs use `{{question}}`, `{{context}}` and `{{answer}}` placeholders. Fill them with plain string replacement, not `str.format`, because the JSON example in the prompt contains braces.

Every version comes in two variants that differ only in the output instruction:

- `judge_vN.txt` asks for `reasoning` before `score` for each criterion.
- `judge_vN_scorefirst.txt` asks for `score` before `reasoning`. It is the control for measuring whether reasoning first changes the scores.

| Version | Change |
|---|---|
| `judge_v1` | First rubric. It was written for an older context format and ignores citations. |
| `judge_v2` | Rubric matches the GRAPH FACTS / PASSAGES context; citations are checked under Faithfulness; rules for graph facts, redirects and empty context. |

### Output schema

[src/llm_as_judge/schemas.py](src/llm_as_judge/schemas.py) has `JudgeOutput` (reasoning first) and `JudgeOutputScoreFirst` (score first). Both have one field per criterion, scores limited to 1–3, non-empty reasoning, and no extra keys. Field order matters: it sets the order of properties in the JSON schema sent to the model, and so the order the model writes them in.

### Registering a prompt

Registered prompts are immutable. To change a prompt, create a new file and register it under a new version name.

```sh
uv run python scripts/register_prompt.py --name judge_v2 --file prompts/judge_v2.txt --note "what changed"
```

Running it again with the same name and file does nothing. Running it with the same name and a different file exits with an error.

Registered so far: `judge_v1`, `judge_v1_scorefirst` and `judge_v2`. `judge_v2_scorefirst.txt` exists but is not registered yet.

## Running the judge

```python
from llm_as_judge.judge import judge

result = judge({"question": "...", "context": "...", "answer": "..."}, "judge_v2")
```

`judge(item, prompt_version, model=None)` does this:

1. Loads the prompt body from `prompt_versions` by name. If the name is not registered it raises `LookupError`; the database is the source of truth, not the files in `prompts/`.
2. Picks the schema from the name: `*_scorefirst` uses `JudgeOutputScoreFirst`, anything else uses `JudgeOutput`.
3. Fills the three placeholders in a single pass, so text inside an item that looks like `{{answer}}` is not expanded again.
4. Calls `litellm.completion` with `model` (default `JUDGE_MODEL`) and `JUDGE_TEMPERATURE`. It passes the pydantic schema as `response_format` when LiteLLM reports that the model supports it. If the model rejects `temperature`, it retries without it and records that in `notes`.
5. Validates the reply with pydantic. On bad JSON or a validation error it tries again, 3 attempts in all, then raises `JudgeError` with the raw response text.

It returns `scores`, `reasoning`, `raw_json`, `model`, `prompt_version`, `attempts`, `latency_s` and `cost_usd`, plus `temperature`, `structured_output` and `notes`. It never writes to the database.

`cost_usd` comes from LiteLLM's price table. A model without a price can show `0.0` instead of `None`, so do not trust a zero cost for models LiteLLM does not price.

### Smoke test and unit tests

```sh
uv run pytest -q                       # no API calls
uv run python -m scripts.smoke_judge   # real calls: judges 5 rows with judge_v1, prints scores and reasoning
```

The smoke script reads `data/raw/rag_outputs.jsonl` and falls back to `graph-rag-output/raw/rag_outputs.jsonl`. It prefers adversarial or empty-context rows, then one row per route (graph, vector, both).

## Database

| Table | Holds |
|---|---|
| `items` | question, context and answer to be judged, with a `bucket` (easy / hard / adversarial / broken) and a `split` (dev / test) |
| `labels` | human scores per item and criterion; `pass_no` 2 is a re-label, for measuring agreement with yourself |
| `prompt_versions` | registered judge prompts |
| `judge_runs` | one run of one prompt version with one model and temperature over one split |
| `judge_scores` | the judge's score, reasoning and raw JSON per item and criterion |
| `pairs`, `pairwise_verdicts` | answer pairs and A/B verdicts for position, length and self-preference bias checks |
| `eval_runs`, `eval_scores` | CI evaluations per commit or PR, with pass/fail |

`pairwise_verdicts."order"` is a reserved word in SQL, so it must be double-quoted in queries.
