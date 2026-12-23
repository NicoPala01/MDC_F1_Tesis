#!/usr/bin/env python
"""De dónde sale la huella entre compañeros. Exploratorio: escrito después de ver ``temporada.md``.

1. Reparto de Shapley del AUC entre familias de métricas y entre tipos de curva.
2. Cuánto queda al descontar ritmo y tráfico, y si depende de la velocidad punta (setup).
3. Diferencias por dupla en unidades físicas.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from math import factorial
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.features.screening import style_columns
from huella_temporada_2025 import OUT, SEEN, load_races

FAMILIES = ["coast_frac", "trail_brake_frac", "brake_point_rel", "apex_speed_rel", "throttle_attack", "full_throttle_frac"]
CORNERS = ["slow", "medium", "fast"]
CONTEXT = ["pace", "traffic_share", "position"]
TRAP_SIMILAR_KMH = 3.0


def add_context(races: dict, folder: Path = OUT) -> dict:
    extra = pd.read_csv(folder / "contexto_vueltas.csv")
    out = {}
    for name, frame in races.items():
        frame = frame.merge(extra[extra["race"] == name].drop(columns="race"), on=["Driver", "LapNumber"], how="left")
        field = frame.groupby("LapNumber")["lap_time"].transform("median")
        frame["pace"] = 100 * (frame["lap_time"] / field - 1)
        out[name] = frame
    return out


def without_context(frame: pd.DataFrame, cols) -> pd.DataFrame:
    """Resta a cada métrica lo que predicen ritmo, tráfico y posición, con pendientes dentro de cada piloto."""
    out = frame.copy()
    z = frame[CONTEXT].astype(float)
    z = z.fillna(z.median())
    z["pace"] = z["pace"].clip(*z["pace"].quantile([0.01, 0.99]))
    inner_z = z - z.groupby(frame["Driver"]).transform("mean")
    for col in cols:
        y = frame[col].astype(float)
        ok = y.notna()
        inner_y = y - y.groupby(frame["Driver"]).transform("mean")
        slope = np.linalg.lstsq(inner_z[ok].to_numpy(), inner_y[ok].to_numpy(), rcond=None)[0]
        out[col] = y - (z - z.mean()).to_numpy() @ slope
    return out


def _mean_auc(job):
    key, data = job
    return key, tf.leave_one_race_out(data)


def shapley(values: dict, players) -> dict:
    """Reparto exacto de ``values[frozenset]`` (AUC - 0,5; vacío = 0) entre ``players``."""
    n, out = len(players), {}
    for p in players:
        rest = [q for q in players if q != p]
        out[p] = sum(
            factorial(k) * factorial(n - k - 1) / factorial(n) * (values[frozenset(s) | {p}] - values[frozenset(s)])
            for k in range(n) for s in combinations(rest, k)
        )
    return out


def main() -> None:
    races = add_context({n: f for n, f in load_races().items() if n not in SEEN})
    style = list(dict.fromkeys(c for f in races.values() for c in style_columns(f)))
    scaled = {n: tf.field_scaled(f, [c for c in style if c in f]) for n, f in races.items()}
    adjusted = {n: tf.field_scaled(without_context(f, style_columns(f)), style_columns(f)) for n, f in races.items()}
    context = {n: tf.field_scaled(f, CONTEXT) for n, f in races.items()}
    pairs = tf.season_pairs(scaled)
    groups = {"familia": {p: [c for c in style if c.endswith("__" + p)] for p in FAMILIES},
              "curva": {p: [c for c in style if c.startswith(p + "__")] for p in CORNERS}}
    jobs = []
    for team, a, b in pairs:
        name = f"{a}-{b}"
        full = tf.season_pair_data(scaled, team, a, b, style)
        for kind, members in groups.items():
            for size in range(1, len(members) + 1):
                for subset in combinations(members, size):
                    index = [i for i, c in enumerate(style) if any(c in members[p] for p in subset)]
                    jobs.append(((name, kind, frozenset(subset)), {r: (x[:, index], y) for r, (x, y) in full.items()}))
        jobs.append(((name, "ajustado", None), tf.season_pair_data(adjusted, team, a, b, style)))
        jobs.append(((name, "contexto", None), tf.season_pair_data(context, team, a, b, CONTEXT)))
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        scores = dict(pool.map(_mean_auc, jobs, chunksize=8))
    mean = {k: float(np.mean(list(v.values()))) for k, v in scores.items()}

    rows, physical, by_race = [], [], []
    for team, a, b in pairs:
        name = f"{a}-{b}"
        row = {"dupla": name, "auc": mean[(name, "familia", frozenset(FAMILIES))],
               "auc_sin_ritmo_trafico_posicion": mean[(name, "ajustado", None)],
               "auc_solo_ritmo_trafico_posicion": mean[(name, "contexto", None)]}
        for kind, members in groups.items():
            values = {frozenset(): 0.0, **{k[2]: v - 0.5 for k, v in mean.items() if k[0] == name and k[1] == kind}}
            row.update({f"shapley_{p}": v for p, v in shapley(values, list(members)).items()})
            row.update({f"solo_{p}": values[frozenset([p])] + 0.5 for p in members})
        pace, trap = [], []
        gaps = {c: [] for c in style}
        for race, frame in races.items():
            own = frame[frame["Team"] == team]
            sides = [own[own["Driver"] == d] for d in (a, b)]
            if min(map(len, sides)) < tf.MIN_LAPS:
                continue
            gap = lambda c: float(sides[0][c].median() - sides[1][c].median())
            pace.append(gap("pace"))
            trap.append(gap("speed_trap"))
            by_race.append({"dupla": name, "carrera": race, "auc": scores[(name, "familia", frozenset(FAMILIES))][race],
                            "ritmo_pct": pace[-1], "punta_kmh": trap[-1]})
            for c in style:
                if c in frame and frame[c].quantile(0.75) - frame[c].quantile(0.25) > 1e-9:
                    gaps[c].append(gap(c))
        row.update(ritmo_mediano_pct=float(np.median(pace)), punta_mediana_kmh=float(np.nanmedian(trap)))
        rows.append(row)
        for c, values in gaps.items():
            if len(values) >= tf.MIN_RACES:
                values = np.asarray(values)
                middle = float(np.median(values))
                physical.append({"dupla": name, "columna": c, "carreras": len(values), "diferencia_mediana": middle,
                                 "mismo_signo": float((np.sign(values) == np.sign(middle)).mean()) if middle else 0.0})
    table, races_table = pd.DataFrame(rows), pd.DataFrame(by_race)
    similar = races_table["punta_kmh"].abs() <= TRAP_SIMILAR_KMH
    known = races_table["punta_kmh"].notna()
    summary = {
        "auc": float(table["auc"].mean()),
        "auc_sin_ritmo_trafico_posicion": float(table["auc_sin_ritmo_trafico_posicion"].mean()),
        "p_sin_ritmo_trafico_posicion": tf.exact_signflip(table["auc_sin_ritmo_trafico_posicion"] - 0.5),
        "auc_solo_ritmo_trafico_posicion": float(table["auc_solo_ritmo_trafico_posicion"].mean()),
        "shapley_familia": {p: float(table[f"shapley_{p}"].mean()) for p in FAMILIES},
        "shapley_curva": {p: float(table[f"shapley_{p}"].mean()) for p in CORNERS},
        "solo": {p: float(table[f"solo_{p}"].mean()) for p in FAMILIES + CORNERS},
        "punta_similar": {"celdas": int((similar & known).sum()), "auc": float(races_table.loc[similar & known, "auc"].mean())},
        "punta_distinta": {"celdas": int((~similar & known).sum()), "auc": float(races_table.loc[~similar & known, "auc"].mean())},
        "spearman_auc_vs_ritmo_abs": [float(v) for v in spearmanr(table["auc"], table["ritmo_mediano_pct"].abs())],
    }
    table.round(4).to_csv(OUT / "factores_duplas.csv", index=False)
    races_table.round(4).to_csv(OUT / "factores_por_carrera.csv", index=False)
    pd.DataFrame(physical).round(4).to_csv(OUT / "factores_unidades.csv", index=False)
    (OUT / "factores_resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(table.set_index("dupla").T.round(3).to_string())
    phys = pd.DataFrame(physical)
    print(phys[phys.mismo_signo >= 0.8].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
