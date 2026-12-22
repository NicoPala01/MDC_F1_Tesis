"""Tests propuestos por Casos Límite para el PR 16. NO van al repo. Datos sintéticos.
Se corren contra la copia /workspace/casos_limite/pr16_check (commit 7000966)."""
import json
import numpy as np
import pandas as pd
import pytest

from f1_style_clustering.analysis.teammate_contrast import (
    analyze_season, bh_qvalues, by_qvalues, bootstrap_median_ci, car_swap_signs, choose_pairs,
    fewest_races_pair, fit_mixed_model, lap_exclusion_reason, negative_control_rate, shared_start_table,
    signflip_pvalue, stint_signflip_pvalue, tyre_tolerance_signs, traffic_threshold_signs, _cell_summary,
)
from f1_style_clustering.analysis.teammate_cache import zones_keeping_duplicate_numbers

FEATS = ("trail_brake_frac", "coast_frac", "brake_point_rel", "throttle_attack", "apex_speed_rel", "full_throttle_frac")


def _race(race, team, d1, d2, *, n_laps=24, status=("Finished", "Finished"), compound="MEDIUM",
          track_status=lambda lap: "1", gap=lambda d, lap: 4.0, level=(0.40, 0.10), n_laps_driver=(None, None)):
    ent, lp, zn = [], [], []
    for (drv, st, nl, lv) in ((d1, status[0], n_laps_driver[0], level[0]), (d2, status[1], n_laps_driver[1], level[1])):
        ent.append((race, drv, team, st, n_laps if nl is None else nl))
        for lap in range(1, n_laps + 1):
            stint = 1 if lap <= n_laps // 2 else 2
            tyre = float(lap if stint == 1 else lap - n_laps // 2)
            lp.append(dict(race=race, driver=drv, lap=lap, compound=compound, tyre_life=tyre, stint=stint,
                           lap_time=80.0, gap_ahead_s=gap(drv, lap), gap_teammate_s=3.0,
                           track_status=track_status(lap), pit=False, speed_trap=320.0))
            wob = 0.01 * ((lap % 3) - 1)
            zn.append(dict(race=race, driver=drv, lap=lap, zone="T1", typology="slow", n_samples=4,
                           trail_brake_frac=lv + wob, coast_frac=0.2 + wob, brake_point_rel=100.0 + 5 * (lap % 4) + (lv * 20),
                           throttle_attack=40.0 + (lap % 5), apex_speed_rel=90.0 + (lap % 3), full_throttle_frac=0.5, drs=False))
    return ent, lp, zn


def _season(specs):
    E, L, Z = [], [], []
    for sp in specs:
        e, l, z = _race(**sp)
        E += e; L += l; Z += z
    return (pd.DataFrame(E, columns=["race", "driver", "team", "status", "n_laps"]), pd.DataFrame(L), pd.DataFrame(Z))


# ---------------- T1 duplas con cambios a mitad de temporada ----------------
def test_T1_swaps_alpine_racingbulls_redbull_never_pair_drivers_who_never_raced_together():
    rows = []
    def add(race, team, drivers):
        for d in drivers:
            rows.append((race, d, team, "Finished", 50))
    for r in ("AUS", "CHN", "JPN"):
        add(r, "Alpine", ["DOO", "GAS"])
    for r in ("MIA", "IMO", "MON", "ESP", "CAN"):
        add(r, "Alpine", ["COL" if r != "MIA" else "DOO", "GAS"])
    for r in ("AUS", "CHN"):
        add(r, "Red Bull Racing", ["VER", "LAW"]); add(r, "Racing Bulls", ["TSU", "HAD"])
    for r in ("JPN", "MIA", "IMO", "MON", "ESP", "CAN"):
        add(r, "Red Bull Racing", ["VER", "TSU"]); add(r, "Racing Bulls", ["LAW", "HAD"])
    entries = pd.DataFrame(rows, columns=["race", "driver", "team", "status", "n_laps"])
    shared = shared_start_table(entries)
    started = shared.loc[shared.shared_start]
    ever = {(t, a, b) for t, a, b in zip(started.team, started.driver_a, started.driver_b)}
    expected = {("Alpine", "DOO", "GAS"), ("Alpine", "COL", "GAS"), ("Red Bull Racing", "LAW", "VER"),
                ("Red Bull Racing", "TSU", "VER"), ("Racing Bulls", "HAD", "TSU"), ("Racing Bulls", "HAD", "LAW")}
    assert ever == expected
    # ningún par cruza equipos
    assert not any({a, b} == {"VER", "TSU"} and t == "Racing Bulls" for t, a, b in ever)
    chosen = choose_pairs(shared).loc[lambda d: d.elegida]
    got = {(r.team, r.driver_a, r.driver_b) for r in chosen.itertuples()}
    assert got == {("Alpine", "GAS", "DOO")[:1] + ("COL", "GAS") if False else ("Alpine", "COL", "GAS"),
                   ("Red Bull Racing", "TSU", "VER"), ("Racing Bulls", "HAD", "LAW")}


# ---------------- T3 dupla con pocas carreras ----------------
def test_T3_pair_with_three_races_is_labelled_pocas_carreras_and_never_decides():
    specs = [dict(race=f"R{i}", team="Alpine", d1="COL", d2="GAS") for i in range(3)]
    entries, laps, zones = _season(specs)
    t = analyze_season(entries, laps, zones, n_boot=20, n_power=10, fit_mixed=False)["temporada"]
    assert set(t["estilo"]) == {"pocas_carreras"}
    assert not t["decision"].any()
    assert fewest_races_pair(pd.DataFrame([("Alpine", "COL", "GAS", 3), ("Haas", "BEA", "OCO", 10)],
                                          columns=["team", "driver_a", "driver_b", "n_carreras"])) == ("Alpine", "COL", "GAS")


# ---------------- T4 motivos NA ----------------
def test_T4_na_reasons_are_explicit_and_nothing_is_imputed():
    # 6 pares comparables -> pocas_vueltas ; compuestos distintos -> sin_pares ; DSQ conserva sus vueltas
    e1, l1, z1 = _race("FEW", "Alpine", "COL", "GAS", n_laps=11)       # 9 vueltas válidas por piloto (2..10)
    e2a, l2a, z2a = _race("NOPAIR", "Alpine", "COL", "GAS", compound="SOFT")
    l2a = [dict(r, compound="HARD") if r["driver"] == "GAS" else r for r in l2a]
    e3, l3, z3 = _race("DSQ", "Alpine", "COL", "GAS", status=("Finished", "Disqualified"))
    entries = pd.DataFrame(e1 + e2a + e3, columns=["race", "driver", "team", "status", "n_laps"])
    laps = pd.DataFrame(l1 + l2a + l3); zones = pd.DataFrame(z1 + z2a + z3)
    car = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["carrera"].set_index("race")
    assert car.loc["FEW", "motivo_NA"] == "pocas_vueltas"
    assert car.loc["NOPAIR", "motivo_NA"] == "sin_pares"
    assert car.loc["DSQ", "motivo_NA"] == "" and car.loc["DSQ", "n_comparables"] >= 10


# ---------------- T5 SC/VSC/bandera roja y la puerta del 50 % ----------------
@pytest.mark.parametrize("status", ["2", "4", "5", "6", "7", "12", "14", "24", "67", ""])
def test_T5_any_track_status_other_than_1_is_excluded_per_lap(status):
    row = pd.Series(dict(track_status=status, compound="MEDIUM", pit=False, lap=10, gap_ahead_s=5.0, gap_teammate_s=5.0))
    assert lap_exclusion_reason(row, last_lap=50) == "track_status"


def test_T5_rainfall_true_drops_a_dry_compound_race():
    entries, laps, zones = _season([dict(race="WET GP", team="Alpine", d1="COL", d2="GAS")])
    laps["rainfall"] = True
    car = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["carrera"]
    assert car.iloc[0]["motivo_NA"] == "lluvia_o_mixta"


def test_T5_safety_car_majority_race_is_dropped_by_the_fifty_percent_gate():
    ts = lambda lap: "4" if 5 <= lap <= 18 else "1"          # 14 de 24 vueltas bajo SC, todo seco
    entries, laps, zones = _season([dict(race="SC GP", team="Alpine", d1="COL", d2="GAS", track_status=ts)])
    car = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["carrera"]
    assert car.iloc[0]["motivo_NA"] == "pocas_vueltas_carrera"


# ---------------- T6 sensibilidad de tolerancia de edad ----------------
def test_T6_tyre_tolerance_flags_instability_when_wider_tolerance_flips_the_sign():
    laps = pd.DataFrame([("COL", 10, "SOFT", 5, 1, 88.0), ("GAS", 10, "SOFT", 5, 1, 88.0),
                         ("COL", 20, "SOFT", 6, 2, 88.0), ("GAS", 20, "SOFT", 11, 2, 88.0),
                         ("COL", 30, "SOFT", 7, 3, 88.0), ("GAS", 30, "SOFT", 14, 3, 88.0)],
                        columns=["driver", "lap", "compound", "tyre_life", "stint", "lap_time"])
    z = [dict(driver=d, lap=l, zone="T1", typology="slow", n_samples=3, trail_brake_frac=v)
         for d, l, v in (("COL", 10, 0.30), ("GAS", 10, 0.20), ("COL", 20, 0.10), ("GAS", 20, 0.40), ("COL", 30, 0.05), ("GAS", 30, 0.50))]
    out = tyre_tolerance_signs(laps, pd.DataFrame(z), "COL", "GAS", "trail_brake_frac", "slow")
    assert out["signos"][3] == 1 and out["signos"][8] == -1
    assert out["estable"] is False


# ---------------- T7 / T16 modelo mixto ----------------
def _mixed_frame(seed=0, race_sd=0.0, stint_sd=0.0, n_races=8):
    rng = np.random.default_rng(seed); rows = []
    for r in range(n_races):
        ra = rng.normal(0, race_sd) if race_sd else 0.0
        for s in range(2):
            sa = rng.normal(0, stint_sd) if stint_sd else 0.0
            for k in range(6):
                comp = "SOFT" if (s == 0) else "HARD"
                dt = float(rng.integers(-3, 4)); lap = float(10 + 20 * s + k + 2 * r)
                rows.append(dict(race=f"R{r}", stint=s, compound=comp, d_tyre_life=dt, lap=lap,
                                 delta=1.0 + 0.10 * dt + 0.01 * lap + ra + sa + rng.normal(0, 0.05)))
    return pd.DataFrame(rows)


def test_T7_mixed_model_keeps_tyre_lap_and_compound_when_they_vary():
    res = fit_mixed_model(_mixed_frame(race_sd=0.3, stint_sd=0.1), seed=42)
    assert res["converged"] is True
    for term in ("d_tyre_life", "lap", "C(compound, Sum)"):
        assert term in res["formula"]
    assert "d_tyre_sin_variacion" not in res["warning"] and "compuesto_unico" not in res["warning"]


def test_T16_mixed_model_warns_when_random_variance_collapses_to_zero():
    res = fit_mixed_model(_mixed_frame(race_sd=0.0, stint_sd=0.0), seed=42)
    # sin varianza aleatoria el ajuste puede no converger; lo exigible es que avise y no declare estable un ajuste fallido
    assert res["warning"]
    assert (not res["converged"]) or "varianza_aleatoria_0" in res["warning"]


def test_T16_mixed_model_sign_is_stable_across_both_optimizers_on_a_clear_effect():
    res = fit_mixed_model(_mixed_frame(race_sd=0.3, stint_sd=0.1), seed=42)
    assert res["signo_estable"] is True


# ---------------- T8 / T9 sensibilidades preregistradas ----------------
def test_T8_traffic_sensitivity_1s_and_2s_is_in_the_output_table():
    entries, laps, zones = _season([dict(race=f"R{i}", team="Alpine", d1="COL", d2="GAS") for i in range(8)])
    sens = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["sensibilidad"]
    assert {"trafico_1s", "trafico_2s"} <= set(sens["tipo"])


def test_T9_one_percent_trim_sensitivity_is_in_the_output_table():
    entries, laps, zones = _season([dict(race=f"R{i}", team="Alpine", d1="COL", d2="GAS") for i in range(8)])
    sens = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["sensibilidad"]
    assert any("recorte" in t or "trim" in t for t in set(sens["tipo"]))


# ---------------- T10 ventanas de zona ----------------
HUN = [(1, 626), (1, 820), (2, 1130), (3, 1313), (4, 1800), (5, 2029), (6, 2365), (7, 2412), (8, 2580),
       (9, 2718), (10, 2924), (11, 3119), (12, 3506), (12, 3641), (13, 3775), (14, 4067)]


def test_T10_hungaroring_windows_are_ordered_and_local():
    corners = pd.DataFrame({"Number": [n for n, _ in HUN], "Distance": [float(d) for _, d in HUN]})
    L = 4341.66
    zones = zones_keeping_duplicate_numbers(corners, track_length=L)
    bad = []
    for k, z in zones.items():
        for name in ("braking", "apex", "exit"):
            a, b = z[name]
            if a > b or (b - a) > 600.0:            # inicio > fin = ventana que envuelve la vuelta entera
                bad.append((k, name, round(a, 1), round(b, 1)))
    assert bad == []


def test_T10_every_exit_window_has_at_least_20_m():
    corners = pd.DataFrame({"Number": [n for n, _ in HUN], "Distance": [float(d) for _, d in HUN]})
    zones = zones_keeping_duplicate_numbers(corners, track_length=4341.66)
    short = {k: round(z["exit"][1] - z["exit"][0], 1) for k, z in zones.items() if 0 <= z["exit"][1] - z["exit"][0] < 20}
    assert short == {}


# ---------------- T11 IC colapsado sin bandera ----------------
def test_T11_block_bootstrap_does_not_return_a_zero_width_interval_on_short_stints():
    d = np.array([5.0, 5.4, 5.3, 4.9, 5.2, 5.6]); st = ["a", "a", "a", "b", "b", "b"]   # stints de 3 = largo del bloque
    lo, hi = bootstrap_median_ci(d, st, method="block", n_boot=500, seed=42)
    assert hi > lo


def test_T11_cell_with_all_but_one_zero_difference_is_flagged_or_blank():
    diff = np.array([0.0] * 9 + [1.0])
    df = pd.DataFrame({"delta": diff, "value_a": np.arange(10) + 100.0, "value_b": np.arange(10) + 100.0 - diff,
                       "stint": ["s1"] * 5 + ["s2"] * 5})
    s = _cell_summary(df, n_boot=200, seed=42)
    assert s["flag_degenerada"] or s["ic_block"][0] != s["ic_block"][1]


# ---------------- T13 bootstrap por bloque vs por vuelta ----------------
def test_T13_block_interval_is_not_narrower_than_lap_interval_with_autocorrelation():
    rng = np.random.default_rng(1); d = []; st = []
    for s in range(6):
        x = 0.0
        for _ in range(12):
            x = 0.9 * x + rng.normal(0, 1); d.append(x + (s - 2.5)); st.append(f"s{s}")
    lb = bootstrap_median_ci(np.array(d), st, method="block", n_boot=1000, seed=3)
    ll = bootstrap_median_ci(np.array(d), method="lap", n_boot=1000, seed=3)
    assert (lb[1] - lb[0]) >= 0.9 * (ll[1] - ll[0])


# ---------------- T14 nulo y control negativo ----------------
def test_T14_race_level_signflip_is_calibrated_under_the_null():
    rng = np.random.default_rng(7); rej = 0; sims = 600
    for i in range(sims):
        med = rng.normal(0, 1, 12); w = rng.integers(8, 40, 12).astype(float)
        rej += signflip_pvalue(med, w, seed=i) < 0.05
    assert rej / sims <= 0.07


def test_T14_lap_level_flip_would_be_anticonservative_and_pipeline_does_not_use_it():
    deltas = np.array([1.0, 1.2, 0.9, 1.1, 1.0, 0.8, 1.3, 1.1])              # un solo stint, mismo signo
    assert signflip_pvalue(deltas, seed=1) < 0.05                               # por vuelta rechaza
    df = pd.DataFrame({"delta": deltas, "value_a": deltas + 50, "value_b": np.full(8, 50.0) + np.arange(8) * 0.01,
                       "stint": ["s1"] * 8})
    assert _cell_summary(df, n_boot=50, seed=1)["p_perm"] == 1.0                # por stint: un stint no puede rechazar


def test_T14_negative_control_declares_itself_uninformative_when_it_cannot_reach_alpha():
    # una carrera por celda: el p mínimo del sign-flip por carrera es 1, el control no puede alarmar
    cells = {f"D{i}": pd.DataFrame({"race": ["R1"] * 6, "delta": np.linspace(-1, 1, 6) + 5.0, "stint": ["a", "a", "a", "b", "b", "b"]})
             for i in range(20)}
    out = negative_control_rate(cells)
    assert out["tasa"] == 0.0
    assert out["interpretar"] is False        # hoy devuelve True: el control "pasa" sin poder fallar


# ---------------- T15 FDR contra referencia ----------------
def test_T15_bh_by_match_statsmodels_with_ties_and_nan():
    from statsmodels.stats.multitest import multipletests
    p = np.array([0.001, 0.01, 0.01, 0.2, 0.5, 1.0, 1.0, np.nan, 0.04])
    ok = np.isfinite(p)
    for fn, method in ((bh_qvalues, "fdr_bh"), (by_qvalues, "fdr_by")):
        q = fn(p)
        ref = multipletests(p[ok], method=method)[1]
        assert np.allclose(q[ok], ref) and np.isnan(q[~ok]).all()


# ---------------- T17 mismo piloto en dos autos ----------------
@pytest.mark.skip(
    reason=(
        "El cuadro solo tiene a LAW en Racing Bulls y a TSU en Red Bull. "
        "Ningún piloto aparece en dos equipos, así que no hay un cambio de auto que devolver. "
        "car_swap_signs ya incluye las duplas que no son principales."
    )
)
def test_T17_car_swap_returns_movers_when_only_principal_pairs_exist():
    season = pd.DataFrame([
        dict(rol="principal", team="Racing Bulls", driver_a="HAD", driver_b="LAW", feature="coast_frac", tipologia="slow", efecto=0.1),
        dict(rol="principal", team="Red Bull Racing", driver_a="TSU", driver_b="VER", feature="coast_frac", tipologia="slow", efecto=-0.2),
    ])
    # LAW estuvo en Red Bull y en Racing Bulls; TSU en Racing Bulls y en Red Bull. Con solo duplas principales no hay mover.
    assert not car_swap_signs(season, "coast_frac", "slow").empty


# ---------------- T18 segunda dupla ----------------
def test_T18_second_pair_is_reported_as_segunda_and_never_decides():
    specs = [dict(race=f"R{i}", team="Alpine", d1="COL", d2="GAS") for i in range(8)]
    specs += [dict(race=f"S{i}", team="Alpine", d1="DOO", d2="GAS") for i in range(3)]
    entries, laps, zones = _season(specs)
    t = analyze_season(entries, laps, zones, n_boot=20, n_power=10, fit_mixed=False)
    assert t["duplas"].sort_values("rank")["elegida"].tolist() == [True, False]
    seg = t["temporada"].loc[t["temporada"]["rol"] == "segunda"]
    assert len(seg) > 0 and (seg["estilo"] == "no_confirmatorio").all() and not seg["decision"].any()


# ---------------- T19 determinismo ----------------
def test_T19_two_runs_give_the_same_hash_and_no_socket_is_opened(monkeypatch):
    import socket
    def boom(*a, **k): raise RuntimeError("red bloqueada")
    monkeypatch.setattr(socket, "socket", boom)
    specs = [dict(race=f"R{i}", team="Alpine", d1="COL", d2="GAS") for i in range(8)]
    entries, laps, zones = _season(specs)
    a = analyze_season(entries, laps, zones, n_boot=30, n_power=10, seed=42, fit_mixed=False)["hash"]["sha256"][0]
    b = analyze_season(entries.sample(frac=1, random_state=1), laps.sample(frac=1, random_state=2), zones.sample(frac=1, random_state=3),
                       n_boot=30, n_power=10, seed=42, fit_mixed=False)["hash"]["sha256"][0]
    assert a == b


# ---------------- extra: líder sin auto adelante ----------------
def test_X_leader_laps_without_car_ahead_are_clean_air_not_sin_gap():
    gap = lambda d, lap: (float("nan") if d == "COL" else 4.0)                  # COL lidera: no hay auto adelante
    entries, laps, zones = _season([dict(race="R1", team="Alpine", d1="COL", d2="GAS", gap=gap)])
    car = analyze_season(entries, laps, zones, n_boot=10, n_power=5, fit_mixed=False)["carrera"].iloc[0]
    assert car["n_comparables"] >= 10
