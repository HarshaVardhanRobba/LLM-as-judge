import copy

import pytest
from pydantic import ValidationError

from llm_as_judge.schemas import JudgeOutput, JudgeOutputScoreFirst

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
