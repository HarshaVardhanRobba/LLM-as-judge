# Contributing

Thanks for taking a look. The project is in progress; issues and pull requests are welcome.

## Development setup

```bash
uv sync
uv run pytest -q
```

The tests run offline. To run the judge itself, see the [setup steps](README.md#setup-info).

## Before you open a pull request

- `uv run pytest -q` passes.
- New behaviour has a test, with model calls faked.
- A registered prompt is never edited. Add a new version file and register it under a new name.
- No secrets in commits. `.env` is gitignored; add new settings to `.env.example` and to
  [docs/SETUP.md](docs/SETUP.md).
- Do not write a result that was not measured. Update [docs/RESULTS.md](docs/RESULTS.md) with the measurement and its
  date.

## Reporting a bug

Open an issue with the prompt version, the model string and the error message. If the reply was invalid, include the
raw text from `JudgeError`. Remove anything private first.
