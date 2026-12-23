import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from f1_style_clustering.analysis import teammate_fingerprint as tf


def _race(shift, seed, n=40, drift=0.0):
    rng = np.random.default_rng(seed)
    rows = []
    for d, team, level in (("AAA", "T1", shift), ("BBB", "T1", 0.0), ("CCC", "T2", 0.0), ("DDD", "T2", 0.0)):
        for lap in range(1, n + 1):
            rows.append({"Driver": d, "Team": team, "LapNumber": lap,
                         "slow__x": rng.normal(level + drift * lap), "slow__y": rng.normal(), "slow__zero": 0.0})
    return tf.field_scaled(pd.DataFrame(rows), ["slow__x", "slow__y", "slow__zero"])


def test_constant_column_is_dropped():
    assert "z__slow__zero" not in _race(1.0, 0).columns


def test_persistent_difference_transfers_and_flips_with_its_sign():
    assert tf.transfer_auc(_race(2.0, 1), _race(2.0, 2), "AAA", "BBB")["auc"] > 0.85
    assert tf.transfer_auc(_race(2.0, 1), _race(-2.0, 2), "AAA", "BBB")["auc"] < 0.15


def test_within_race_detects_a_real_difference():
    result = tf.within_race(_race(2.0, 3), "AAA", "BBB", n_permutations=99)
    assert result["auc"] > 0.85 and result["p"] < 0.05


def test_no_difference_is_centred_and_common_drift_is_not_style():
    aucs = [tf.transfer_auc(_race(0.0, s, drift=0.05), _race(0.0, s + 500, drift=0.05), "AAA", "BBB")["auc"] for s in range(30)]
    assert abs(np.mean(aucs) - 0.5) < 0.05


def test_within_race_p_is_calibrated_without_difference():
    p = [tf.within_race(_race(0.0, s), "AAA", "BBB", n_permutations=39)["p"] for s in range(60)]
    assert np.mean(np.array(p) <= 0.05) <= 0.15


def test_short_pair_is_not_scored():
    race = _race(2.0, 4, n=10)
    assert np.isnan(tf.within_race(race, "AAA", "BBB")["auc"])
    assert np.isnan(tf.transfer_auc(race, race, "AAA", "BBB")["auc"])


def test_exact_signflip_floor():
    assert tf.exact_signflip([0.1] * 8) == pytest.approx(1 / 256)
    assert tf.exact_signflip([0.1, -0.1]) == pytest.approx(0.75)


def test_pairs_need_the_same_team_in_both_races():
    one = pd.DataFrame({"Driver": ["A", "B", "C"], "Team": ["x", "x", "y"]})
    two = pd.DataFrame({"Driver": ["A", "B", "C"], "Team": ["x", "y", "y"]})
    assert tf.teammate_pairs(one, one) == [("x", "A", "B")]
    assert tf.teammate_pairs(one, two) == []
    assert tf.rival_pairs(one, two) == [("A", "C")]


def test_car_samples_drops_interpolated_rows():
    from archive_session import car_samples, traffic_share

    tel = {"time": [0.0, 0.1, 0.24], "rpm": [11000.0, 11010.5, 11020.0], "speed": [300.0, 300.4, 301.0],
           "gear": [8, 8, 8], "throttle": [99.0, 99.0, 100.0], "brake": [0, 0, 0], "drs": [0, 0, 0],
           "DriverAhead": ["None", "4", "4"], "DistanceToDriverAhead": [10.0, 10.0, 500.0]}
    assert car_samples(tel)["time"].tolist() == [0.0, 0.24]
    assert traffic_share(tel) == pytest.approx(1 / 3)


def _season(level_of, n_races=8, seed=0):
    return {f"r{i}": _race(level_of(i), seed * 100 + i, n=25) for i in range(n_races)}


