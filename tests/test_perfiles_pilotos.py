import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import perfiles_pilotos_2025 as pp


def _groups(distance, seed=0):
    rng = np.random.default_rng(seed)
    return rng.standard_normal((20, 6)) + distance * (np.arange(20) % 2)[:, None]


def test_best_partition_finds_two_separated_groups_and_rejects_lonely_drivers():
    score, k, labels = pp.best_partition(_groups(10))
    assert k == 2 and score > 0.6 and len(set(labels[::2])) == 1
    lonely = np.random.default_rng(1).standard_normal((20, 4)) * 0.01
    lonely[0] += 50
    _, _, labels = pp.best_partition(lonely)
    assert labels is None or np.bincount(labels).min() >= pp.MIN_SIZE


def test_split_ari_is_high_with_groups_and_uses_only_metrics_measured_in_both_halves():
    truth = _groups(10)
    cube = truth + np.random.default_rng(2).normal(0, 0.2, (10, *truth.shape))
    cube[1:, :, 5] = np.nan
    assert pp.split_ari(cube, 2, 0, 5) == pytest.approx(1.0)


def test_team_icc_separates_shared_from_individual_metrics():
    rng = np.random.default_rng(3)
    car, own = np.repeat(rng.standard_normal((200, 1)), 2, axis=1), rng.standard_normal((200, 2))
    icc = pp.team_icc(np.stack([car + 0.1 * own, own], axis=2))
    assert icc[0] > 0.9 and abs(icc[1]) < 0.2


def test_many_restarts_reach_the_same_partition_with_any_seed():
    x = pp.standardised(np.random.default_rng(4).standard_normal((20, 6)))
    inertia = lambda labels: sum(((x[labels == j] - x[labels == j].mean(axis=0)) ** 2).sum() for j in set(labels))
    assert np.ptp([inertia(pp.kmeans(x, 4, seed=s)) for s in range(5)]) < 1e-9


def test_mate_distance_is_small_only_when_teammates_are_alike():
    rng = np.random.default_rng(5)
    cars = np.repeat(rng.standard_normal((10, 8)), 2, axis=0)
    assert pp.mate_distance(cars + 0.1 * rng.standard_normal((20, 8)), 2000)["p"] < 0.01
    assert pp.mate_distance(rng.standard_normal((20, 8)), 2000)["p"] > 0.05
