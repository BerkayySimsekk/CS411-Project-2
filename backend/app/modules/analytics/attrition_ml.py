"""
3.2.3 -> the machine learning part, plain python

- logistic regression -> gives a 0-1 "will leave?" score
- 5-fold check -> how good is the model
- precision, recall, ROC-AUC -> the scores for that check

why no scikit-learn?
-> only ~150 rows, easy to write myself
-> no new package for the team
same input -> same result every time
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass


# any number -> number between 0 and 1
# big -> close to 1, very negative -> close to 0
# 2 versions -> no overflow with huge numbers
def sigmoid(z: float) -> float:
    if z >= 0:
        return 1.0 / (1.0 + math.exp(-z))
    ez = math.exp(z)
    return ez / (1.0 + ez)


# solve a x = b (school "elimination" method)
# -> used to find the next step when training
def _solve(a: list[list[float]], b: list[float]) -> list[float]:
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]  # glue b onto a
    for col in range(n):
        # biggest number on top -> less rounding errors
        pivot = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[pivot][col]) < 1e-12:
            raise ValueError("Singular matrix")
        m[col], m[pivot] = m[pivot], m[col]
        # make zeros under it
        for r in range(col + 1, n):
            f = m[r][col] / m[col][col]
            if f:
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    # go back up -> get x
    x = [0.0] * n
    for r in range(n - 1, -1, -1):
        x[r] = (m[r][n] - sum(m[r][c] * x[c] for c in range(r + 1, n))) / m[r][r]
    return x


# the trained model = 1 weight per feature + a starting number
@dataclass
class LogisticModel:
    weights: list[float]  # 1 per feature
    intercept: float

    # start + (weight x value) for each feature
    def decision(self, x: list[float]) -> float:
        return self.intercept + sum(w * v for w, v in zip(self.weights, x))

    # -> 0-1 score
    def predict_proba(self, x: list[float]) -> float:
        return sigmoid(self.decision(x))


# training -> find the weights
# balanced -> only 18 leavers vs 128 stayers
#   -> each leaver counts ~4x more, else the model ignores them
# l2 -> keeps weights small -> no crazy weights from little data
# same math as scikit-learn LogisticRegression(class_weight="balanced")
def fit_logistic(
    x: list[list[float]],
    y: list[int],
    l2: float = 1.0,
    max_iter: int = 50,
    tol: float = 1e-8,
) -> LogisticModel:
    n, d = len(x), len(x[0])
    n_pos = sum(y)
    n_neg = n - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError("Training data needs both leavers and stayers.")
    cw = {1: n / (2.0 * n_pos), 0: n / (2.0 * n_neg)}  # how much each group counts
    rows = [[1.0, *xi] for xi in x]  # extra 1 in front -> for the intercept
    beta = [0.0] * (d + 1)  # start all weights at 0

    # Newton's method -> big smart steps -> done in ~10 rounds
    for _ in range(max_iter):
        grad = [0.0] * (d + 1)  # which way to move
        hess = [[0.0] * (d + 1) for _ in range(d + 1)]  # how far to move
        for row, yi in zip(rows, y):
            p = sigmoid(sum(b * v for b, v in zip(beta, row)))  # score now
            c = cw[yi]
            err = c * (p - yi)  # how wrong
            s = c * p * (1.0 - p)
            for j in range(d + 1):
                grad[j] += err * row[j]
                sj = s * row[j]
                for k in range(j, d + 1):
                    hess[j][k] += sj * row[k]
        # l2 part (not for the intercept)
        for j in range(1, d + 1):
            grad[j] += l2 * beta[j]
            hess[j][j] += l2
        # only half was filled -> copy to the other half
        for j in range(d + 1):
            for k in range(j):
                hess[j][k] = hess[k][j]
        step = _solve(hess, grad)
        beta = [b - s for b, s in zip(beta, step)]
        if max(abs(s) for s in step) < tol:  # tiny step -> done
            break
    return LogisticModel(weights=beta[1:], intercept=beta[0])


# split rows into 5 groups
# each group -> same leaver / stayer mix
# fixed seed -> same split every time
def stratified_folds(y: list[int], k: int = 5, seed: int = 411) -> list[list[int]]:
    rng = random.Random(seed)
    folds: list[list[int]] = [[] for _ in range(k)]
    for label in (1, 0):  # leavers first, then stayers
        idx = [i for i, v in enumerate(y) if v == label]
        rng.shuffle(idx)
        for pos, i in enumerate(idx):
            folds[pos % k].append(i)  # deal them out like cards
    return folds


# ROC-AUC -> pick 1 leaver + 1 stayer at random
# -> how often does the leaver get the higher score?
# 1.0 = always, 0.5 = coin flip
def roc_auc(y: list[int], scores: list[float]) -> float | None:
    # rank all scores low -> high (same score -> same avg rank)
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
        return None  # need both groups
    # leavers' ranks -> AUC (short formula, same answer as checking all pairs)
    rank_sum = sum(r for r, label in zip(ranks, y) if label == 1)
    return (rank_sum - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


# score >= threshold -> "flagged"
# precision -> of the flagged, how many really left
# recall -> of the real leavers, how many got flagged
def precision_recall(y: list[int], scores: list[float], threshold: float) -> tuple[float | None, float | None]:
    tp = sum(1 for t, s in zip(y, scores) if t == 1 and s >= threshold)  # flagged + left
    fp = sum(1 for t, s in zip(y, scores) if t == 0 and s >= threshold)  # flagged + stayed
    fn = sum(1 for t, s in zip(y, scores) if t == 1 and s < threshold)  # missed leaver
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    return precision, recall
