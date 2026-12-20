import math

from llm_as_judge.trends import run_label


def test_pr_label_uses_integer_and_short_sha():
    assert run_label(3.0, "HEAD", "e7236f00c90226ebb158a3cf9414fbf19687ad80") == "PR 3\ne7236f0"


def test_missing_pr_number_falls_back_to_branch():
    assert run_label(math.nan, "main", "860273962915d3d4927cd736acf6df3d9d249005") == "main\n8602739"
    assert run_label(None, "main", "860273962915d3d4927cd736acf6df3d9d249005") == "main\n8602739"