def test_season_recognises_a_persistent_difference():
    data = tf.season_pair_data(_season(lambda i: 1.5), "T1", "AAA", "BBB", ["slow__x", "slow__y"])
    result = tf.persistence_pvalue(data, n_permutations=60)
    assert result["auc"] > 0.8 and result["p"] < 0.05 and result["carreras"] == 8


def test_season_rejects_a_difference_that_changes_sign_every_race():
    data = tf.season_pair_data(_season(lambda i: 2.0 if i % 2 else -2.0), "T1", "AAA", "BBB", ["slow__x", "slow__y"])
    result = tf.persistence_pvalue(data, n_permutations=60)
    assert result["auc"] < 0.6 and result["p"] > 0.05


def test_season_fills_a_missing_column_and_skips_short_races():
    races = _season(lambda i: 1.5, n_races=3)
    races["r0"] = races["r0"].drop(columns="z__slow__y")
    races["r1"] = races["r1"][races["r1"]["LapNumber"] <= 5]
    data = tf.season_pair_data(races, "T1", "AAA", "BBB", ["slow__x", "slow__y"])
    assert sorted(data) == ["r0", "r2"]
    assert (data["r0"][0][:, 1] == 0).all()
    assert tf.season_pairs(races, min_races=3) == []
    assert ("T1", "AAA", "BBB") in tf.season_pairs(races, min_races=2)


def test_shapley_adds_up_and_context_adjustment_keeps_the_driver_level():
    from huella_factores_2025 import shapley, without_context

    values = {frozenset(): 0.0, frozenset("a"): 0.1, frozenset("b"): 0.2, frozenset("ab"): 0.4}
    parts = shapley(values, ["a", "b"])
    assert parts["a"] == pytest.approx(0.15) and sum(parts.values()) == pytest.approx(0.4)

    rng = np.random.default_rng(0)
    pace = rng.normal(size=400)
    driver = np.repeat(["A", "B"], 200)
    frame = pd.DataFrame({"Driver": driver, "pace": pace, "traffic_share": rng.random(400), "position": 5.0,
                          "x": 3.0 * pace + 2.0 * (driver == "A")})
    fixed = without_context(frame, ["x"])
    assert abs(np.corrcoef(fixed["x"] - 2.0 * (driver == "A"), pace)[0, 1]) < 0.3
    assert fixed.groupby("Driver")["x"].mean().diff().iloc[-1] == pytest.approx(-2.0, abs=0.2)


def test_incomplete_laps_are_kept_and_a_mostly_missing_column_is_dropped():
    from huella_extraer import with_incomplete_laps

    rows = [{"Driver": d, "LapNumber": lap, "typology": t, "Team": "X", "Compound": "HARD", "TyreLife": lap,
             "apex_speed_rel": lap + (d == "A"), "brake_point_rel": np.nan if t == "slow" or lap == 3 else 1.0 * lap}
            for d in "AB" for lap in range(1, 11) for t in ("slow", "medium")]
    out = with_incomplete_laps(pd.DataFrame(rows), [])
    assert len(out) == 20 and "slow__brake_point_rel" not in out
    assert out["medium__brake_point_rel"].isna().sum() == 2


def test_speed_only_and_real_corners_tell_a_corner_from_an_acceleration_zone():
    from huella_extraer import speed_only
    from huella_sensibilidad_2025 import real_corners

    x = np.linspace(0, 200, 21)
    corner = speed_only(pd.DataFrame({"Distance": x, "Speed": 150 + abs(x - 100)}))
    straight = speed_only(pd.DataFrame({"Distance": x, "Speed": 150 + x}))
    assert corner["pos_minima"] == pytest.approx(0.5) and straight["pos_minima"] == 0.0
    good = real_corners(pd.DataFrame([{"corner": "T1", **corner}, {"corner": "T2", **straight}]))
    assert good["T1"] and not good["T2"]


def test_braking_before_the_window_is_measured_back_to_the_pedal():
    from huella_extraer import braking_before

    lap = pd.DataFrame({"Distance": np.arange(0.0, 200.0, 10.0), "Brake": False})
    lap.loc[5:12, "Brake"] = True
    assert braking_before(lap, lap.iloc[8:15]) == 30.0
    assert braking_before(lap, lap.iloc[3:15]) == 0.0


