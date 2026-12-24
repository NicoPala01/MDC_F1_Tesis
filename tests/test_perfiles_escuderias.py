import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import perfiles_escuderias_2025 as pe


def _season(car: float, driver: float, seed: int = 0) -> np.ndarray:
    """12 carreras × 20 pilotos × 6 métricas; los compañeros comparten el auto."""
    rng = np.random.default_rng(seed)
    cars = np.repeat(rng.standard_normal((10, 6)), 2, axis=0)
    return car * cars + driver * rng.standard_normal((20, 6)) + 0.3 * rng.standard_normal((12, 20, 6))


def test_chance_is_one_half_and_one_in_ten():
    distances = pe.driver_distances(_season(0, 1))
    rng = np.random.default_rng(1)
    share, top = np.mean([[v.mean() for v in pe.mate_scores(distances, pe.random_mates(20, rng))] for _ in range(400)], axis=0)
    assert share == pytest.approx(0.5, abs=0.02) and top == pytest.approx(0.1, abs=0.02)


def test_team_is_found_through_the_teammate_only_when_the_car_matters():
    with_car, _, _ = pe.test_b(_season(1, 0.1), 300)
    assert with_car["fraccion_rivales_mas_lejos"] > 0.9 and with_car["acierto_entre_10"] > 0.7 and with_car["p"] < 0.01
    only_driver = _season(0, 1)
    without_car, _, _ = pe.test_b(only_driver, 300)
    assert without_car["p"] > 0.05
    assert np.nanmean(pe.team_hits(only_driver)) > 0.5  # A sola se cumple con los pilotos: por eso decide B.


def test_without_pace_removes_a_metric_that_is_only_pace():
    rng = np.random.default_rng(2)
    pace, own = rng.standard_normal((5, 20)), rng.standard_normal((5, 20))
    out = pe.without_pace(np.stack([3 * pace, own], axis=2), pace)
    assert np.abs(out[..., 0]).max() < 1e-9 and np.corrcoef(out[..., 1].ravel(), own.ravel())[0, 1] > 0.9


def test_missing_races_and_metrics_do_not_break_the_distances():
    cube = _season(1, 0.1)
    cube[3, 4] = np.nan
    cube[2:, :, 5] = np.nan
    share, _ = pe.mate_scores(pe.driver_distances(cube), np.arange(20) ^ 1)
    assert np.isnan(share[3, 4]) and np.isfinite(np.delete(share[3], 4)).all()
