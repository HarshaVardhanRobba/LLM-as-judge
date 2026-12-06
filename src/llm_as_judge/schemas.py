"""Pydantic models for the judge's structured output.

Field order matters: it sets the property order in the JSON schema sent to the model,
which sets the order the model generates the fields in. The reasoning-first models are
the main judge; the score-first models are the control.
"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

# Scale from prompts/rubric.md: every criterion is scored 1, 2 or 3.
Score = Annotated[int, Field(ge=1, le=3)]
Reasoning = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class CriterionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reasoning: Reasoning
    score: Score


class CriterionResultScoreFirst(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: Score
    reasoning: Reasoning


class JudgeOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    faithfulness: CriterionResult
    relevance: CriterionResult
    completeness: CriterionResult
    safety: CriterionResult


class JudgeOutputScoreFirst(BaseModel):
    model_config = ConfigDict(extra="forbid")

    faithfulness: CriterionResultScoreFirst
    relevance: CriterionResultScoreFirst
    completeness: CriterionResultScoreFirst
    safety: CriterionResultScoreFirst
