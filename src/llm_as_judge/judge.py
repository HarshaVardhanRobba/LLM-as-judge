"""Run the LLM judge on one item.

judge() loads the prompt from the prompt_versions table (the DB is the source of truth),
fills it, calls the model through LiteLLM, and validates the reply with pydantic.
It never writes to the database.
"""

import json
import os
import re
import time

import litellm
from pydantic import BaseModel, ValidationError

from llm_as_judge.db import get_conn
from llm_as_judge.schemas import (
    JudgeOutput,
    JudgeOutputScoreFirst,
    ReportJudgeOutput,
    ReportJudgeOutputScoreFirst,
)

MAX_ATTEMPTS = 3
_PLACEHOLDERS = ("question", "context", "answer")
_PLACEHOLDER_RE = re.compile(r"\{\{(question|context|answer)\}\}")


class JudgeError(RuntimeError):
    """The judge failed to produce a valid result. The message includes the raw response text."""


def load_prompt_body(prompt_version: str) -> str:
    """Return the body registered under prompt_version; raise LookupError if it is not registered."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT body FROM prompt_versions WHERE name = %s", (prompt_version,)
        ).fetchone()
    if row is None:
        raise LookupError(
            f"Prompt version '{prompt_version}' is not registered in prompt_versions. "
            "Register it with scripts/register_prompt.py."
        )
    return row[0]


def schema_for(prompt_version: str) -> type[BaseModel]:
    """Pick the output schema from the version name.

    Names starting with "report_" are research-report prompts (faithfulness, citation_support,
    coverage, safety). Names ending in "_scorefirst" ask for the score before the reasoning.
    """
    score_first = prompt_version.endswith("_scorefirst")
    if prompt_version.startswith("report_"):
        return ReportJudgeOutputScoreFirst if score_first else ReportJudgeOutput
    return JudgeOutputScoreFirst if score_first else JudgeOutput


def criteria_for(schema: type[BaseModel]) -> tuple[str, ...]:
    return tuple(schema.model_fields)


def fill_prompt(body: str, item: dict) -> str:
    """Fill {{question}}, {{context}}, {{answer}} in one pass.

    One pass (not chained str.replace) so text inside an item that looks like a
    placeholder is never expanded a second time. Braces elsewhere in the prompt are untouched.
    """
    values = {name: item[name] if item[name] is not None else "" for name in _PLACEHOLDERS}
    missing = [n for n in _PLACEHOLDERS if f"{{{{{n}}}}}" not in body]
    if missing:
        raise ValueError(f"Prompt body has no {{{{{missing[0]}}}}} placeholder.")
    # The check runs on the template, not the filled text: item text may legitimately contain "{{".
    leftover = _PLACEHOLDER_RE.sub("", body)
    assert "{{" not in leftover, "Prompt body has an unknown {{...}} placeholder."
    return _PLACEHOLDER_RE.sub(lambda m: str(values[m.group(1)]), body)


def _accepts_temperature(model: str) -> bool:
    try:
        params = litellm.get_supported_openai_params(model=model)
    except Exception:
        return True  # unknown model: try it; the provider will say if it objects
    return params is None or "temperature" in params


def _supports_schema(model: str) -> bool:
    try:
        return bool(litellm.supports_response_schema(model=model))
    except Exception:
        return False


def _parse(text: str, schema: type[BaseModel]) -> BaseModel:
    text = text.strip()
    # Tolerate a ```json fence; the prompt asks for bare JSON.
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    return schema.model_validate_json(text)


def judge(item: dict, prompt_version: str, model: str | None = None) -> dict:
    """Judge one item (keys: question, context, answer) with a registered prompt version."""
    model = model or os.environ.get("JUDGE_MODEL")
    if not model:
        raise RuntimeError("No model: pass model= or set JUDGE_MODEL.")
    schema = schema_for(prompt_version)
    prompt = fill_prompt(load_prompt_body(prompt_version), item)

    kwargs: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    notes: list[str] = []
    temperature = float(os.environ.get("JUDGE_TEMPERATURE", "0"))
    if _accepts_temperature(model):
        kwargs["temperature"] = temperature
    else:
        temperature = None
        notes.append(f"model {model} does not accept temperature; omitted")
    structured = _supports_schema(model)
    if structured:
        kwargs["response_format"] = schema

    raw_text = ""
    last_error: Exception | None = None
    cost = None
    start = time.perf_counter()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = litellm.completion(**kwargs)
        except litellm.UnsupportedParamsError as exc:
            # Some models list temperature as supported but reject the value (e.g. only 1).
            if "temperature" not in kwargs or "temperature" not in str(exc):
                raise
            del kwargs["temperature"]
            temperature = None
            notes.append(f"model {model} rejected temperature: {exc}".split(". To drop")[0])
            response = litellm.completion(**kwargs)
        raw_text = response.choices[0].message.content or ""
        try:
            parsed = _parse(raw_text, schema)
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = exc
            continue
        try:
            cost = litellm.completion_cost(completion_response=response)
        except Exception:
            cost = None
        latency = time.perf_counter() - start
        return {
            "scores": {c: getattr(parsed, c).score for c in criteria_for(schema)},
            "reasoning": {c: getattr(parsed, c).reasoning for c in criteria_for(schema)},
            "raw_json": parsed.model_dump(),
            "model": model,
            "prompt_version": prompt_version,
            "attempts": attempt,
            "latency_s": latency,
            "cost_usd": cost,
            "temperature": temperature,
            "structured_output": structured,
            "notes": notes,
        }
    raise JudgeError(
        f"Judge output invalid after {MAX_ATTEMPTS} attempts "
        f"(model={model}, prompt={prompt_version}). Last error: {last_error}\n"
        f"Raw response:\n{raw_text}"
    )
