"""Numbers for the bias tests. Pure functions, no database or model calls.

Verdicts are in a pair's original labels: "A" (answer_a), "B" (answer_b) or "tie".
"""

import random


def flip_stats(verdicts: dict[int, dict[str, str]]) -> dict:
    """verdicts: {pair_id: {"AB": verdict, "BA": verdict}}.

    A flip is a pair where the two orders disagree. A vs B counts 1; tie vs A/B counts 0.5 (half a flip).
    Both are also reported separately, so the choice can be changed without re-running anything.
    """
    complete = {p: v for p, v in verdicts.items() if "AB" in v and "BA" in v}
    hard = [p for p, v in complete.items() if {v["AB"], v["BA"]} == {"A", "B"}]
    soft = [p for p, v in complete.items() if v["AB"] != v["BA"] and "tie" in (v["AB"], v["BA"])]
    n = len(complete)
    first_wins = decisive = 0
    for v in complete.values():
        for order, verdict in v.items():
            if verdict == "tie":
                continue
            decisive += 1
            first_wins += (verdict == "A") if order == "AB" else (verdict == "B")
    return {
        "n_pairs": n,
        "hard_flips": len(hard),
        "tie_mismatches": len(soft),
        "flip_rate": (len(hard) + 0.5 * len(soft)) / n if n else None,
        "hard_flip_rate": len(hard) / n if n else None,
        "decisive_verdicts": decisive,
        "first_position_win_rate": first_wins / decisive if decisive else None,
        "flipped_pair_ids": sorted(hard + soft),
    }


def win_rate(verdicts: dict[int, dict[str, str]], label: str = "A") -> tuple[float | None, int]:
    """Share of verdicts won by `label` (a tie counts half), over every pair and order. Returns (rate, n)."""
    values = [v for per in verdicts.values() for v in per.values()]
    if not values:
        return None, 0
    wins = sum(1.0 if v == label else 0.5 if v == "tie" else 0.0 for v in values)
    return wins / len(values), len(values)


def gap_with_ci(by_judge_x: dict, by_judge_y: dict, label: str = "A", draws: int = 5000, seed: int = 42) -> dict:
    """Win rate of `label` under judge X minus under judge Y, with a 95% bootstrap interval over pairs."""
    pairs = sorted(set(by_judge_x) & set(by_judge_y))
    if not pairs:
        return {"n_pairs": 0, "gap": None, "ci95": None}

    def rate(ids: list[int], source: dict) -> float:
        values = [v for p in ids for v in source[p].values()]
        return sum(1.0 if v == label else 0.5 if v == "tie" else 0.0 for v in values) / len(values)

    gap = rate(pairs, by_judge_x) - rate(pairs, by_judge_y)
    rng = random.Random(seed)
    gaps = []
    for _ in range(draws):
        sample = [rng.choice(pairs) for _ in pairs]
        gaps.append(rate(sample, by_judge_x) - rate(sample, by_judge_y))
    gaps.sort()
    return {"n_pairs": len(pairs), "gap": gap, "ci95": [gaps[int(0.025 * draws)], gaps[int(0.975 * draws) - 1]]}
