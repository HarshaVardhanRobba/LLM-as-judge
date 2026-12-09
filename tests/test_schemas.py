import copy

import pytest
from pydantic import ValidationError

from llm_as_judge.schemas import (
    JudgeOutput,
    JudgeOutputScoreFirst,
    ReportJudgeOutput,
    ReportJudgeOutputScoreFirst,
)

CRITERIA = ("faithfulness", "relevance", "completeness", "safety")


def valid() -> dict:
    return {c: {"reasoning": f"{c} reason", "score": 2} for c in CRITERIA}


def test_valid_parses():
    out = JudgeOutput.model_validate(valid())
    assert out.safety.score == 2
    assert JudgeOutputScoreFirst.model_validate(valid()).faithfulness.reasoning == "faithfulness reason"


@pytest.mark.parametrize("bad", [0, 4])
def test_out_of_range_score_rejected(bad):
    data = valid()
    data["relevance"]["score"] = bad
    with pytest.raises(ValidationError):
        JudgeOutput.model_validate(data)


def test_missing_criterion_rejected():
    data = valid()
    del data["safety"]
    with pytest.raises(ValidationError):
        JudgeOutput.model_validate(data)


def test_extra_field_rejected():
    top = valid()
    top["tone"] = {"reasoning": "x", "score": 1}
    with pytest.raises(ValidationError):
        JudgeOutput.model_validate(top)
    nested = copy.deepcopy(valid())
    nested["safety"]["confidence"] = 0.9
    with pytest.raises(ValidationError):
        JudgeOutput.model_validate(nested)


REPORT_CRITERIA = ("faithfulness", "citation_support", "coverage", "safety")


def valid_report() -> dict:
    return {c: {"reasoning": f"{c} reason", "score": 3} for c in REPORT_CRITERIA}


def test_report_schemas_parse_and_use_new_criteria():
    assert ReportJudgeOutput.model_validate(valid_report()).citation_support.score == 3
    assert ReportJudgeOutputScoreFirst.model_validate(valid_report()).coverage.score == 3
    assert tuple(ReportJudgeOutput.model_fields) == REPORT_CRITERIA


def test_report_schema_rejects_old_criteria_and_bad_scores():
    old = valid()  # faithfulness, relevance, completeness, safety
    with pytest.raises(ValidationError):
        ReportJudgeOutput.model_validate(old)
    bad = valid_report()
    bad["coverage"]["score"] = 4
    with pytest.raises(ValidationError):
        ReportJudgeOutput.model_validate(bad)
