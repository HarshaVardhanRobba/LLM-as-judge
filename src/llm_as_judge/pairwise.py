"""Pairwise judge: show two reports for one question and ask which is better.

judge_pair() loads the prompt from prompt_versions, fills it, calls the model through LiteLLM and
validates the reply. It never writes to the database. The verdict is returned in the pair's original
labels (A = pair.answer_a), whichever order the reports were shown in.
"""

import json
import os
import re
import time
from typing import Literal

import litellm
from pydantic import BaseModel, ConfigDict, ValidationError

from llm_as_judge.judge import JudgeError, _accepts_temperature, _parse, load_prompt_body

MAX_ATTEMPTS = 3
_PLACEHOLDER_RE = re.compile(r"\{\{(question|context|answer_a|answer_b)\}\}")


class PairwiseOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reasoning: str
    verdict: Literal["A", "B", "tie"]


def fill_pairwise(body: str, question: str, context: str, first: str, second: str) -> str:
    """Fill the four placeholders in one pass. `first` is shown as Report A, `second` as Report B."""
    values = {"question": question, "context": context or "", "answer_a": first, "answer_b": second}
    for name in values:
        if f"{{{{{name}}}}}" not in body:
            raise ValueError(f"Prompt body has no {{{{{name}}}}} placeholder.")
    return _PLACEHOLDER_RE.sub(lambda m: values[m.group(1)], body)


def to_original_label(shown_verdict: str, order: str) -> str:
    """Map the verdict the judge gave (A = shown first) back to the pair's labels."""
    if shown_verdict == "tie" or order == "AB":
        return shown_verdict
    return "B" if shown_verdict == "A" else "A"


def judge_pair(pair: dict, order: str, prompt_version: str, model: str | None = None) -> dict:
    """Judge one pair (keys: question, context, answer_a, answer_b) in order "AB" or "BA"."""
    if order not in ("AB", "BA"):
        raise ValueError("order must be 'AB' or 'BA'")
    model = model or os.environ.get("JUDGE_MODEL")
    if not model:
        raise RuntimeError("No model: pass model= or set JUDGE_MODEL.")
    first, second = (pair["answer_a"], pair["answer_b"]) if order == "AB" else (pair["answer_b"], pair["answer_a"])
    prompt = fill_pairwise(load_prompt_body(prompt_version), pair["question"], pair["context"], first, second)

    kwargs: dict = {"model": model, "messages": [{"role": "user", "content": prompt}]}
    if _accepts_temperature(model):
        kwargs["temperature"] = float(os.environ.get("JUDGE_TEMPERATURE", "0"))
    raw_text, last_error = "", None
    start = time.perf_counter()
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = litellm.completion(**kwargs)
        except litellm.UnsupportedParamsError as exc:
            if "temperature" not in kwargs:
                raise
            del kwargs["temperature"]
            response = litellm.completion(**kwargs)
        raw_text = response.choices[0].message.content or ""
        try:
            parsed = _parse(raw_text, PairwiseOutput)
        except (json.JSONDecodeError, ValidationError, ValueError) as exc:
            last_error = exc
            continue
        return {
            "verdict": to_original_label(parsed.verdict, order),
            "shown_verdict": parsed.verdict,
            "reasoning": parsed.reasoning,
            "order": order,
            "model": model,
            "prompt_version": prompt_version,
            "attempts": attempt,
            "latency_s": time.perf_counter() - start,
        }
    raise JudgeError(
        f"Pairwise output invalid after {MAX_ATTEMPTS} attempts (model={model}). Last error: {last_error}\n"
        f"Raw response:\n{raw_text}"
    )
