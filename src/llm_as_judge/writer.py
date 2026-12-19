"""Write a research report from frozen findings, with a chosen Writer prompt and model.

The findings text (the "registry") is exactly what the MARA Writer received, so only the Writer prompt
or the Writer model changes between two reports. The model is called through LiteLLM with the
provider named in the model string, so a gateway cannot swap one model family for another.
"""

import json
import re

import litellm
from pydantic import BaseModel, ConfigDict, Field, ValidationError

# Copied from the MARA Writer (src/agents.py). Variant "a" is what MARA uses.
WRITER_SYSTEM_A = """You write a research report using ONLY the numbered findings provided.

Rules:
- Every factual sentence ends with citations to the findings it uses, like [F-001] or [F-001, F-003].
- Cite only ids from the registry. Never invent ids.
- Use no outside knowledge. If the findings do not cover something, say so in limitations.
- Where findings disagree, say so and cite both sides.
- Organise sections around the sub-questions. Be concise and specific."""

# Variant "b" asks for a different structure and style from the same findings.
WRITER_SYSTEM_B = """You write a research report using ONLY the numbered findings provided.

Rules:
- Every factual sentence ends with citations to the findings it uses, like [F-001] or [F-001, F-003].
- Cite only ids from the registry. Never invent ids.
- Use no outside knowledge. If the findings do not cover something, say so in limitations.
- Where findings disagree, say so and cite both sides.
- Start the summary with a direct answer to the question in two or three sentences.
- Organise the sections by theme, not by sub-question. Merge findings that make the same point into one sentence that cites all of them.
- Say how strong the evidence is for each main point, for example one source or several. Be concise and specific."""

SYSTEMS = {"a": WRITER_SYSTEM_A, "b": WRITER_SYSTEM_B}

JSON_INSTRUCTION = """

Return only one JSON object, with no text before or after it, in this shape:
{"title": "<text>", "summary": "<text>", "sections": [{"heading": "<text>", "body": "<text>"}], "limitations": ["<text>"]}"""

_CITATION = re.compile(r"\[(F-\d+(?:\s*,\s*F-\d+)*)\]")


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid")
    heading: str
    body: str


class ReportDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str
    summary: str
    sections: list[Section] = Field(min_length=1)
    limitations: list[str] = Field(default_factory=list)


class WriterError(RuntimeError):
    """The Writer model gave no usable report."""


def finding_ids(registry: str) -> set[str]:
    return set(re.findall(r"^\[(F-\d+)\]", registry, re.MULTILINE))


def clean_citations(text: str, valid: set[str]) -> tuple[str, int]:
    """Drop citations to ids that are not in the registry. Returns (text, number of valid ids kept)."""
    kept_total = 0

    def fix(match: re.Match) -> str:
        nonlocal kept_total
        ids = [i.strip() for i in match.group(1).split(",")]
        kept = [i for i in ids if i in valid]
        kept_total += len(kept)
        return f"[{', '.join(kept)}]" if kept else ""

    return _CITATION.sub(fix, text), kept_total


def render(draft: ReportDraft, valid: set[str]) -> str:
    """Same layout as MARA's report_text(): title, summary, sections, limitations."""
    kept = 0

    def clean(text: str) -> str:
        nonlocal kept
        fixed, n = clean_citations(text, valid)
        kept += n
        return re.sub(r" {2,}", " ", fixed).replace(" .", ".")

    lines = [f"# {draft.title}", "", clean(draft.summary), ""]
    for section in draft.sections:
        lines += [f"## {section.heading}", "", clean(section.body), ""]
    if draft.limitations:
        lines += ["## Limitations", ""] + [f"- {clean(item)}" for item in draft.limitations] + [""]
    if not kept:
        raise WriterError("report has no valid citation")
    return "\n".join(lines).rstrip() + "\n"


def _parse(text: str) -> ReportDraft:
    text = text.strip()
    fence = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    return ReportDraft.model_validate_json(text)


def write_report(registry: str, variant: str, model: str, attempts: int = 3, system: str | None = None) -> dict:
    """Write one report. Returns {"report": text, "model": model, "variant": variant, "attempts": n}.

    `system` replaces the built-in prompt for `variant`, for example text read from a prompt file in a PR.
    """
    messages = [
        {"role": "system", "content": (system if system is not None else SYSTEMS[variant]) + JSON_INSTRUCTION},
        {"role": "user", "content": registry},
    ]
    valid = finding_ids(registry)
    last: Exception | None = None
    raw = ""
    for attempt in range(1, attempts + 1):
        response = litellm.completion(model=model, messages=messages, temperature=0)
        raw = response.choices[0].message.content or ""
        try:
            return {"report": render(_parse(raw), valid), "model": model, "variant": variant, "attempts": attempt}
        except (json.JSONDecodeError, ValidationError, ValueError, WriterError) as exc:
            last = exc
    raise WriterError(f"no usable report from {model} after {attempts} attempts: {last}\n{raw[:500]}")
