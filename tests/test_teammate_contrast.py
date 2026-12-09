"""Synthetic checks for the teammate contrast. No FastF1 cache and no network."""

import numpy as np
import pandas as pd
import pytest

from f1_style_clustering.analysis.season_checks import traffic_flag
from f1_style_clustering.data.filters import filter_canonical_laps
from f1_style_clustering.analysis.teammate_cache import (
    field_inventory,
    missing_races,
    zones_keeping_duplicate_numbers,
)
from f1_style_clustering.analysis.teammate_contrast import (
    CacheIncomplete,
    _style_label,
    analyze_season,
    bh_rank1_threshold,
    block_bootstrap_inference,
    classify_ahead_gap,
    interval_excludes_zero,
    minimum_signflip_p,
    partition_deltas,
    partition_side,
    bh_qvalues,
    by_qvalues,
    canonical_pair,
    car_swap_signs,
    choose_pairs,
    classify_status,
    degeneracy,
    even_odd_deltas,
    fewest_races_pair,
    fit_mixed_model,
    format_interval,
    gap_seconds,
    is_traffic,
    lap_exclusion_reason,
    match_laps,
    minimum_detectable_effect,
    negative_control_rate,
    require_races,
    residual_sigma,
    shared_start_table,
    sign_consistency,
    signflip_pvalue,
    stint_signflip_pvalue,
    subsample_sign,
    trim_extreme,
    tyre_tolerance_signs,
    zone_has_samples,
    zone_identity,
)
from f1_style_clustering.analysis.teammate_preregistro import (
    CONFIRMATORY_CELLS,
    MER,
    MIN_MATCHED_LAPS,
    RACES_2025,
    SIGN_CONSISTENCY_MIN,
    TRAFFIC_GAP_S,
)
from f1_style_clustering.config import load_yaml
from f1_style_clustering.features.metrics import get_coast_frac, spatial_fraction


def test_preregistro_yaml_matches_module():
    cfg = load_yaml(
        __import__("pathlib").Path(__file__).resolve().parents[1] / "config" / "teammates_2025.yaml"
    )
    assert cfg["filters"]["traffic_gap_s"] == TRAFFIC_GAP_S
    assert cfg["filters"]["min_matched_laps"] == MIN_MATCHED_LAPS
    assert cfg["inference"]["sign_consistency_min"] == SIGN_CONSISTENCY_MIN
    assert cfg["mer"]["brake_point_rel"] == MER["brake_point_rel"]
    assert len(CONFIRMATORY_CELLS) == 10
    assert ("brake_point_rel", "fast") not in CONFIRMATORY_CELLS
    assert ("throttle_attack", "fast") not in CONFIRMATORY_CELLS
    text = (
        __import__("pathlib").Path(__file__).resolve().parents[1] / "docs" / "preregistro_companeros_2025.md"
    ).read_text(encoding="utf-8")
    assert "Δ ~ ΔTyreLife + compuesto + vuelta + (1|carrera) + (1|carrera:stint)" in text
    assert "2026-12-09" in text


def test_australia_does_not_pair_verstappen_with_tsunoda():
    entries = pd.DataFrame(
        [
            ("Australian Grand Prix", "VER", "Red Bull Racing", "Finished", 57),
            ("Australian Grand Prix", "LAW", "Red Bull Racing", "Finished", 57),
            ("Australian Grand Prix", "TSU", "Racing Bulls", "Finished", 57),
            ("Australian Grand Prix", "HAD", "Racing Bulls", "Finished", 44),
        ],
        columns=["race", "driver", "team", "status", "n_laps"],
    )
    shared = shared_start_table(entries)
    pairs = {(row.team, row.driver_a, row.driver_b) for row in shared.itertuples() if row.shared_start}
    assert ("Red Bull Racing", "LAW", "VER") in pairs
    assert not any("VER" in pair and "TSU" in pair for pair in pairs)
    chosen = choose_pairs(shared)
    red = chosen.loc[chosen["team"] == "Red Bull Racing"].iloc[0]
    assert (red["driver_a"], red["driver_b"]) == ("LAW", "VER")


def test_tie_is_deterministic_and_ignores_row_order():
    races = [f"R{i}" for i in range(5)]
    rows = []
    for race in races:
        for driver in ("AAA", "BBB", "CCC"):
            rows.append((race, driver, "Test Team", "Finished", 40))
    entries = pd.DataFrame(rows, columns=["race", "driver", "team", "status", "n_laps"])
    shared = shared_start_table(entries)
    laps = pd.DataFrame(
        [
            ("Test Team", "AAA", "BBB", 20),
            ("Test Team", "AAA", "CCC", 20),
            ("Test Team", "BBB", "CCC", 5),
        ],
        columns=["team", "driver_a", "driver_b", "n_comparable"],
    )
    first = choose_pairs(shared, laps)
    second = choose_pairs(shared.sample(frac=1, random_state=1), laps.iloc[::-1])
    assert first["driver_a"].tolist() == second["driver_a"].tolist()
    assert first["driver_b"].tolist() == second["driver_b"].tolist()
    winner = first.loc[first["elegida"]].iloc[0]
    assert (winner["driver_a"], winner["driver_b"]) == ("AAA", "BBB")
    assert canonical_pair("BBB", "AAA") == ("AAA", "BBB")


