"""The Writer step for CI: write_report(question, findings) with the Writer prompt file in this repo.

The system prompt is read from prompts/writer_system.txt (a copy of the MARA Writer prompt), so a PR that
edits that file changes the reports CI judges. The user message is the findings registry, as in MARA.
One pinned model, temperature 0, and citations to ids that are not in the findings are stripped
(see writer.render), so CI sees what a user would see.
"""

import os
from pathlib import Path

from llm_as_judge.writer import write_report as _write

ROOT = Path(__file__).resolve().parents[2]
WRITER_PROMPT = ROOT / "prompts" / "writer_system.txt"
WRITER_MODEL = os.environ.get("EVAL_WRITER_MODEL", "openai/gpt-4o-mini")


def load_system(path: Path | None = None) -> str:
    return (path or WRITER_PROMPT).read_text(encoding="utf-8").strip()


def write_report(question: str, findings: str, system: str | None = None, model: str = WRITER_MODEL) -> str:
    """Write one report for a question from its frozen findings. Raises WriterError if no usable report."""
    if question not in findings:
        raise ValueError("findings do not belong to this question")
    system = system if system is not None else load_system()
    return _write(findings, "a", model, system=system)["report"]
