import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_report_prompt", ROOT / "scripts/build_report_prompt.py")
build_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_mod)


def read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def test_builder_reproduces_registered_v1_prompts_exactly():
    rubric = read("prompts/rubric_reports.md")
    assert build_mod.build(rubric, None, False) == read("prompts/report_v1.txt")
    assert build_mod.build(rubric, None, True) == read("prompts/report_v1_scorefirst.txt")


def test_v2_and_v3_files_match_their_sources():
    rubric = read("prompts/rubric_reports_v2.md")
    anchors = read("prompts/anchors_report_v3.md")
    assert build_mod.build(rubric, None, False) == read("prompts/report_v2.txt")
    assert build_mod.build(rubric, anchors, False) == read("prompts/report_v3.txt")


def test_all_report_prompts_have_exactly_the_three_placeholders():
    for name in ("report_v0_generic", "report_v1", "report_v1_scorefirst", "report_v2", "report_v3"):
        text = read(f"prompts/{name}.txt")
        for placeholder in ("{{question}}", "{{context}}", "{{answer}}"):
            assert text.count(placeholder) == 1, (name, placeholder)
        assert text.count("{{") == 3, name


def test_v3_adds_examples_and_v2_does_not():
    assert "# Worked examples" in read("prompts/report_v3.txt")
    assert "# Worked examples" not in read("prompts/report_v2.txt")
