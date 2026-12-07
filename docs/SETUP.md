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
| `JUDGE_MODEL_ALT` | not used yet | second judge model for later comparisons |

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

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| `LLM Provider NOT provided` | `JUDGE_MODEL` has no provider prefix LiteLLM knows | use for example `nvidia_nim/...`, not `nvidia/...` |
| `Missing Anthropic API Key` (or similar) | the key for that provider is empty | fill it in `.env` |
| `Prompt version '...' is not registered` | the prompt is not in this database | register it with `scripts/register_prompt.py` |
| `... is already registered with a different body` | the file changed after registration | register the new text under a new name |
| `DATABASE_URL is not set` | no `.env`, or the line is missing | copy `.env.example` to `.env` |
