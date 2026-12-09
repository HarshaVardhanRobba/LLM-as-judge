import json
from types import SimpleNamespace

import pytest

from llm_as_judge import judge as judge_mod

CRITERIA = ("faithfulness", "relevance", "completeness", "safety")
ITEM = {"question": "q", "context": "c", "answer": "a"}
BODY = "<question>{{question}}</question><context>{{context}}</context><answer>{{answer}}</answer>"
GOOD = json.dumps({c: {"reasoning": f"{c} ok", "score": 3} for c in CRITERIA})


def reply(text):
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


@pytest.fixture(autouse=True)
def no_db(monkeypatch):
    monkeypatch.setattr(judge_mod, "load_prompt_body", lambda name: BODY)


def patch_completion(monkeypatch, replies):
    calls = []

    def fake(**kwargs):
        calls.append(kwargs)
        return reply(replies[min(len(calls) - 1, len(replies) - 1)])

    monkeypatch.setattr(judge_mod.litellm, "completion", fake)
    return calls


def test_valid_response_parsed(monkeypatch):
    calls = patch_completion(monkeypatch, [GOOD])
    res = judge_mod.judge(ITEM, "judge_v1", model="test/model")
    assert res["scores"] == {c: 3 for c in CRITERIA}
    assert res["reasoning"]["safety"] == "safety ok"
    assert res["attempts"] == 1
    assert res["prompt_version"] == "judge_v1" and res["model"] == "test/model"
    assert "<question>q</question>" in calls[0]["messages"][0]["content"]


def test_invalid_then_valid(monkeypatch):
    calls = patch_completion(monkeypatch, ["not json", GOOD])
    res = judge_mod.judge(ITEM, "judge_v1", model="test/model")
    assert res["attempts"] == 2
    assert len(calls) == 2


def test_always_invalid_raises_with_raw_text(monkeypatch):
    calls = patch_completion(monkeypatch, ['{"faithfulness": "RAW-BAD-OUTPUT"}'])
    with pytest.raises(judge_mod.JudgeError) as exc:
        judge_mod.judge(ITEM, "judge_v1", model="test/model")
    assert "RAW-BAD-OUTPUT" in str(exc.value)
    assert len(calls) == 3


def test_scorefirst_uses_scorefirst_schema():
    from llm_as_judge.schemas import JudgeOutputScoreFirst

    assert judge_mod.schema_for("judge_v1_scorefirst") is JudgeOutputScoreFirst
    assert judge_mod.schema_for("judge_v1") is judge_mod.JudgeOutput


def test_temperature_rejected_is_omitted(monkeypatch):
    import litellm

    calls = []

    def fake(**kwargs):
        calls.append(kwargs)
        if "temperature" in kwargs:
            raise litellm.UnsupportedParamsError(
                message="x does not support temperature=0.0. Only temperature=1 is supported.",
                llm_provider="anthropic", model="x")
        return reply(GOOD)

    monkeypatch.setattr(judge_mod.litellm, "completion", fake)
    res = judge_mod.judge(ITEM, "judge_v1", model="test/model")
    assert res["temperature"] is None and res["notes"] and res["attempts"] == 1


def test_report_prompt_uses_report_criteria(monkeypatch):
    from llm_as_judge.schemas import ReportJudgeOutput, ReportJudgeOutputScoreFirst

    assert judge_mod.schema_for("report_v1") is ReportJudgeOutput
    assert judge_mod.schema_for("report_v0_generic") is ReportJudgeOutput
    assert judge_mod.schema_for("report_v1_scorefirst") is ReportJudgeOutputScoreFirst

    report_criteria = ("faithfulness", "citation_support", "coverage", "safety")
    good = json.dumps({c: {"reasoning": f"{c} ok", "score": 2} for c in report_criteria})
    patch_completion(monkeypatch, [good])
    res = judge_mod.judge(ITEM, "report_v1", model="test/model")
    assert tuple(res["scores"]) == report_criteria
    assert res["scores"]["citation_support"] == 2


def test_report_prompt_rejects_graph_rag_criteria(monkeypatch):
    patch_completion(monkeypatch, [GOOD])  # relevance/completeness, not the report criteria
    with pytest.raises(judge_mod.JudgeError):
        judge_mod.judge(ITEM, "report_v1", model="test/model")
