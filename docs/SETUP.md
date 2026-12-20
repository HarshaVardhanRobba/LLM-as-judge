# Setup

[← Back to README](../README.md)

The numbered steps, with Windows, Linux and macOS commands, are in the
[README](../README.md#setup-info). This page covers configuration and problems.

## Requirements

| Tool | Notes |
|---|---|
| [uv](https://docs.astral.sh/uv/) | manages the virtual environment and dependencies |
| Docker with Compose | runs Postgres 17 |
| Python 3.13.5 | pinned in `.python-version` |

## Environment variables

`.env` is loaded by `llm_as_judge.db`. It is gitignored. Never commit API keys.

| Variable | Used by | Notes |
|---|---|---|
| `DATABASE_URL` | `llm_as_judge.db` | `postgresql://judge:judge@localhost:5435/judge` |
| `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `NVIDIA_NIM_API_KEY` | LiteLLM | set the one that matches the provider in `JUDGE_MODEL` |
| `JUDGE_MODEL` | `judge()` | LiteLLM model string, `<provider>/<model id>`. The prefix picks the provider and its key |
| `JUDGE_TEMPERATURE` | `judge()` | default 0 |
| `NEON_DATABASE_URL` | `llm_as_judge.trends`, CI | the hosted Postgres that CI writes eval runs to. The trends page and chart read it first and fall back to `DATABASE_URL` |
| `EVAL_JUDGE_MODEL`, `EVAL_WRITER_MODEL` | `evals/`, CI | the CI judge (`openai/gpt-6-luna`) and Writer (`openai/gpt-4o-mini`). See [CI.md](CI.md) |
| `JUDGE_MODEL_ALT` | `scripts/run_phase4.sh` | the OpenAI judge for the bias tests, for example `openai/gpt-6-luna`. Only models your key can use work: `gpt-6.2-luna` does not exist, `gpt-6-luna` does |

## Database

```bash
docker compose up -d db
```

| Setting | Value |
|---|---|
| Image | `postgres:17` |
| Host port | **5435** (container port 5432) |
| User, password, database | `judge`, `judge`, `judge` |
| Data | the `pgdata` Docker volume, kept across restarts |

These credentials are for local development only. `db/schema.sql` is safe to run again: every table is created with
`IF NOT EXISTS`. It does not change tables that already exist.

Check the connection (any OS):

```bash
uv run python -c "from llm_as_judge.db import get_conn; print(get_conn().execute('select 1').fetchone())"
```

This prints `(1,)`.

## Running the experiments

After the database is up, the schema is loaded and the prompts are registered (see the README):

```bash
# calibration on the 20 reports
uv run python -m scripts.load_items && uv run python -m scripts.load_labels
uv run python -m scripts.run_judge --prompt report_v2
uv run python -m scripts.agreement --prompt report_v2

# bias tests: builds the pairs, then runs every judge pass and every result script
bash scripts/run_phase4.sh
```

`run_phase4.sh` makes hundreds of model calls and, with a slow provider, took more than an hour. The NVIDIA calls are the
slow part. `run_pairwise.py` skips verdicts that already exist, so it can be run again after a crash.

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| `LLM Provider NOT provided` | `JUDGE_MODEL` has no provider prefix LiteLLM knows | use for example `nvidia_nim/...`, not `nvidia/...` |
| `Missing Anthropic API Key` (or similar) | the key for that provider is empty | fill it in `.env` |
| `Prompt version '...' is not registered` | the prompt is not in this database | register it with `scripts/register_prompt.py` |
| `... is already registered with a different body` | the file changed after registration | register the new text under a new name |
| `DATABASE_URL is not set` | no `.env`, or the line is missing | copy `.env.example` to `.env` |
| `Incorrect API key provided` (OpenAI) | the key in `.env` is wrong or expired | put a valid `OPENAI_API_KEY` in `.env` |
| `The model ... does not exist or you do not have access to it` | the model name is wrong for your key | list the models your key can use, then change `JUDGE_MODEL_ALT` |
| `Nvidia_nimException - Connection error` | a long NVIDIA call was dropped | the call fails and is not retried by the pairwise runner; run the script again, it skips finished calls |
