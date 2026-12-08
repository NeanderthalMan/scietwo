"""Baseline TSP solver: greedy nearest-neighbour construction from city 0.

`solve(points, time_limit_s)` returns a tour as a permutation of range(len(points)).
It ignores the time budget: it builds one tour in O(n^2) and stops. Nearest-neighbour
tours are typically ~25% longer than optimal. bench.py is the harness; do not change it.
"""
from __future__ import annotations


def solve(points: list[tuple[float, float]], time_limit_s: float) -> list[int]:
    n = len(points)
    unvisited = set(range(1, n))
    tour = [0]
    x, y = points[0]
    while unvisited:
        nxt = min(unvisited, key=lambda j: (points[j][0] - x) ** 2 + (points[j][1] - y) ** 2)
        unvisited.remove(nxt)
        tour.append(nxt)
        x, y = points[nxt]
    return tour
