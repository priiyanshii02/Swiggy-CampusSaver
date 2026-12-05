"""Ranking metrics for controlled, explicitly labeled recommendation fixtures."""
from __future__ import annotations

import math


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    if k < 1:
        raise ValueError("k must be positive")
    return sum(item in relevant for item in ranked[:k]) / k


def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float | None:
    if k < 1:
        raise ValueError("k must be positive")
    return sum(item in relevant for item in ranked[:k]) / len(relevant) if relevant else None


def ndcg_at_k(ranked: list[str], relevance: dict[str, float], k: int) -> float | None:
    if k < 1:
        raise ValueError("k must be positive")
    def dcg(values: list[float]) -> float:
        return sum((2 ** value - 1) / math.log2(index + 2) for index, value in enumerate(values))
    actual = dcg([max(0.0, float(relevance.get(item, 0))) for item in ranked[:k]])
    ideal = dcg(sorted((max(0.0, float(value)) for value in relevance.values()), reverse=True)[:k])
    return actual / ideal if ideal else None
