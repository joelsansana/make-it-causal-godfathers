"""A fixed-seed nearest-centroid baseline on invented transactions only."""

import math
from dataclasses import dataclass
from random import Random
from statistics import mean

from make_it.aggregate import aggregate

SEED = 2023
CLASSES = (0, 1)


@dataclass(frozen=True)
class DemoResult:
    train_count: int
    holdout_count: int
    score: float


def synthetic_data() -> tuple[
    tuple[str, ...], dict[str, dict[str, float]], dict[str, int]
]:
    rng = Random(SEED)
    shuffled = list(CLASSES) * 60
    rng.shuffle(shuffled)
    labels = {f"synthetic-{index:03d}": label for index, label in enumerate(shuffled)}
    rows = []
    for key, label in labels.items():
        rows.extend(
            [
                (key, "A", rng.randint(-12, 10) - 5 * label),
                (key, "A", rng.randint(0, 4)),
                (key, "B", rng.randint(-12, 10) + 4 * label),
                (key, "C", rng.randint(-7, 0)),
            ]
        )
    categories, totals = aggregate(rows)
    return categories, totals, labels


def stratified_split(labels: dict[str, int]) -> tuple[list[str], list[str]]:
    rng = Random(SEED + 1)
    train, holdout = [], []
    for label in CLASSES:
        keys = sorted(key for key, value in labels.items() if value == label)
        rng.shuffle(keys)
        boundary = len(keys) * 2 // 3
        train.extend(keys[:boundary])
        holdout.extend(keys[boundary:])
    return train, holdout


def macro_f1(expected: list[int], predicted: list[int]) -> float:
    pairs = list(zip(expected, predicted, strict=True))
    scores = []
    for label in CLASSES:
        true_positives = sum(actual == guess == label for actual, guess in pairs)
        denominator = expected.count(label) + predicted.count(label)
        scores.append(2 * true_positives / denominator if denominator else 0.0)
    return mean(scores)


def demo() -> DemoResult:
    categories, features, labels = synthetic_data()
    train, holdout = stratified_split(labels)
    centroids = {
        label: tuple(
            mean(features[key][category] for key in train if labels[key] == label)
            for category in categories
        )
        for label in CLASSES
    }
    predicted = []
    for key in holdout:
        point = tuple(features[key][category] for category in categories)
        predicted.append(
            min(centroids, key=lambda label: math.dist(centroids[label], point))
        )
    return DemoResult(
        len(train), len(holdout), macro_f1([labels[key] for key in holdout], predicted)
    )
