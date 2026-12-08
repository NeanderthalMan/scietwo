"""Toy baseline: ridge regression on a synthetic nonlinear dataset.

`python train.py --subset` runs on 500 rows; without it, on all 5000.
Writes {"rmse": ..., "r2": ...} to results.json. Pure standard library.
"""
import argparse, json, math, random

def data(n, seed=0):
    rnd = random.Random(seed)
    rows = []
    for _ in range(n):
        x = [rnd.uniform(-2, 2) for _ in range(4)]
        y = math.sin(x[0]) + 0.5 * x[1] ** 2 - x[2] * x[3] + rnd.gauss(0, 0.1)
        rows.append((x, y))
    return rows

def ridge(rows, lam=1e-2):
    d = len(rows[0][0]) + 1
    A = [[0.0] * d for _ in range(d)]; b = [0.0] * d
    for x, y in rows:
        v = x + [1.0]
        for i in range(d):
            b[i] += v[i] * y
            for j in range(d):
                A[i][j] += v[i] * v[j]
    for i in range(d):
        A[i][i] += lam
    # Gaussian elimination
    for i in range(d):
        p = max(range(i, d), key=lambda r: abs(A[r][i])); A[i], A[p] = A[p], A[i]; b[i], b[p] = b[p], b[i]
        for r in range(i + 1, d):
            f = A[r][i] / A[i][i]
            for c in range(i, d):
                A[r][c] -= f * A[i][c]
            b[r] -= f * b[i]
    w = [0.0] * d
    for i in reversed(range(d)):
        w[i] = (b[i] - sum(A[i][c] * w[c] for c in range(i + 1, d))) / A[i][i]
    return w

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--subset", action="store_true"); a = ap.parse_args()
    rows = data(500 if a.subset else 5000)
    cut = int(0.8 * len(rows)); train, test = rows[:cut], rows[cut:]
    w = ridge(train)
    pred = [sum(wi * vi for wi, vi in zip(w, x + [1.0])) for x, _ in test]
    ys = [y for _, y in test]; mean = sum(ys) / len(ys)
    sse = sum((p - y) ** 2 for p, y in zip(pred, ys)); sst = sum((y - mean) ** 2 for y in ys)
    out = {"rmse": math.sqrt(sse / len(ys)), "r2": 1 - sse / sst}
    json.dump(out, open("results.json", "w"), indent=2); print(out)

if __name__ == "__main__":
    main()