def test_status_keeps_disqualification_and_marks_dnf_dns():
    assert classify_status("Disqualified", 58) == "dsq"
    assert classify_status("Excluded", 58) == "dsq"
    assert classify_status("Finished", 57) == "finish"
    assert classify_status("+1 Lap", 56) == "finish"
    assert classify_status("Collision", 12) == "dnf"
    assert classify_status("Did not start", 0) == "dns"
    assert classify_status("DNS", 0) == "dns"
    assert classify_status("", 0) == "dns"


def test_never_crosses_compounds_and_tyre_window():
    laps = pd.DataFrame(
        [
            ("A", 10, "SOFT", 5, 1, 90.0),
            ("B", 30, "SOFT", 20, 3, 90.0),
            ("A", 12, "MEDIUM", 4, 1, 91.0),
            ("B", 14, "MEDIUM", 8, 1, 91.2),
            ("A", 20, "HARD", 6, 2, 92.0),
            ("B", 21, "HARD", 7, 2, 92.1),
        ],
        columns=["driver", "lap", "compound", "tyre_life", "stint", "lap_time"],
    )
    tight = match_laps(laps, tyre_tol=3)
    assert set(tight["compound"]) == {"HARD"}
    wider = match_laps(laps, tyre_tol=5)
    assert "MEDIUM" in set(wider["compound"])
    assert "SOFT" not in set(wider["compound"])


def test_matching_independent_of_order():
    rng = np.random.default_rng(0)
    rows = []
    for driver, shift in (("COL", 0), ("GAS", 1)):
        for lap in range(5, 25):
            rows.append((driver, lap, "MEDIUM", lap % 12, 1, 80 + shift * 0.1))
    frame = pd.DataFrame(rows, columns=["driver", "lap", "compound", "tyre_life", "stint", "lap_time"])
    a = match_laps(frame)
    b = match_laps(frame.sample(frac=1, random_state=3))
    assert a[["lap_a", "lap_b"]].to_numpy().tolist() == b[["lap_a", "lap_b"]].to_numpy().tolist()


def test_teammate_gap_stays_missing_when_they_are_not_the_car_ahead():
    from f1_style_clustering.analysis.teammate_extract import ahead_and_teammate_gaps

    telemetry = pd.DataFrame(
        {
            "DistanceToDriverAhead": [40.0, 80.0, 20.0],
            "Speed": [200.0, 180.0, 160.0],
            "DriverAhead": ["1", "1", "44"],
        }
    )
    ahead, mate = ahead_and_teammate_gaps(telemetry, teammate_number="44")
    assert ahead == pytest.approx(gap_seconds(20.0, 160.0))
    assert mate == pytest.approx(gap_seconds(20.0, 160.0))
    _, missing = ahead_and_teammate_gaps(telemetry, teammate_number="63")
    assert not np.isfinite(missing)


def test_session_gaps_are_counted_once_and_retirement_uses_half_the_leader():
    from f1_style_clustering.analysis.teammate_pilot import retirement_proxy, unique_session_gaps
    from f1_style_clustering.analysis.teammate_preregistro import MIN_VALID_RACES

    clock = pd.to_timedelta(np.array([0.0, 0.2, 2.0, 2.2]), unit="s")
    frame = pd.DataFrame({"SessionTime": clock})
    assert unique_session_gaps({"1": frame, "2": frame}) == 1
    assert retirement_proxy(24, 53) == "dnf"
    assert retirement_proxy(52, 53) == "finish"
    assert MIN_VALID_RACES == 8


def test_deleted_flag_with_missing_values_does_not_crash():
    class _Laps:
        def __init__(self, df):
            self._df = df.reset_index(drop=True)
            self.columns = self._df.columns
            self.empty = self._df.empty

        def copy(self):
            return _Laps(self._df.copy())

        def __getitem__(self, key):
            return self._df[key]

        def __setitem__(self, key, value):
            self._df[key] = value
            self.columns = self._df.columns

        def pick_accurate(self):
            return self

        def pick_wo_box(self):
            return self

        def pick_not_deleted(self):
            return _Laps(self._df.loc[~self._df["Deleted"]].copy())

        def pick_track_status(self, status, how="equals"):
            return self

    frame = pd.DataFrame(
        {
            "Driver": ["A", "A", "A"],
            "Deleted": [None, True, False],
            "IsAccurate": [True, True, True],
        }
    )
    kept = filter_canonical_laps(_Laps(frame), green_only=False)
    assert list(kept["Driver"]) == ["A", "A"]
    assert bool(kept["Deleted"].iloc[0]) is False