def _long_table():
    """T1 frena y tiene ápice; T2 sólo acelera. BBB no frena en T3."""
    rows = []
    for driver in ("AAA", "BBB"):
        for lap in range(1, 21):
            for corner, position, drop, level in (("T1", 0.5, 80.0, 100.0), ("T2", 0.0, 0.0, 200.0), ("T3", 0.4, 50.0, 150.0)):
                rows.append({"Driver": driver, "LapNumber": lap, "Team": "X", "corner": corner, "typology": "medium",
                             "apex_speed_rel": level, "coast_frac": 0.1, "speed_min_position": position, "speed_drop_kmh": drop,
                             "brake_point_rel": np.nan if corner == "T3" and driver == "BBB" else level})
    return pd.DataFrame(rows)


def test_acceleration_only_zones_are_not_corners():
    from f1_style_clustering.features.aggregators import real_corner_names, speed_shape

    assert real_corner_names(_long_table()) == ["T1", "T3"]
    x = np.linspace(0, 200, 21)
    assert speed_shape(pd.DataFrame({"Distance": x, "Speed": 150 + abs(x - 100)}), 0.0, 5000.0) == pytest.approx((0.5, 100.0))
    assert speed_shape(pd.DataFrame({"Distance": x, "Speed": 150 + x}), 0.0, 5000.0) == pytest.approx((0.0, 0.0))


def test_corner_centering_removes_a_difference_made_by_which_corners_were_measured():
    from f1_style_clustering.features.aggregators import build_lap_style_matrix

    gap = {}
    for centering in ("typology", "corner"):
        frame = build_lap_style_matrix(None, long_df=_long_table(), corner_centering=centering, real_corners_only=True)
        medians = frame.groupby("Driver")["medium__brake_point_rel"].median()
        gap[centering] = abs(medians["AAA"] - medians["BBB"])
    assert gap["typology"] > 10 and gap["corner"] == 0


def test_a_rarely_measured_column_leaves_instead_of_the_laps():
    from f1_style_clustering.features.aggregators import build_lap_style_matrix

    table = _long_table()
    table.loc[(table["Driver"] == "BBB") & (table["LapNumber"] > 10), "brake_point_rel"] = np.nan
    strict = build_lap_style_matrix(None, long_df=table)
    kept = build_lap_style_matrix(None, long_df=table, min_column_coverage=0.95)
    assert len(strict) == 30 and "medium__brake_point_rel" in strict
    assert len(kept) == 40 and "medium__brake_point_rel" not in kept
    assert kept.attrs["lap_dropna"]["low_coverage_columns"] == ["medium__brake_point_rel"]


def test_prepare_style_matrix_reads_the_correction_from_the_config(monkeypatch):
    from f1_style_clustering.analysis import round2
    from f1_style_clustering.config import load_config, uncorrected_lap_matrix

    monkeypatch.setattr(round2, "resolve_selected_corners", lambda *a: (None, "prueba"))
    monkeypatch.setattr(round2, "extract_circuit_zones", lambda *a, **k: {})
    table = _long_table().assign(coast_frac=lambda d: np.linspace(0, 1, len(d)))
    size = {}
    for name, config in (("corregida", load_config()), ("original", uncorrected_lap_matrix(load_config()))):
        size[name] = len(round2.prepare_style_matrix(None, config, {}, long_df=table)["frame"])
    assert size == {"corregida": 40, "original": 40}
    table.loc[(table["Driver"] == "BBB"), "brake_point_rel"] = np.nan
    prepared = {name: round2.prepare_style_matrix(None, config, {}, long_df=table)["frame"]
                for name, config in (("corregida", load_config()), ("original", uncorrected_lap_matrix(load_config())))}
    assert len(prepared["corregida"]) == 40 and len(prepared["original"]) == 20
