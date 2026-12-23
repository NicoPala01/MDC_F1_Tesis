#!/usr/bin/env python
"""Pruebas de sensibilidad de la huella. Criterios fijados en ``docs/huella_companeros_2025/decisiones.md``.

Necesita las matrices de ``sensibilidad/``, que arma ``huella_extraer.py``.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import combinations
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.config import load_config
from f1_style_clustering.features.preprocessor import normalize_typology_session_median
from f1_style_clustering.features.screening import style_columns
from f1_style_clustering.season import season_exclude_columns
from huella_extraer import PEDAL_FEATURES, with_incomplete_laps
from huella_factores_2025 import CORNERS, FAMILIES, add_context, shapley, without_context
from huella_temporada_2025 import MAX_INVALID, OUT, SEEN, load_races, traits

VARIANTS = {"principal": (OUT, "vueltas_"), "incompletas": (OUT / "sensibilidad", "incompletas_"),
            "coast15": (OUT / "sensibilidad", "coast15_"), "velocidad": (OUT / "sensibilidad", "velocidad_"),
            "por_curva": (OUT / "sensibilidad", "por_curva_")}
FROM_ZONES = ("curvas_reales", "frenada_completa", "todo_corregido")
MIN_AUC, MAX_DROP = 0.60, 0.03
OTHER_COLUMNS = {"velocidad"}


def real_corners(zones: pd.DataFrame) -> pd.Series:
    """Por zona: el mínimo cae adentro de la ventana y la velocidad cae al menos 10 km/h."""
    middle = zones.assign(caida=zones["v_entrada"] - zones["v_minima"]).groupby("corner")[["pos_minima", "caida"]].median()
    return middle["pos_minima"].between(0.05, 0.95) & (middle["caida"] >= 10.0)


def from_zones(zones: pd.DataFrame, variant: str, exclude) -> pd.DataFrame:
    """Rearma la matriz por vuelta desde la tabla por zona, con una corrección o con todas."""
    table = zones[~(zones["invalid_share"] > MAX_INVALID)].copy()
    everything = variant == "todo_corregido"
    if everything or variant == "curvas_reales":
        good = real_corners(table)
        table = table[table["corner"].map(good)]
    if everything or variant == "frenada_completa":
        table["brake_point_rel"] += table["metros_de_freno_antes"]
    if everything:
        table["coast_frac"] = table["coast15"]
    relative = normalize_typology_session_median(table, list(PEDAL_FEATURES), "corner" if everything else "typology")
    laps = table.groupby(["Driver", "LapNumber"])[["Stint", "traffic_share"]].first().reset_index()
    return with_incomplete_laps(relative, exclude).merge(laps, on=["Driver", "LapNumber"], how="left")


def _build(job):
    path, variant, exclude = job
    return variant, path.stem.removeprefix("zonas_"), tf.with_context(from_zones(pd.read_csv(path), variant, exclude))


def _score(job):
    variant, name, data = job
    scores = tf.leave_one_race_out(data)
    return {"variante": variant, "dupla": name, "auc": float(np.mean(list(scores.values()))), "carreras": len(scores)}


def main() -> None:
    paths = [p for p in sorted((OUT / "sensibilidad").glob("zonas_*.csv")) if p.stem.removeprefix("zonas_") not in SEEN]
    exclude = season_exclude_columns(load_config())
    by_variant = {v: {n: f for n, f in load_races(*where).items() if n not in SEEN} for v, where in VARIANTS.items()}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        for variant, race, frame in pool.map(_build, [(p, v, exclude) for v in FROM_ZONES for p in paths]):
            by_variant.setdefault(variant, {})[race] = frame
    fixed = add_context(by_variant["todo_corregido"])
    by_variant["corregido_sin_ritmo"] = {n: without_context(f, style_columns(f)) for n, f in fixed.items()}
    jobs, laps = [], {}
    for variant, races in by_variant.items():
        if len(races) != 19:
            raise SystemExit(f"{variant}: hay {len(races)} carreras y tienen que ser 19")
        laps[variant] = sum(map(len, races.values()))
        cols = list(dict.fromkeys(c for f in races.values() for c in style_columns(f)))
        scaled = {n: tf.field_scaled(f, [c for c in cols if c in f]) for n, f in races.items()}
        pairs = tf.season_pairs(scaled)
        jobs += [(variant, f"{a}-{b}", tf.season_pair_data(scaled, team, a, b, cols)) for team, a, b in pairs]
        if variant != "todo_corregido":
            continue
        for team, a, b in pairs:
            data = tf.season_pair_data(scaled, team, a, b, cols)
            for players in (FAMILIES, CORNERS):
                for size in range(1, len(players) + 1):
                    for subset in combinations(players, size):
                        index = [i for i, c in enumerate(cols) if set(c.split("__")) & set(subset)]
                        jobs.append(((players[0], frozenset(subset)), f"{a}-{b}", {r: (x[:, index], y) for r, (x, y) in data.items()}))
        profile = traits(scaled, pairs, cols)
        profile[profile["rasgo"]].round(3).to_csv(OUT / "sensibilidad_rasgos_corregidos.csv", index=False)
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        scores = pd.DataFrame(pool.map(_score, jobs, chunksize=8))
    single = scores["variante"].map(lambda v: isinstance(v, str))
    table, coalitions = scores[single], scores[~single]
    parts = {}
    for players in (FAMILIES, CORNERS):
        own = coalitions[coalitions["variante"].map(lambda v: v[0] == players[0])]
        rows = [shapley({frozenset(): 0.0, **dict(zip(g["variante"].map(lambda v: v[1]), g["auc"] - 0.5))}, players) for _, g in own.groupby("dupla")]
        mean = pd.DataFrame(rows).mean()
        parts.update((mean / mean.sum()).round(4).to_dict())
    zones = pd.concat([pd.read_csv(p).assign(carrera=p.stem.removeprefix("zonas_")) for p in paths])
    keys = ["carrera", "corner"]
    good = pd.concat({r: real_corners(z) for r, z in zones.groupby("carrera")})
    info = zones.assign(recortada=zones["metros_de_freno_antes"] > 0).groupby(keys).agg(
        tipo=("typology", "first"), posicion_minima=("pos_minima", "median"), recortada=("recortada", "mean"))
    info["curva_real"] = good
    info.round(4).to_csv(OUT / "sensibilidad_zonas.csv")
    order = list(by_variant)
    wide = table.pivot(index="dupla", columns="variante", values="auc")[order]
    base = wide["principal"].dropna()
    summary = {}
    for variant in order:
        values = wide[variant].dropna()
        shared = values.index.intersection(base.index)
        change = float((values[shared] - base[shared]).mean())
        p = tf.exact_signflip(values - 0.5)
        holds = values.mean() >= MIN_AUC and p < 0.05 and (variant in OTHER_COLUMNS or change >= -MAX_DROP)
        summary[variant] = {"vueltas": laps[variant], "duplas": len(values), "auc_media": float(values.mean()),
                            "sobre_0_5": int((values > 0.5).sum()), "p": p, "cambio": change, "se_sostiene": bool(holds)}
    summary["zonas"] = {"total": len(info), "curvas_reales": int(good.sum()),
                        "reales_por_tipo": info.groupby("tipo")["curva_real"].agg(["sum", "count"]).to_dict("index"),
                        "vueltas_con_frenada_recortada": float(info.loc[info["curva_real"], "recortada"].mean()),
                        "zonas_con_mas_de_20_pct_recortado": int((info.loc[info["curva_real"], "recortada"] > 0.2).sum())}
    summary["shapley_corregido"] = parts
    table.round(4).to_csv(OUT / "sensibilidad_duplas.csv", index=False)
    (OUT / "sensibilidad_resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=int) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1, ensure_ascii=False, default=int))
    print(wide.round(3).to_string())


if __name__ == "__main__":
    main()