def test_traffic_thresholds_and_published_hungary_metres():
    assert is_traffic(1.2, 1.5) is True
    assert is_traffic(1.8, 1.5) is False
    assert is_traffic(1.2, 1.0) is False
    assert is_traffic(1.8, 2.0) is True
    assert is_traffic(float("nan"), 1.5) is False
    assert gap_seconds(25.9, 200) < 1.5
    assert traffic_flag(25.9) is True
    assert traffic_flag(73.3) is False
    row = pd.Series(
        {
            "track_status": "1",
            "compound": "MEDIUM",
            "pit": False,
            "lap": 10,
            "deleted": False,
            "accurate": True,
            "gap_ahead_s": 1.2,
            "gap_teammate_s": 5.0,
        }
    )
    assert lap_exclusion_reason(row, last_lap=70, has_deleted=True, has_accuracy=True) == "trafico"
    clear = row.copy()
    clear["gap_ahead_s"] = 3.0
    assert lap_exclusion_reason(clear, last_lap=70, has_deleted=True, has_accuracy=True) is None
    mate = clear.copy()
    mate["gap_teammate_s"] = 0.4
    assert lap_exclusion_reason(mate, last_lap=70, has_deleted=True, has_accuracy=True) == "gap_companero"
    yellow = clear.copy()
    yellow["track_status"] = "2"
    assert lap_exclusion_reason(yellow, last_lap=70) == "track_status"
    wet = clear.copy()
    wet["compound"] = "INTERMEDIATE"
    assert lap_exclusion_reason(wet, last_lap=70) == "compuesto"


