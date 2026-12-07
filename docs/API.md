# API

[← Back to README](../README.md)

There is no web API. The interface is one Python function, one script for the prompt registry, and the database.

## judge()

```python
from llm_as_judge.judge import judge

result = judge({"question": "...", "context": "...", "answer": "..."}, "judge_v2")
```

`judge(item: dict, prompt_version: str, model: str | None = None) -> dict`

### Inputs

| Argument | Meaning |
|---|---|
| `item` | dict with `question`, `context` and `answer`; other keys are ignored |
| `prompt_version` | a name registered in `prompt_versions` |
| `model` | LiteLLM model string; defaults to `JUDGE_MODEL` |

### Output

| Key | Type | Meaning |
|---|---|---|
| `scores` | dict | criterion to int, 1 to 3 |
| `reasoning` | dict | criterion to str |
| `raw_json` | dict | the validated reply |
| `model` | str | model string used |
| `prompt_version` | str | prompt name used |
| `attempts` | int | 1 to 3 |
| `latency_s` | float | time across all attempts |
| `cost_usd` | float or None | from LiteLLM's cost helper, for the successful attempt only |
| `temperature` | float or None | None when it was omitted |
| `structured_output` | bool | whether a response schema was sent |
| `notes` | list of str | for example, that temperature was omitted |

**Do not rely on `cost_usd` yet.** Failed attempts are not added to it. A model missing from LiteLLM's price table can
come back as `0.0` instead of `None`, as `nvidia_nim/nvidia/nemotron-3-ultra-550b-a55b` did.

### Errors

| Exception | When |
|---|---|
| `LookupError` | the prompt version is not registered |
| `RuntimeError` | no model, or `DATABASE_URL` is not set |
| `ValueError`, `AssertionError` | the prompt body has a missing or unknown placeholder |
| `KeyError` | `item` lacks `question`, `context` or `answer` |
| `JudgeError` | no valid reply after 3 attempts; the message includes the raw text |
| LiteLLM errors | authentication, network and other API failures |

## Prompt registry

```bash
uv run python scripts/register_prompt.py --name judge_v2 --file prompts/judge_v2.txt --note "what changed"
```

| Case | Result |
|---|---|
| New name | the prompt is stored |
| Same name, same text | nothing happens |
| Same name, different text | error, exit code 1 |
| Empty file | error, exit code 1 |

## Database

[db/schema.sql](../db/schema.sql). Only `prompt_versions` is read and written by code today; the other tables are
ready for stages that are not built.

| Table | Holds | Used today |
|---|---|---|
| `items` | question, context and answer, with a `bucket` (easy, hard, adversarial, broken) and a `split` (dev, test) | no |
| `labels` | human scores per item and criterion; `pass_no` 2 is a re-label, for self-agreement | no |
| `prompt_versions` | registered judge prompts: `name`, `body`, `change_note` | **yes** |
| `judge_runs` | one prompt version, model and temperature over one split | no |
| `judge_scores` | score, reasoning and raw JSON per run, item and criterion | no |
| `pairs` | answer pairs for `position`, `length` and `self_pref` bias checks | no |
| `pairwise_verdicts` | A, B or tie verdicts in `AB` or `BA` order | no |
| `eval_runs` | one CI evaluation per commit or PR, with pass or fail | no |
| `eval_scores` | scores of a CI evaluation per item and criterion | no |

`pairwise_verdicts."order"` is a reserved word in SQL, so it must be double-quoted in queries.

`judge_runs.temperature` does not allow NULL, while `judge()` returns None when it omits the temperature. The batch
runner will have to handle that.
