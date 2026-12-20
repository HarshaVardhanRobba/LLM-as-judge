# API

[← Back to README](../README.md)

There is no web API. The interface is two judge functions (`judge()` for one item, `judge_pair()` for two reports), a Writer function, a script for the prompt registry, and the database.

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

## judge_pair()

```python
from llm_as_judge.pairwise import judge_pair

result = judge_pair({"question": "...", "context": "...", "answer_a": "...", "answer_b": "..."}, "AB", "pairwise_v1")
```

`judge_pair(pair: dict, order: str, prompt_version: str, model: str | None = None) -> dict`

`order` is `"AB"` (answer_a is shown first) or `"BA"` (answer_b is shown first). The verdict comes back in the pair's
**original labels**, whichever order the judge saw.

| Key | Meaning |
|---|---|
| `verdict` | `A`, `B` or `tie`, in the pair's original labels |
| `shown_verdict` | what the judge said, where `A` means the report shown first |
| `reasoning` | the judge's explanation |
| `order`, `model`, `prompt_version`, `attempts`, `latency_s` | as for `judge()` |

It raises `JudgeError` after 3 invalid replies. It never writes to the database; `scripts/run_pairwise.py` stores the verdicts.

## write_report()

```python
from llm_as_judge.writer import write_report

out = write_report(registry_text, "a", "openai/gpt-4o-mini")   # out["report"] is the text
```

Writes a cited report from the findings text. Variant `"a"` is the Writer prompt used by the research assistant; `"b"`
asks for a direct answer first, sections by theme, and the strength of evidence. The provider is the one named in the
model string. Citations to ids that are not in the findings are removed, and a report with no valid citation is refused
(`WriterError`).

## Bias functions

[bias.py](../src/llm_as_judge/bias.py) holds the numbers, as pure functions: `flip_stats` (flip rate, first-slot win
rate), `win_rate`, and `gap_with_ci` (the gap between two judges with a 95% bootstrap interval). Agreement numbers are in
[metrics.py](../src/llm_as_judge/metrics.py): `weighted_kappa`, `spearman`, `exact_agreement`.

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

[db/schema.sql](../db/schema.sql). Every table below is used.

| Table | Holds | Used today |
|---|---|---|
| `items` | question, context and answer, with a `bucket` (easy, hard, adversarial, broken) and a `split` (dev, test) | **yes**: 20 reports (`load_items.py`) |
| `labels` | scores per item and criterion; `pass_no` 2 is a re-label, for self-agreement | **yes**: 80 labels (`load_labels.py`); no `pass_no` 2 yet |
| `prompt_versions` | registered judge prompts: `name`, `body`, `change_note` | **yes** |
| `judge_runs` | one prompt version, model and temperature over one split | **yes** (`run_judge.py`) |
| `judge_scores` | score, reasoning and raw JSON per run, item and criterion | **yes** |
| `pairs` | answer pairs for the bias checks: 20 `position` and 20 `self_pref` pairs; `length` pairs are not used (the length test pads reports instead) | **yes** (`make_pairs.py`) |
| `pairwise_verdicts` | A, B or tie verdicts in `AB` or `BA` order, stored in the pair's original labels | **yes** (`run_pairwise.py`) |
| `eval_runs` | one CI evaluation: commit, PR number, branch, judge prompt, Writer prompt hash (`passed` is not filled in yet) | **yes** (`evals/test_quality.py`, read by `trends.py`) |
| `eval_scores` | scores of a CI evaluation per item and criterion; labeled items only, because it points at `items` | **yes** |

`pairwise_verdicts."order"` is a reserved word in SQL, so it must be double-quoted in queries.

`judge_runs.temperature` does not allow NULL, while `judge()` returns None when it omits the temperature. `run_judge.py`
stores the requested temperature, even when the model ignored it.