def test_degenerate_feature_does_not_report_a_zero_interval():
    flag = degeneracy([0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [0.0, 0.0, 0.0])
    assert flag["flag_degenerada"] is True
    assert flag["n_diff_cero"] == 3
    assert format_interval(0.0, 0.0, True) == ""
    p = np.array([1.0, 0.01, 0.2])
    q = bh_qvalues(p)
    assert q[1] < q[2] < q[0]
    by = by_qvalues(p)
    assert by[1] >= q[1]


def test_signflip_is_stint_level_and_calibrated():
    deltas = np.array([1.0, 1.0, 1.0, -1.0])
    # Two stints of the same sign and one of the opposite: flipping laps inside
    # a stint is not the null. The stint statistics are (1, 1, -1).
    p_stint = stint_signflip_pvalue(deltas, ["s1", "s1", "s2", "s3"], seed=42)
    p_lap = signflip_pvalue(deltas, seed=42)
    assert p_stint != p_lap or deltas.size <= 2
    zeros = signflip_pvalue(np.zeros(6))
    assert zeros == 1.0
    rng = np.random.default_rng(42)
    rejects = 0
    sims = 80
    for i in range(sims):
        sample = rng.normal(0, 1, size=8)
        if signflip_pvalue(sample, seed=1000 + i) < 0.05:
            rejects += 1
    assert rejects <= 12


def test_trim_removes_only_the_extreme_tail():
    values = np.concatenate([np.linspace(-0.2, 0.2, 99), [50.0]])
    trimmed = trim_extreme(values, 0.01)
    assert 50.0 not in trimmed
    assert trim_extreme(np.arange(10), 0.01).size == 10


def test_duplicate_corner_numbers_both_survive_and_short_windows_need_two_samples():
    corners = pd.DataFrame({"Number": [1, 1, 2], "Distance": [626.0, 820.0, 1500.0]})
    zones = zones_keeping_duplicate_numbers(corners, track_length=4000)
    assert zone_identity(1, 626) in zones
    assert zone_identity(1, 820) in zones
    assert zone_has_samples(1) is False
    assert zone_has_samples(2) is True


def test_subsample_keeps_the_sign_of_a_spatial_fraction():
    distance = np.linspace(0, 100, 41)
    brake_a = distance < 60
    brake_b = distance < 30
    full_a = spatial_fraction(pd.DataFrame({"Distance": distance}), brake_a)
    full_b = spatial_fraction(pd.DataFrame({"Distance": distance}), brake_b)
    half = np.arange(0, distance.size, 2)
    half_a = spatial_fraction(pd.DataFrame({"Distance": distance[half]}), brake_a[half])
    half_b = spatial_fraction(pd.DataFrame({"Distance": distance[half]}), brake_b[half])
    assert subsample_sign(full_a - full_b, half_a - half_b)
    coast = get_coast_frac(
        pd.DataFrame(
            {
                "Distance": distance,
                "Throttle": np.where(distance < 50, 0, 100),
                "Brake": False,
            }
        )
    )
    assert np.isfinite(coast)


def test_mde_does_not_depend_on_the_season_effect():
    structure = [[4, 4, 4] for _ in range(8)]
    base = minimum_detectable_effect(structure, sigma=1.0, mer=0.5, n_sim=40, seed=42)
    # Shifting every race by a constant is what residual_sigma removes.
    deltas = np.concatenate([np.full(12, 5.0 + race) for race in range(8)])
    races = np.repeat(np.arange(8), 12)
    noise = np.tile(np.linspace(-0.2, 0.2, 12), 8)
    sigma = residual_sigma(deltas + noise, races)
    assert sigma < 1
    assert base["mde"] is not None and base["mde"] > 0
    assert base["mde_sobre_sd"] >= 0.05


def test_mixed_model_reports_convergence_and_a_second_optimizer():
    rng = np.random.default_rng(1)
    rows = []
    for race in range(8):
        for stint in range(2):
            for lap in range(4):
                rows.append(
                    {
                        "race": f"R{race}",
                        "stint": stint,
                        "compound": "MEDIUM",
                        "d_tyre_life": 0.0,
                        "lap": float(lap),
                        "delta": 2.0 + rng.normal(0, 0.05),
                    }
                )
    fitted = fit_mixed_model(pd.DataFrame(rows), seed=42)
    assert fitted["converged"] is True
    assert fitted["intercept"] is not None
    assert abs(fitted["intercept"] - 2.0) < 0.5
    assert fitted["signo_estable"] is True


def test_fewest_pair_tie_is_the_lexicographic_last():
    frame = pd.DataFrame(
        [
            ("Aston Martin", "ALO", "STR", 8),
            ("Alpine", "COL", "GAS", 8),
            ("Ferrari", "HAM", "LEC", 12),
        ],
        columns=["team", "driver_a", "driver_b", "n_carreras"],
    )
    assert fewest_races_pair(frame) == ("Aston Martin", "ALO", "STR")


def test_leader_with_nan_distance_is_clean_air_and_a_hole_stays_missing():
    leader = classify_ahead_gap([np.nan, np.nan], [310.0, 312.0], position=1, driver_ahead=[np.nan, np.nan])
    assert leader == float("inf")
    nobody = classify_ahead_gap([np.nan, np.nan], [200.0, 200.0], position=4, driver_ahead=["", ""])
    assert nobody == float("inf")
    hole = classify_ahead_gap([np.nan, np.nan], [200.0, 200.0], position=4, driver_ahead=["44", "44"])
    assert np.isnan(hole)
    absent = classify_ahead_gap(None, [200.0], position=4, driver_ahead=None)
    assert np.isnan(absent)
    row = pd.Series(
        {
            "track_status": "1",
            "compound": "MEDIUM",
            "pit": False,
            "lap": 10,
            "deleted": False,
            "accurate": True,
            "gap_ahead_s": np.nan,
            "gap_teammate_s": np.nan,
            "position": 1,
        }
    )
    assert lap_exclusion_reason(row, last_lap=70, has_deleted=True, has_accuracy=True) is None
    follower = row.copy()
    follower["position"] = 4
    assert lap_exclusion_reason(follower, last_lap=70, has_deleted=True, has_accuracy=True) == "sin_gap"


def test_alternating_blocks_of_three_and_the_even_odd_sensitivity():
    assert [partition_side(lap, "bloques") for lap in range(1, 10)] == ["A", "A", "A", "B", "B", "B", "A", "A", "A"]
    rows = []
    for lap in range(1, 19):
        rows.append({"race": "R", "lap": lap, "compound": "MEDIUM", "tyre_life": float(lap), "stint": 1})
    laps = pd.DataFrame(rows)
    values = pd.Series(np.where(((laps["lap"] - 1) // 3) % 2 == 0, 0.0, 1.0))
    deltas = partition_deltas(laps, values, mode="bloques")
    assert not deltas.empty
    assert (deltas["d_lap"].abs() <= 2).all()
    assert (deltas["delta"] < 0).all()


def test_block_bootstrap_null_is_near_five_percent_and_a_shift_rejects():
    rng = np.random.default_rng(0)
    rejections = 0
    n_sim = 200
    for draw in range(n_sim):
        deltas = rng.normal(0.0, 1.0, size=36)
        fitted = block_bootstrap_inference(deltas, np.ones(36), n_boot=300, seed=1000 + draw)
        rejections += int(fitted["p"] < 0.05)
    rate = rejections / n_sim
    assert 0.01 <= rate <= 0.10
    shifted = block_bootstrap_inference(rng.normal(1.2, 0.25, size=48), np.ones(48), n_boot=400, seed=7)
    assert shifted["p"] < 0.05
    assert shifted["ic_excluye_cero"] is True


def test_signflip_floor_at_eight_races_misses_the_rank1_bh_threshold():
    # Ten cells per pair. Rank-1 BH is 0.05/10. Eight races cannot reach it.
    assert len(CONFIRMATORY_CELLS) == 10
    threshold = bh_rank1_threshold(10)
    assert threshold == pytest.approx(0.005)
    assert minimum_signflip_p(8) == pytest.approx(2 / 256)
    assert minimum_signflip_p(8) > threshold
    assert minimum_signflip_p(9) < threshold
    text = (
        __import__("pathlib").Path(__file__).resolve().parents[1] / "docs" / "addendum_companeros_2025_ronda3.md"
    ).read_text(encoding="utf-8")
    assert "2026-12-09" in text
    assert "2/256" in text
    assert "no se cambia" in text
    assert "no es un cambio de la regla" in text


def test_zone_intervals_outside_zero_come_from_zonas_csv():
    from pathlib import Path

    zonas = pd.read_csv(
        Path(__file__).resolve().parents[1] / "docs" / "companeros_equipo_2025" / "piloto" / "zonas.csv"
    )
    zonas["fuera"] = zonas["IC95_boot"].map(interval_excludes_zero) & ~zonas["flag_degenerada"].fillna(False)
    trail = zonas.loc[
        (zonas["driver_a"] == "NOR")
        & (zonas["feature"] == "trail_brake_frac")
        & (zonas["tipologia"] == "slow")
        & zonas["fuera"]
    ]
    brake = zonas.loc[
        (zonas["driver_a"] == "NOR")
        & (zonas["feature"] == "brake_point_rel")
        & (zonas["tipologia"] == "medium")
        & zonas["fuera"]
    ]
    assert len(trail) == 1
    assert brake.empty


def test_shared_traffic_columns_also_drop_a_close_teammate():
    from f1_style_clustering.analysis.teammate_pilot import _shared_keep

    row = pd.Series({"gap_teammate_s": 0.4, "gap_ahead_s": 3.0, "nearest_end_m": 80.0, "ahead_min_m": 80.0})
    assert _shared_keep(row) is False
    clear = row.copy()
    clear["gap_teammate_s"] = 2.0
    assert _shared_keep(clear) is True


def test_six_and_seven_races_are_descriptive_and_eight_stays_the_gate():
    base = {"rol": "principal", "flag_degenerada": False, "forma": True, "supera_mer": False, "consistente": False, "q_FDR": 1.0}
    assert _style_label(pd.Series({**base, "n_carreras": 6})) == "descriptiva"
    assert _style_label(pd.Series({**base, "n_carreras": 7})) == "descriptiva"
    assert _style_label(pd.Series({**base, "n_carreras": 5})) == "pocas_carreras"


def test_negative_control_detects_a_planted_even_odd_gap_and_ignores_a_flat_line():
    rows = []
    for race in range(8):
        for lap in range(2, 22):
            rows.append({"race": f"R{race}", "lap": lap, "compound": "HARD", "tyre_life": lap, "stint": 1 + (lap > 12)})
    laps = pd.DataFrame(rows)
    flat = even_odd_deltas(laps, pd.Series(np.zeros(len(laps))))
    planted_values = np.where(laps["lap"] % 2 == 0, 1.0, 0.0)
    planted = even_odd_deltas(laps, pd.Series(planted_values))
    flat_rate = negative_control_rate({"flat": flat})
    planted_rate = negative_control_rate({"planted": planted})
    assert flat_rate["tasa"] == 0.0
    assert planted_rate["tasa"] == 1.0
    assert flat_rate["interpretar"] is True


def test_car_swap_is_exploratory_and_reexpresses_the_sign():
    season = pd.DataFrame(
        [
            {
                "rol": "principal",
                "team": "Red Bull Racing",
                "driver_a": "LAW",
                "driver_b": "VER",
                "feature": "coast_frac",
                "tipologia": "slow",
                "efecto": 0.2,
            },
            {
                "rol": "principal",
                "team": "Racing Bulls",
                "driver_a": "HAD",
                "driver_b": "LAW",
                "feature": "coast_frac",
                "tipologia": "slow",
                "efecto": -0.1,
            },
        ]
    )
    swap = car_swap_signs(season, "coast_frac", "slow")
    law = swap.loc[swap["driver"] == "LAW"].set_index("team")["efecto"]
    assert law["Red Bull Racing"] == pytest.approx(0.2)
    assert law["Racing Bulls"] == pytest.approx(0.1)


def _season_fixture():
    races = [f"R{i}" for i in range(8)]
    entry_rows = []
    lap_rows = []
    zone_rows = []
    for race in races:
        for driver in ("COL", "GAS"):
            entry_rows.append((race, driver, "Alpine", "Finished", 14))
        entry_rows.append((race, "VER", "Red Bull Racing", "Finished", 14))
        entry_rows.append((race, "LAW", "Red Bull Racing", "Did not start", 0))
        for driver, base in (("COL", 0.40), ("GAS", 0.10)):
            for lap in range(1, 15):
                stint = 1 if lap <= 7 else 2
                wobble = 0.01 * ((lap % 3) - 1)
                lap_rows.append(
                    {
                        "race": race,
                        "driver": driver,
                        "lap": lap,
                        "compound": "MEDIUM",
                        "tyre_life": float(lap if lap < 8 else lap - 7),
                        "stint": stint,
                        "lap_time": 80.0 + (0.05 if driver == "GAS" else 0.0),
                        "gap_ahead_s": 4.0,
                        "gap_teammate_s": 3.0,
                        "track_status": "1",
                        "pit": False,
                        "speed_trap": 320.0,
                    }
                )
                zone_rows.append(
                    {
                        "race": race,
                        "driver": driver,
                        "lap": lap,
                        "zone": "Turn_1_626",
                        "typology": "slow",
                        "n_samples": 4,
                        "trail_brake_frac": base + (wobble if driver == "COL" else 0.0),
                        "coast_frac": 0.2,
                        "brake_point_rel": 100.0,
                        "throttle_attack": 40.0,
                        "apex_speed_rel": 90.0,
                        "full_throttle_frac": 0.5,
                        "drs": False,
                    }
                )
    # A retired teammate race must stay NA and must not be imputed.
    entry_rows.append(("DNF GP", "COL", "Alpine", "Collision", 8))
    entry_rows.append(("DNF GP", "GAS", "Alpine", "Finished", 50))
    entries = pd.DataFrame(entry_rows, columns=["race", "driver", "team", "status", "n_laps"])
    return entries, pd.DataFrame(lap_rows), pd.DataFrame(zone_rows)


def test_useful_fraction_ignores_the_traffic_cut():
    """Útil is green and dry, before the 1.5 s cut. Traffic does not empty the race."""
    lap_rows = []
    zone_rows = []
    for driver in ("NOR", "PIA"):
        for lap in range(1, 23):
            clear = 4 <= lap <= 15
            lap_rows.append(
                {
                    "race": "Italian Grand Prix",
                    "driver": driver,
                    "lap": lap,
                    "compound": "MEDIUM",
                    "tyre_life": float(lap),
                    "stint": 1,
                    "lap_time": 80.0,
                    "gap_ahead_s": 4.0 if clear else 0.2,
                    "gap_teammate_s": 3.0,
                    "track_status": "1",
                    "pit": False,
                    "accurate": True,
                    "deleted": False,
                    "speed_trap": 320.0,
                }
            )
            zone_rows.append(
                {
                    "race": "Italian Grand Prix",
                    "driver": driver,
                    "lap": lap,
                    "zone": "T1",
                    "typology": "slow",
                    "n_samples": 4,
                    "trail_brake_frac": 0.2,
                    "coast_frac": 0.1,
                    "brake_point_rel": 80.0,
                    "throttle_attack": 30.0,
                    "apex_speed_rel": 90.0,
                    "full_throttle_frac": 0.4,
                }
            )
    entries = pd.DataFrame(
        [
            ("Italian Grand Prix", "NOR", "McLaren", "Finished", 22),
            ("Italian Grand Prix", "PIA", "McLaren", "Finished", 22),
        ],
        columns=["race", "driver", "team", "status", "n_laps"],
    )
    tables = analyze_season(
        entries,
        pd.DataFrame(lap_rows),
        pd.DataFrame(zone_rows),
        n_boot=5,
        n_power=5,
        min_valid_races=1,
        fit_mixed=False,
    )
    motivo = tables["carrera"]["motivo_NA"].iloc[0]
    assert motivo != "pocas_vueltas_carrera"


def test_season_fixture_schema_decision_and_determinism(caplog):
    entries, laps, zones = _season_fixture()
    with caplog.at_level("INFO"):
        tables = analyze_season(entries, laps, zones, n_boot=30, n_power=20, seed=42, fit_mixed=False)
    again = analyze_season(entries, laps, zones, n_boot=30, n_power=20, seed=42, fit_mixed=False)
    assert tables["hash"].iloc[0]["sha256"] == again["hash"].iloc[0]["sha256"]
    carrera = tables["carrera"]
    for column in (
        "team",
        "driver_a",
        "driver_b",
        "race",
        "n_comparables",
        "motivo_NA",
        "compuesto",
        "tolerancia_edad",
        "n_zonas_validas",
    ):
        assert column in carrera.columns
    alpine = carrera.loc[(carrera["team"] == "Alpine") & (carrera["rol"] == "principal")]
    dnf = alpine.loc[alpine["race"] == "DNF GP"].iloc[0]
    assert dnf["motivo_NA"] == "dnf"
    assert dnf["n_comparables"] == 0
    valid = alpine.loc[alpine["motivo_NA"] == ""]
    assert len(valid) == 8
    assert (valid["n_comparables"] >= MIN_MATCHED_LAPS).all()
    assert "motivo_NA" in caplog.text
    zonas = tables["zonas"]
    for column in ("diff_mediana", "IC95_boot", "p_perm", "q_FDR", "flag_degenerada"):
        assert column in zonas.columns
    coast = zonas.loc[zonas["feature"] == "coast_frac"]
    assert coast["flag_degenerada"].all()
    assert (coast["IC95_boot"] == "").all()
    assert (coast["p_perm"] == 1).all()
    season = tables["temporada"]
    trail = season.loc[
        (season["feature"] == "trail_brake_frac") & (season["tipologia"] == "slow") & (season["rol"] == "principal")
    ].iloc[0]
    assert trail["efecto"] == pytest.approx(0.3, abs=0.02)
    assert trail["q_FDR"] < 0.05
    assert bool(trail["consistente"])
    assert trail["estilo"] == "estilo"
    assert trail["n_familia"] == 4
    survival = tables["supervivencia"]
    assert not survival.empty
    assert tables["mde"].loc[tables["mde"]["feature"] == "trail_brake_frac", "sigma"].notna().all()
    red = tables["duplas"].loc[tables["duplas"]["team"] == "Red Bull Racing"]
    assert red.empty or not ((red["driver_a"] == "TSU") & (red["driver_b"] == "VER")).any()


def test_tyre_sensitivity_keeps_the_sign_when_extra_pairs_agree():
    rows = []
    zone_rows = []
    for driver, tyre_shift, level in (("COL", 0, 0.4), ("GAS", 4, 0.1)):
        for lap in (10, 11):
            rows.append((driver, lap, "SOFT", lap + tyre_shift, 1, 88.0))
            zone_rows.append(
                {
                    "driver": driver,
                    "lap": lap,
                    "zone": "T1",
                    "typology": "slow",
                    "n_samples": 3,
                    "trail_brake_frac": level,
                }
            )
    # The shifted tyre ages are 4 laps apart, so tolerance 3 misses them and 5 catches them.
    laps = pd.DataFrame(rows, columns=["driver", "lap", "compound", "tyre_life", "stint", "lap_time"])
    # Put both drivers on the same laps with a tyre gap of 4.
    laps = pd.DataFrame(
        [
            ("COL", 10, "SOFT", 8, 1, 88.0),
            ("GAS", 10, "SOFT", 4, 1, 88.0),
            ("COL", 16, "SOFT", 6, 2, 89.0),
            ("GAS", 16, "SOFT", 6, 2, 89.0),
        ],
        columns=["driver", "lap", "compound", "tyre_life", "stint", "lap_time"],
    )
    zones = pd.DataFrame(
        [
            {"driver": "COL", "lap": 10, "zone": "T1", "typology": "slow", "n_samples": 3, "trail_brake_frac": 0.5},
            {"driver": "GAS", "lap": 10, "zone": "T1", "typology": "slow", "n_samples": 3, "trail_brake_frac": 0.2},
            {"driver": "COL", "lap": 16, "zone": "T1", "typology": "slow", "n_samples": 3, "trail_brake_frac": 0.5},
            {"driver": "GAS", "lap": 16, "zone": "T1", "typology": "slow", "n_samples": 3, "trail_brake_frac": 0.2},
        ]
    )
    signs = tyre_tolerance_signs(laps, zones, "COL", "GAS", "trail_brake_frac", "slow")
    assert signs["signos"][3] == 1
    assert signs["signos"][5] == 1
    assert signs["signos"][8] == 1
    assert signs["estable"] is True


def test_missing_cache_fails_loudly(tmp_path):
    with pytest.raises(CacheIncomplete) as exc:
        require_races([])
    assert len(exc.value.missing) == 24
    assert missing_races(tmp_path) == list(RACES_2025)
    inventory = field_inventory(files_absent=True)
    assert inventory["campos"]["TrackStatus"] == "no_verificado_cache_ausente"
    assert inventory["campos"]["SpeedST"] == "no_verificado_cache_ausente"
    assert inventory["campos"]["DistanceToDriverAhead"] == "no_verificado_cache_ausente"


def test_cache_script_exits_when_a_race_is_missing(tmp_path):
    import importlib.util

    path = __import__("pathlib").Path(__file__).resolve().parents[1] / "scripts" / "companeros_equipo_2025.py"
    spec = importlib.util.spec_from_file_location("companeros_equipo_2025", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    code = module.main(["--cache", str(tmp_path / "cache"), "--out", str(tmp_path / "out")])
    assert code == 0
    payload = __import__("json").loads((tmp_path / "out" / "limitacion_cache.json").read_text(encoding="utf-8"))
    assert payload["n_faltan"] == 24
    assert payload["descarga"] is False
    assert payload["efectos"] is None
    assert len(payload["preregistro_commit"]) == 40
    assert (tmp_path / "out" / "duplas.csv").exists()


def test_sign_consistency_needs_both_shares():
    effects = [1, 1, 1, 1, 1, 1, 1, -1]
    weights = [1, 1, 1, 1, 1, 1, 1, 10]
    result = sign_consistency(effects, weights)
    assert result["sin_ponderar"] >= SIGN_CONSISTENCY_MIN
    assert result["ponderada"] < SIGN_CONSISTENCY_MIN
    assert result["consistente"] is False


def test_published_sources_match_the_pair_census_and_flag_rain(tmp_path):
    from f1_style_clustering.analysis.teammate_published import (
        is_wet_histogram,
        load_published,
        pair_counts,
        run_published,
    )

    root = __import__("pathlib").Path(__file__).resolve().parents[1]
    pairs, profiles = load_published(root)
    assert "distance" not in pairs.columns
    assert "mediana" not in profiles.columns
    counts = pair_counts(pairs)
    expected = {
        ("Haas F1 Team", "BEA", "OCO"): 24,
        ("Ferrari", "HAM", "LEC"): 23,
        ("Mercedes", "ANT", "RUS"): 22,
        ("McLaren", "NOR", "PIA"): 21,
        ("Williams", "ALB", "SAI"): 21,
        ("Aston Martin", "ALO", "STR"): 20,
        ("Kick Sauber", "BOR", "HUL"): 20,
        ("Racing Bulls", "HAD", "LAW"): 19,
        ("Red Bull Racing", "TSU", "VER"): 18,
        ("Alpine", "COL", "GAS"): 17,
        ("Alpine", "DOO", "GAS"): 3,
        ("Red Bull Racing", "LAW", "VER"): 2,
        ("Racing Bulls", "HAD", "TSU"): 1,
    }
    for key, n in expected.items():
        assert int(counts.loc[key]) == n
    doo = set(pairs.loc[(pairs.driver_a == "DOO") & (pairs.driver_b == "GAS"), "carrera"])
    law = set(pairs.loc[(pairs.driver_a == "LAW") & (pairs.driver_b == "VER"), "carrera"])
    had = set(pairs.loc[(pairs.driver_a == "HAD") & (pairs.driver_b == "TSU"), "carrera"])
    assert doo == {"China", "Japón", "Baréin"}
    assert law == {"Australia", "China"}
    assert had == {"China"}
    assert is_wet_histogram("INTERMEDIATE:32;MEDIUM:2") is True
    assert is_wet_histogram("MEDIUM:20;HARD:10") is False
    tables = run_published(root, tmp_path)
    australia = tables["carrera"].loc[
        (tables["carrera"]["race"] == "Australia") & (tables["carrera"]["rol"] == "principal")
    ]
    assert (australia["motivo_NA"] == "lluvia_o_mixta").all()
    assert tables["temporada"]["motivo"].eq("sin_matriz_de_vueltas").all()
    assert tables["mde"]["mde"].isna().all()


def test_fifty_percent_useful_laps_drop_the_race():
    entries = pd.DataFrame(
        [("Wet GP", "COL", "Alpine", "Finished", 10), ("Wet GP", "GAS", "Alpine", "Finished", 10)],
        columns=["race", "driver", "team", "status", "n_laps"],
    )
    rows = []
    for driver in ("COL", "GAS"):
        for lap in range(1, 11):
            rows.append(
                {
                    "race": "Wet GP",
                    "driver": driver,
                    "lap": lap,
                    "compound": "WET" if lap > 5 else "MEDIUM",
                    "tyre_life": float(lap),
                    "stint": 1,
                    "lap_time": 100.0,
                    "gap_ahead_s": 5.0,
                    "gap_teammate_s": 5.0,
                    "track_status": "1",
                    "pit": False,
                }
            )
    tables = analyze_season(entries, pd.DataFrame(rows), pd.DataFrame(), n_boot=5, n_power=5, fit_mixed=False)
    motivo = tables["carrera"].iloc[0]["motivo_NA"]
    assert motivo == "lluvia_o_mixta"
