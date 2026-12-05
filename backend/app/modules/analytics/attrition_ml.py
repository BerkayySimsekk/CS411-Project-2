"""
Small, dependency-free machine-learning helpers for 3.2.3 Attrition Prediction.

- Logistic regression with balanced class weights and L2 regularisation,
  fitted with Newton's method (converges in ~10 steps on this data size).
- Stratified k-fold cross-validation.
- Precision, recall and ROC-AUC.

Written in plain Python on purpose: the training set is ~150 rows, and this keeps
the shared requirements.txt unchanged. Everything here is deterministic.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Solve a x = b with Gaussian elimination and partial pivoting."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            raise ValueError("Singular matrix")
        m[col], m[pivot] = m[pivot], m[col]
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            if f:
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


@dataclass
class LogisticModel:
    weights: list[float]  # one per feature
    intercept: float

    def decision(self, x: list[float]) -> float:
        return self.intercept + sum(w * v for w, v in zip(self.weights, x))

    def predict_proba(self, x: list[float]) -> float:
        return sigmoid(self.decision(x))


def fit_logistic(
    x: list[list[float]],
    y: list[int],
    l2: float = 1.0,
    max_iter: int = 50,
    tol: float = 1e-8,
) -> LogisticModel:
    """
    Minimise  sum_i c_i * logloss_i + (l2 / 2) * ||w||^2   (intercept not penalised),
    with balanced class weights c_i = n / (2 * n_class(y_i)) — the same objective as
    scikit-learn's LogisticRegression(class_weight="balanced", C=1/l2).
    """
    n, d = len(x), len(x[0])
    n_pos = sum(y)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError("Training data needs both leavers and stayers.")
    cw = {1: n / (2.0 * n_pos), 0: n / (2.0 * n_neg)}
    rows = [[1.0, *xi] for xi in x]  # column 0 = intercept
    beta = [0.0] * (d + 1)

    for _ in range(max_iter):
        grad = [0.0] * (d + 1)
        hess = [[0.0] * (d + 1) for _ in range(d + 1)]
        for row, yi in zip(rows, y):
            p = sigmoid(sum(b * v for b, v in zip(beta, row)))
            c = cw[yi]
            err = c * (p - yi)
            s = c * p * (1.0 - p)
            for j in range(d + 1):
                grad[j] += err * row[j]
                sj = s * row[j]
                for k in range(j, d + 1):
                    hess[j][k] += sj * row[k]
        for j in range(1, d + 1):
            grad[j] += l2 * beta[j]
            hess[j][j] += l2
        for j in range(d + 1):
            for k in range(j):
                hess[j][k] = hess[k][j]
        step = _solve(hess, grad)
        beta = [b - s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < tol:
            break
    return LogisticModel(weights=beta[1:], intercept=beta[0])


def stratified_folds(y: list[int], k: int = 5, seed: int = 411) -> list[list[int]]:
    """Split row indices into k folds that each keep the leaver/stayer ratio."""
    rng = random.Random(seed)
    folds: list[list[int]] = [[] for _ in range(k)]
    for label in (1, 0):
        idx = [i for i, v in enumerate(y) if v == label]
        rng.shuffle(idx)
        for pos, i in enumerate(idx):
            folds[pos % k].append(i)
    return folds


def roc_auc(y: list[int], scores: list[float]) -> float | None:
    """Probability that a random leaver scores above a random stayer (ties count half)."""
    order = sorted(range(len(scores)), key=lambda i: scores[i])
    ranks = [0.0] * len(scores)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and scores[order[j + 1]] == scores[order[i]]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for t in range(i, j + 1):
            ranks[order[t]] = avg_rank
        i = j + 1
    n_pos = sum(y)
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    rank_sum = sum(r for r, label in zip(ranks, y) if label == 1)
    return (rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def precision_recall(y: list[int], scores: list[float], threshold: float) -> tuple[float | None, float | None]:
    tp = sum(1 for t, s in zip(y, scores) if t == 1 and s >= threshold)
    fp = sum(1 for t, s in zip(y, scores) if t == 0 and s >= threshold)
    fn = sum(1 for t, s in zip(y, scores) if t == 1 and s < threshold)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return precision, recall
