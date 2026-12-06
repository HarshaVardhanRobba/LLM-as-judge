import pytest

from llm_as_judge.judge import fill_prompt

BODY = (
    'Q: <question>{{question}}</question>\nC: <context>{{context}}</context>\n'
    'A: <answer>{{answer}}</answer>\nShape: {\n  "faithfulness": {\n    "score": <1, 2 or 3>\n  }\n}'
)
ITEM = {"question": "why?", "context": "ctx text", "answer": "because"}


def test_placeholders_filled():
    out = fill_prompt(BODY, ITEM)
    assert "<question>why?</question>" in out
    assert "<context>ctx text</context>" in out
    assert "<answer>because</answer>" in out
    assert "{{" not in out


def test_json_braces_survive():
    out = fill_prompt(BODY, ITEM)
    assert '{\n  "faithfulness": {\n    "score": <1, 2 or 3>\n  }\n}' in out


def test_item_text_not_re_expanded():
    out = fill_prompt(BODY, {**ITEM, "question": "{{answer}}"})
    assert "<question>{{answer}}</question>" in out
    assert "<answer>because</answer>" in out


def test_unknown_placeholder_fails():
    with pytest.raises(AssertionError):
        fill_prompt(BODY + " {{other}}", ITEM)
