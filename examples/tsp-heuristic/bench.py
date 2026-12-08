"""TSP benchmark harness. Do not modify: the critics trust only what this file writes.

    python bench.py --subset   # 20 uniform instances, n=200
    python bench.py            # 100 instances: n in {200, 500, 1000}, uniform and clustered

For each instance it calls `solver.solve(points, time_limit_s)`, checks the answer is a
permutation of range(n), times it, and measures the tour itself. A tour that is invalid,
raises, or runs past the limit (with 10% grace) scores PENALTY_RATIO for that instance.

Score per instance: tour length / sqrt(n * A), A = 1 (unit square). For uniform random
points this ratio tends to the Beardwood-Halton-Hammersley constant (~0.7124) as n grows,
so it is comparable across sizes. Writes results.json:
  mean_ratio (primary, lower is better), uniform_ratio, clustered_ratio,
  failures (count of penalised instances), max_time_s.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import time

import solver

TIME_LIMIT_S = 1.0
GRACE = 1.10
PENALTY_RATIO = 2.0


def uniform(n: int, seed: int) -> list[tuple[float, float]]:
    rnd = random.Random(seed)
    return [(rnd.random(), rnd.random()) for _ in range(n)]


def clustered(n: int, seed: int) -> list[tuple[float, float]]:
    rnd = random.Random(seed)
    centres = [(rnd.random(), rnd.random()) for _ in range(rnd.randint(4, 12))]
    pts = []
    for _ in range(n):
        cx, cy = rnd.choice(centres)
        pts.append((min(1.0, max(0.0, rnd.gauss(cx, 0.04))), min(1.0, max(0.0, rnd.gauss(cy, 0.04)))))
    return pts


def instances(subset: bool):
    if subset:
        return [("uniform", 200, uniform(200, 1000 + i)) for i in range(20)]
    out = []
    for n, per in ((200, 20), (500, 20), (1000, 10)):
        for i in range(per):
            out.append(("uniform", n, uniform(n, 2000 + 37 * n + i)))
            out.append(("clustered", n, clustered(n, 5000 + 37 * n + i)))
    return out


def tour_length(points, tour) -> float:
    return sum(math.dist(points[tour[i - 1]], points[tour[i]]) for i in range(len(tour)))


def valid(tour, n: int) -> bool:
    try:
        return len(tour) == n and sorted(int(t) for t in tour) == list(range(n))
    except (TypeError, ValueError):
        return False


def score(points) -> tuple[float, float, bool]:
    """Return (ratio, seconds, ok) for one instance."""
    n = len(points)
    t0 = time.perf_counter()
    try:
        tour = solver.solve(list(points), TIME_LIMIT_S)
    except Exception:
        return PENALTY_RATIO, time.perf_counter() - t0, False
    dt = time.perf_counter() - t0
    if dt > TIME_LIMIT_S * GRACE or not valid(tour, n):
        return PENALTY_RATIO, dt, False
    return tour_length(points, [int(t) for t in tour]) / math.sqrt(n), dt, True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--subset", action="store_true")
    args = ap.parse_args()
    rows = [(family, *score(pts)) for family, _n, pts in instances(args.subset)]

    def mean(xs):
        return sum(xs) / len(xs) if xs else None

    out = {
        "mean_ratio": mean([r for _, r, _, _ in rows]),
        "uniform_ratio": mean([r for f, r, _, _ in rows if f == "uniform"]),
        "clustered_ratio": mean([r for f, r, _, _ in rows if f == "clustered"]),
        "failures": sum(not ok for *_, ok in rows),
        "max_time_s": max(dt for _, _, dt, _ in rows),
    }
    with open("results.json", "w") as f:
        json.dump(out, f, indent=2)
    print(json.dumps(out))


if __name__ == "__main__":
    main()
