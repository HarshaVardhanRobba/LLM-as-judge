"""DeepEval metric that uses the calibrated judge, not DeepEval's own GEval.

One judge call scores all four criteria, so the four metric objects of one test case share the result
through a small cache. The cache key includes the judge prompt and model.
"""

import hashlib
import os
import threading

from deepeval.metrics import BaseMetric
from deepeval.test_case import LLMTestCase

from llm_as_judge.judge import judge

JUDGE_PROMPT = os.environ.get("EVAL_JUDGE_PROMPT", "report_v2")
CRITERIA = ("faithfulness", "citation_support", "coverage", "safety")

_cache: dict[str, dict] = {}
_lock = threading.Lock()


def judge_model_name() -> str | None:
    """The CI judge: EVAL_JUDGE_MODEL, else the OpenAI judge JUDGE_MODEL_ALT (fast, kappa checked), else JUDGE_MODEL."""
    return os.environ.get("EVAL_JUDGE_MODEL") or os.environ.get("JUDGE_MODEL_ALT") or os.environ.get("JUDGE_MODEL")


def judge_item(question: str, context: str, answer: str, prompt: str = JUDGE_PROMPT, model: str | None = None) -> dict:
    model = model or judge_model_name()
    key = hashlib.sha1("\x00".join([prompt, str(model), question, context, answer]).encode()).hexdigest()
    with _lock:
        if key in _cache:
            return _cache[key]
    result = judge({"question": question, "context": context, "answer": answer}, prompt, model)
    with _lock:
        _cache[key] = result
    return result


class CalibratedJudgeMetric(BaseMetric):
    def __init__(self, criterion: str, threshold: float = 2, prompt: str = JUDGE_PROMPT, model: str | None = None):
        if criterion not in CRITERIA:
            raise ValueError(f"unknown criterion {criterion!r}")
        self.criterion = criterion
        self.threshold = threshold
        self.prompt = prompt
        self.judge_model = model
        self.async_mode = False
        self.include_reason = True

    def measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        result = judge_item(test_case.input, "\n\n".join(test_case.retrieval_context or []), test_case.actual_output,
                            self.prompt, self.judge_model)
        self.score = float(result["scores"][self.criterion])
        self.reason = result["reasoning"][self.criterion]
        self.success = self.score >= self.threshold
        return self.score

    async def a_measure(self, test_case: LLMTestCase, *args, **kwargs) -> float:
        return self.measure(test_case, *args, **kwargs)

    def is_successful(self) -> bool:
        return bool(self.success)

    @property
    def __name__(self):
        return f"Calibrated {self.criterion}"
