"""Huella entre compañeros: ¿un clasificador distingue a dos pilotos del mismo auto fuera de muestra?

Las reglas están en ``docs/huella_companeros_2025/protocolo.md`` y se fijaron antes de
la primera corrida. La unidad es la vuelta ya normalizada por el pipeline. El
estadístico es el AUC: 0,5 es no distinguirlos, menos de 0,5 es distinguirlos al revés.
"""

from __future__ import annotations

from itertools import combinations, product
from typing import Dict, Iterable, List, Sequence, Tuple

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

SEED = 42
MIN_LAPS = 15
MIN_LAPS_HALF = 6
BLOCK_LAPS = 5
CLIP = 5.0
C = 0.1
N_PERMUTATIONS = 200
CLEAN_AIR_MAX_SHARE = 0.5
CONTEXT = ("LapNumber", "TyreLife", "traffic_share", "is_hard", "is_medium")


def with_context(laps: pd.DataFrame) -> pd.DataFrame:
    """Agrega el compuesto como dos columnas 0/1, para el control que no mira el manejo."""
    out = laps.copy()
    out["is_hard"] = (out["Compound"] == "HARD").astype(float)
    out["is_medium"] = (out["Compound"] == "MEDIUM").astype(float)
    return out


def field_scaled(laps: pd.DataFrame, cols: Sequence[str]) -> pd.DataFrame:
    """Mediana 0 e IQR 1 sobre todo el campo de la carrera. Una columna con IQR 0 se va."""
    values = laps[list(cols)].astype(float)
    iqr = values.quantile(0.75) - values.quantile(0.25)
    used = [c for c in cols if iqr[c] > 1e-9]
    scaled = ((values[used] - values[used].median()) / iqr[used]).clip(-CLIP, CLIP).fillna(0.0)
    return pd.concat([laps[["Driver", "Team", "LapNumber"]], scaled.add_prefix("z__")], axis=1)


def _fit_auc(x_train, y_train, x_test, y_test) -> float:
    if len(np.unique(y_train)) < 2 or len(np.unique(y_test)) < 2:
        return float("nan")
    model = LogisticRegression(C=C, class_weight="balanced", max_iter=1000).fit(x_train, y_train)
    return float(roc_auc_score(y_test, model.decision_function(x_test)))


def pair_laps(scaled: pd.DataFrame, a: str, b: str) -> pd.DataFrame:
    return scaled[scaled["Driver"].isin([a, b])].sort_values(["LapNumber", "Driver"]).reset_index(drop=True)


def _halves(pair: pd.DataFrame) -> np.ndarray:
    return (pair["LapNumber"] > pair["LapNumber"].median()).to_numpy()


def within_auc(x: np.ndarray, y: np.ndarray, second: np.ndarray) -> float:
    """Aprende en una mitad de la carrera y mide en la otra, en los dos sentidos."""
    return float(np.mean([_fit_auc(x[~second], y[~second], x[second], y[second]),
                          _fit_auc(x[second], y[second], x[~second], y[~second])]))


def within_race(scaled: pd.DataFrame, a: str, b: str, n_permutations: int = N_PERMUTATIONS, seed: int = SEED) -> Dict[str, float]:
    """AUC entre mitades y su p por intercambio de etiquetas en bloques de 5 vueltas."""
    pair = pair_laps(scaled, a, b)
    y = (pair["Driver"] == a).to_numpy(int)
    second = _halves(pair) if len(pair) else np.array([], bool)
    counts = [int(((y == side) & (second == half)).sum()) for side in (0, 1) for half in (False, True)]
    if min((y == 0).sum(), (y == 1).sum()) < MIN_LAPS or min(counts) < MIN_LAPS_HALF:
        return {"auc": float("nan"), "p": float("nan"), "n_a": int((y == 1).sum()), "n_b": int((y == 0).sum())}
    x = pair.filter(like="z__").to_numpy(float)
    observed = within_auc(x, y, second)
    block = (pair["LapNumber"].to_numpy(int) - 1) // BLOCK_LAPS
    ids, position = np.unique(block, return_inverse=True)
    rng = np.random.default_rng(seed)
    null = [within_auc(x, np.where(rng.integers(0, 2, len(ids))[position] == 1, 1 - y, y), second)
            for _ in range(n_permutations)]
    null = np.asarray([v for v in null if np.isfinite(v)])
    p = float((1 + (null >= observed).sum()) / (1 + len(null))) if len(null) else float("nan")
    return {"auc": observed, "p": p, "n_a": int((y == 1).sum()), "n_b": int((y == 0).sum())}


def transfer_auc(race_1: pd.DataFrame, race_2: pd.DataFrame, a: str, b: str) -> Dict[str, float]:
    """Aprende la dupla en una carrera y la reconoce en la otra. Promedia los dos sentidos."""
    pairs = [pair_laps(race, a, b) for race in (race_1, race_2)]
    if any(min((p["Driver"] == d).sum() for d in (a, b)) < MIN_LAPS for p in pairs):
        return {"auc_1_2": float("nan"), "auc_2_1": float("nan"), "auc": float("nan")}
    cols = [c for c in pairs[0].filter(like="z__").columns if c in pairs[1].columns]
    data = [(p[cols].to_numpy(float), (p["Driver"] == a).to_numpy(int)) for p in pairs]
    forward = _fit_auc(*data[0], *data[1])
    backward = _fit_auc(*data[1], *data[0])
    return {"auc_1_2": forward, "auc_2_1": backward, "auc": (forward + backward) / 2}


def exact_signflip(values: Iterable[float]) -> float:
    """p exacto a una cola de que la media de ``values`` sea mayor que 0."""
    x = np.asarray([v for v in values if np.isfinite(v)], float)
    if not len(x):
        return float("nan")
    signs = np.array(list(product([1, -1], repeat=len(x))))
    return float(((signs * x).mean(axis=1) >= x.mean() - 1e-12).mean())


def teammate_pairs(*races: pd.DataFrame) -> List[Tuple[str, str, str]]:
    """Duplas con el mismo equipo en todas las carreras, en orden alfabético."""
    found = []
    for race in races:
        teams = race.groupby("Team")["Driver"].unique()
        found.append({(team, a, b) for team, ds in teams.items() for a, b in combinations(sorted(ds), 2)})
    return sorted(set.intersection(*found))


def rival_pairs(*races: pd.DataFrame) -> List[Tuple[str, str]]:
    """Duplas de pilotos de distinto equipo que están en todas las carreras."""
    teams = [race.groupby("Driver")["Team"].first() for race in races]
    drivers = sorted(set.intersection(*(set(t.index) for t in teams)))
    return [(a, b) for a, b in combinations(drivers, 2) if all(t[a] != t[b] for t in teams)]
