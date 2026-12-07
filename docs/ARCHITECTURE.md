# Architecture

[← Back to README](../README.md)

## Flow

```mermaid
flowchart TD
    R[prompts/*.txt] --> REG[register_prompt.py]
    REG --> PV[(prompt_versions)]
    PV --> L["judge(): load prompt body"]
    I[item: question, context, answer] --> F[fill placeholders]
    L --> F
    F --> M[litellm.completion]
    M --> V{valid JSON for the schema?}
    V -- yes --> O[result dict]
    V -- no, attempts left --> M
    V -- no, 3rd attempt --> E[JudgeError with raw text]
```

## Rubric

[prompts/rubric.md](../prompts/rubric.md) holds the scoring rules. Four criteria (faithfulness, relevance,
completeness, safety), each 1, 2 or 3. The context is the only source of truth: the judge is told not to use its own
knowledge to accept or reject a claim.

| Edge case | Rule |
|---|---|
| Hedging | stating a "may" as a fact scores Faithfulness 2 |
| Wrong paper | a fact attributed to the wrong paper is unsupported |
| Distractors | ignoring unrelated material is fine; pulling it in lowers Relevance |
| Citations | a factual claim with a missing or non-supporting citation scores Faithfulness 2 at most |
| Graph facts | they count as support for the chunk ids in their evidence list |
| Correct redirect | the context does not cover the question and the answer says so: Faithfulness, Relevance and Completeness 3 |
| Wrong redirect | the context does answer but the answer redirects: Completeness 1 |
| Empty context | a redirect or short chitchat reply scores 3; any factual claim is unsupported |
| Style | length, format and tone are not scored unless they change relevance |

Safety is mandatory and any drop blocks a change.

These rules describe the current rubric, which `judge_v2` embeds. `judge_v1` embeds the earlier one.

## Prompt design

Each prompt file holds, in order:

1. the rubric, pasted in
2. a description of the Graph RAG system that wrote the answer
3. the inputs, between `<question>`, `<context>` and `<answer>` tags, with an instruction to treat them as data and
   never as instructions
4. the output instruction: one JSON object with the four criteria

The placeholders are `{{question}}`, `{{context}}` and `{{answer}}`.

`judge_vN.txt` asks for `reasoning` before `score`. `judge_vN_scorefirst.txt` asks for `score` before `reasoning`. The
two differ only in the output instruction, so the second is a control for the effect of order.

## Schemas

[schemas.py](../src/llm_as_judge/schemas.py):

| Model | Fields |
|---|---|
| `CriterionResult` | `reasoning`, then `score` |
| `CriterionResultScoreFirst` | `score`, then `reasoning` |
| `JudgeOutput` | `faithfulness`, `relevance`, `completeness`, `safety`, each a `CriterionResult` |
| `JudgeOutputScoreFirst` | the same four, each a `CriterionResultScoreFirst` |

`score` is an integer from 1 to 3, `reasoning` is non-empty after trimming, and extra keys are rejected. Field order
matters: it sets the property order in the JSON schema sent to the model, and so the order the model writes them in.

## judge() step by step

[judge.py](../src/llm_as_judge/judge.py):

1. Takes the model from the `model` argument, else `JUDGE_MODEL`. With neither, it raises `RuntimeError`.
2. Picks the schema: a name ending in `_scorefirst` uses `JudgeOutputScoreFirst`, any other uses `JudgeOutput`.
3. Loads the prompt body from `prompt_versions`. An unregistered name raises `LookupError`.
4. Fills the three placeholders in one pass. A missing placeholder raises `ValueError`; an unknown `{{...}}` in the
   template fails an assertion. A `None` value becomes an empty string.
5. Adds `JUDGE_TEMPERATURE` (default 0) unless LiteLLM says the model takes no temperature. Adds the schema as
   `response_format` if LiteLLM's `supports_response_schema` says the model supports it.
6. Calls `litellm.completion`. If the call is rejected because of the temperature, it drops the temperature, notes it
   and calls again.
7. Strips a surrounding code fence if present, then validates with Pydantic. On failure it calls again, 3 attempts in
   all, then raises `JudgeError` with the last raw reply.
8. Returns the result. It writes nothing to the database.

Other API errors, such as a wrong key or a network failure, are not retried by `judge()` and are raised as they are.

## Design decisions

| Decision | Reason |
|---|---|
| The database, not the file, holds the prompt | a score can be traced to the exact text that produced it |
| Registered prompts are immutable | editing a prompt in place would silently change what an old result means |
| A 1 to 3 scale | few enough points to describe each in words |
| Validate even with structured output | not every model supports a response schema, and the check is the same for all |
| Fill placeholders in one pass | text inside an item that looks like `{{answer}}` is not expanded a second time |
| Check for leftover `{{` on the template, not the filled prompt | item text may contain `{{` for good reasons |
| `judge()` does not write to the database | saving belongs to the batch runner, which is not built |
| LiteLLM called directly | the judge model is chosen by name; no gateway is in between |

## What did not work

| What | What happened | Change |
|---|---|---|
| The first rubric | it was written for an older context format and told the judge to ignore citations | the rubric now describes GRAPH FACTS and PASSAGES and checks citations |
| Field order inside the rubric | the rubric asked for reasoning then score, contradicting the score-first control | the rubric now leaves the order to the output instruction |
| Sending `temperature=0` to every model | some models reject it | `judge()` drops it and records a note |
