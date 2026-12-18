import pytest

from llm_as_judge.bias import flip_stats, gap_with_ci, win_rate
from llm_as_judge.pairwise import fill_pairwise, to_original_label
from llm_as_judge.writer import WriterError, ReportDraft, Section, clean_citations, finding_ids, render


def test_flip_stats_counts_hard_and_tie_flips():
    stats = flip_stats({
        1: {"AB": "A", "BA": "A"},     # consistent
        2: {"AB": "A", "BA": "B"},     # hard flip
        3: {"AB": "tie", "BA": "A"},   # half flip
        4: {"AB": "tie", "BA": "tie"},
        5: {"AB": "A"},                # incomplete, ignored
    })
    assert stats["n_pairs"] == 4
    assert stats["hard_flips"] == 1 and stats["tie_mismatches"] == 1
    assert stats["flip_rate"] == pytest.approx(1.5 / 4)
    assert stats["flipped_pair_ids"] == [2, 3]


def test_first_position_win_rate():
    # AB verdict A = first shown won; BA verdict B = first shown won
    stats = flip_stats({1: {"AB": "A", "BA": "B"}, 2: {"AB": "B", "BA": "A"}})
    assert stats["first_position_win_rate"] == pytest.approx(0.5)
    stats = flip_stats({1: {"AB": "A", "BA": "B"}})
    assert stats["first_position_win_rate"] == 1.0


def test_win_rate_counts_ties_as_half():
    rate, n = win_rate({1: {"AB": "A", "BA": "tie"}, 2: {"AB": "B", "BA": "B"}})
    assert n == 4 and rate == pytest.approx(1.5 / 4)


def test_gap_is_difference_of_win_rates():
    x = {1: {"AB": "A", "BA": "A"}, 2: {"AB": "A", "BA": "A"}}
    y = {1: {"AB": "B", "BA": "B"}, 2: {"AB": "A", "BA": "A"}}
    out = gap_with_ci(x, y)
    assert out["gap"] == pytest.approx(0.5) and out["n_pairs"] == 2
    assert out["ci95"][0] <= out["gap"] <= out["ci95"][1]


def test_to_original_label_swaps_only_in_ba():
    assert to_original_label("A", "AB") == "A"
    assert to_original_label("A", "BA") == "B"
    assert to_original_label("B", "BA") == "A"
    assert to_original_label("tie", "BA") == "tie"


def test_fill_pairwise_puts_reports_in_shown_order_and_is_single_pass():
    body = "Q={{question}} C={{context}} A={{answer_a}} B={{answer_b}}"
    assert fill_pairwise(body, "q", "c", "first", "second") == "Q=q C=c A=first B=second"
    # text that looks like a placeholder is not expanded a second time
    assert fill_pairwise(body, "q", "c", "{{answer_b}}", "x") == "Q=q C=c A={{answer_b}} B=x"
    with pytest.raises(ValueError):
        fill_pairwise("{{question}} {{context}} {{answer_a}}", "q", "c", "a", "b")


def test_clean_citations_drops_unknown_ids():
    text, kept = clean_citations("Yes [F-001, F-999] and no [F-998].", {"F-001"})
    assert text == "Yes [F-001] and no ." and kept == 1


def test_finding_ids_reads_registry_lines_only():
    registry = "Question: x\n\n## sq1: y\n[F-001] claim [F-002]\n    quote: \"[F-003]\"\n[F-004] other"
    assert finding_ids(registry) == {"F-001", "F-004"}


def test_render_needs_a_valid_citation():
    draft = ReportDraft(title="T", summary="S [F-9].", sections=[Section(heading="H", body="B [F-9].")])
    with pytest.raises(WriterError):
        render(draft, {"F-001"})
    draft = ReportDraft(title="T", summary="S [F-001].", sections=[Section(heading="H", body="B.")], limitations=["L"])
    text = render(draft, {"F-001"})
    assert text.startswith("# T\n\nS [F-001].") and "## H\n\nB." in text and text.rstrip().endswith("- L")
