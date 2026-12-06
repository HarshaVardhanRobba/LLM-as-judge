"""Register a judge prompt file in the prompt_versions table.

Registered prompts are immutable. Registering the same name with the same body again
does nothing; registering an existing name with a different body is an error.

Usage:
    uv run python scripts/register_prompt.py --name judge_v1 --file prompts/judge_v1.txt --note "v1 reasoning-first"
"""

import argparse
import sys
from pathlib import Path

from llm_as_judge.db import get_conn


def register(name: str, body: str, note: str) -> str:
    """Insert the prompt and return "inserted" or "unchanged"; raise ValueError on a body conflict."""
    with get_conn() as conn:
        row = conn.execute(
            """
            INSERT INTO prompt_versions (name, body, change_note)
            VALUES (%s, %s, %s)
            ON CONFLICT (name) DO NOTHING
            RETURNING id
            """,
            (name, body, note),
        ).fetchone()
        if row is not None:
            return "inserted"

        (existing_body,) = conn.execute(
            "SELECT body FROM prompt_versions WHERE name = %s", (name,)
        ).fetchone()
        if existing_body == body:
            return "unchanged"
        raise ValueError(
            f"Prompt '{name}' is already registered with a different body. "
            "Registered prompts are immutable: register the new text under a new version name."
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True, help="version name, e.g. judge_v1")
    parser.add_argument("--file", required=True, type=Path, help="path to the prompt text file")
    parser.add_argument("--note", required=True, help="change note stored with the version")
    args = parser.parse_args()

    body = args.file.read_text(encoding="utf-8")
    if not body.strip():
        print(f"error: {args.file} is empty", file=sys.stderr)
        return 1

    try:
        result = register(args.name, body, args.note)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if result == "inserted":
        print(f"registered {args.name} from {args.file}")
    else:
        print(f"{args.name} already registered with the same body; nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
