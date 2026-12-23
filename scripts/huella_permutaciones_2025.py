#!/usr/bin/env python
"""p por dupla con 2000 intercambios de carreras enteras y corrección de Holm por 10 duplas.

Repite la prueba por dupla de ``huella_temporada_2025.py``, que con 200 no podía bajar de 0,005.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.features.screening import style_columns
from huella_temporada_2025 import OUT, SEEN, load_races

BLOCKS, PER_BLOCK = 20, 100


def null_block(job):
    """``PER_BLOCK`` AUC medios de la dupla con los nombres intercambiados al azar por carrera."""
    name, data, seed = job
    rng = np.random.default_rng([tf.SEED, seed])
    return name, [float(np.mean(list(tf.leave_one_race_out(
        {race: (x, 1 - y if rng.integers(0, 2) else y) for race, (x, y) in data.items()}).values()))) for _ in range(PER_BLOCK)]


def holm(p: pd.Series) -> pd.Series:
    ordered = p.sort_values()
    steps = ordered * np.arange(len(p), 0, -1)
    return steps.cummax().clip(upper=1.0).reindex(p.index)


def main() -> None:
    races = {n: f for n, f in load_races().items() if n not in SEEN}
    cols = list(dict.fromkeys(c for f in races.values() for c in style_columns(f)))
    scaled = {n: tf.field_scaled(f, [c for c in cols if c in f]) for n, f in races.items()}
    data = {f"{a}-{b}": tf.season_pair_data(scaled, team, a, b, cols) for team, a, b in tf.season_pairs(scaled)}
    null = {name: [] for name in data}
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        for name, values in pool.map(null_block, [(n, d, s) for s in range(BLOCKS) for n, d in data.items()]):
            null[name] += values
    observed = {name: float(np.mean(list(tf.leave_one_race_out(d).values()))) for name, d in data.items()}
    table = pd.DataFrame({"auc": pd.Series(observed), "p": pd.Series(
        {n: (1 + sum(v >= observed[n] for v in values)) / (1 + len(values)) for n, values in null.items()})})
    table["p_holm"] = holm(table["p"])
    table.round(5).to_csv(OUT / "permutaciones_2000.csv", index_label="dupla")
    print(table.round(4).to_string())


if __name__ == "__main__":
    main()
