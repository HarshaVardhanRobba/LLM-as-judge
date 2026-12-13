"""Dev/test split assignment."""

import random
from collections import defaultdict

DEV_SHARE = 0.3


def assign_splits(rows: list[dict], seed: int = 42) -> dict[str, str]:
    """Map run_id to "dev" or "test", stratified by bucket."""
    by_bucket: dict[str, list[str]] = defaultdict(list)
    for row in sorted(rows, key=lambda r: r["run_id"]):
        by_bucket[row["bucket"]].append(row["run_id"])
    rng = random.Random(seed)
    splits: dict[str, str] = {}
    for bucket in sorted(by_bucket):
        ids = by_bucket[bucket]
        rng.shuffle(ids)
        n_dev = max(1, round(len(ids) * DEV_SHARE)) if len(ids) > 1 else 0
        for i, run_id in enumerate(ids):
            splits[run_id] = "dev" if i < n_dev else "test"
    return splits
