#!/usr/bin/env python
"""¿Se agrupan los pilotos en perfiles con toda la temporada? Reglas: ``docs/perfiles_pilotos_2025/protocolo.md``.

Necesita las matrices de ``clustering_corregido_2025.py matrices``.
"""

from __future__ import annotations

import json
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd
from scipy.cluster.hierarchy import fcluster, linkage
from sklearn.metrics import adjusted_rand_score, silhouette_score

from f1_style_clustering.analysis.teammate_fingerprint import field_scaled
from f1_style_clustering.analysis.triple_null import gaussian_copula_draw
from f1_style_clustering.features.screening import style_columns
from huella_permutaciones_2025 import holm

MATRICES = _ROOT / "docs" / "clustering_corregido_2025" / "matrices"
OUT = _ROOT / "docs" / "perfiles_pilotos_2025"
WET = ("australian_grand_prix", "british_grand_prix", "belgian_grand_prix")
SPLIT_TEAM = {"TSU": "Red Bull Racing", "LAW": "Racing Bulls"}
MIN_LAPS, MIN_RACES, MIN_SIZE, KS = 5, 8, 3, range(2, 7)
N_NULL, N_SPLIT, N_REF, N_POWER = 1000, 200, 200, 200
# Con 20 reinicios el mejor reparto dependía de la semilla (corregido el 2026-12-25).
N_INIT, N_INIT_POWER, N_NULL_POWER = 5000, 100, 100


def driver_race_table(version: str = "corregida", wet: bool = False) -> pd.DataFrame:
    """Mediana de cada piloto en cada carrera, en unidades del campo. NaN donde la métrica no se midió."""
    parts = []
    for path in sorted(MATRICES.glob(f"*_{version}.csv")):
        race = path.stem.removesuffix(f"_{version}")
        if race in WET and not wet:
            continue
        laps = pd.read_csv(path)
        scaled = field_scaled(laps, style_columns(laps)).rename(columns=lambda c: c.removeprefix("z__"))
        keep = scaled["Driver"].map(SPLIT_TEAM).fillna(scaled["Team"]) == scaled["Team"]
        groups = scaled[keep].drop(columns="LapNumber").groupby(["Driver", "Team"])
        medians = groups.median()[groups.size() >= MIN_LAPS]
        parts.append(medians.assign(race=race).reset_index())
    table = pd.concat(parts, ignore_index=True)
    return table[table.groupby("Driver")["race"].transform("nunique") >= MIN_RACES]


def profiles(table: pd.DataFrame) -> pd.DataFrame:
    return table.drop(columns=["race", "Team"]).groupby("Driver").median()


def standardised(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    spread = values.std(axis=0)
    return (values - values.mean(axis=0)) / np.where(spread > 1e-12, spread, 1.0)


def kmeans(x: np.ndarray, k: int, n_init: int = N_INIT, seed: int = 42) -> np.ndarray:
    """Etiquetas del K-means de menor inercia entre ``n_init`` inicios k-means++, resueltos todos a la vez.

    Son 20 pilotos: miles de reinicios caben en una multiplicación de matrices.
    """
    rng, n = np.random.default_rng([seed, k]), len(x)
    square = (x**2).sum(axis=1)
    best = (np.inf, None)
    for start in range(0, n_init, 1000):
        size = min(1000, n_init - start)
        chosen = rng.integers(n, size=size)
        centres = x[chosen][:, None]
        near = np.full((size, n), np.inf)
        for _ in range(1, k):
            last = centres[:, -1]
            near = np.minimum(near, np.maximum(square + (last**2).sum(axis=1)[:, None] - 2 * last @ x.T, 0.0))
            cumulative = near.cumsum(axis=1)
            chosen = (cumulative < rng.random((size, 1)) * cumulative[:, -1:]).sum(axis=1).clip(max=n - 1)
            centres = np.concatenate([centres, x[chosen][:, None]], axis=1)
        labels = np.full((size, n), -1)
        for _ in range(100):
            distance = square + (centres**2).sum(axis=2)[..., None] - 2 * (centres.reshape(-1, x.shape[1]) @ x.T).reshape(size, k, n)
            new = distance.argmin(axis=1)
            if (new == labels).all():
                break
            labels = new
            member = (labels[:, None] == np.arange(k)[None, :, None]).astype(float)
            count = member.sum(axis=2)[..., None]
            centres = np.where(count > 0, (member.reshape(-1, n) @ x).reshape(size, k, -1) / np.maximum(count, 1), centres)
        inertia = distance.min(axis=1).sum(axis=1)
        low = int(inertia.argmin())
        if inertia[low] < best[0] - 1e-9:
            best = (float(inertia[low]), labels[low])
    return best[1]


def labels_for(x: np.ndarray, k: int, method: str = "kmeans", n_init: int = N_INIT) -> np.ndarray:
    if method == "ward":
        return fcluster(linkage(x, "ward"), k, "maxclust")
    return kmeans(x, k, n_init)


def best_partition(values: np.ndarray, method: str = "kmeans", components: bool = False, n_init: int = N_INIT):
    """(silueta, k, etiquetas) del mejor k con grupos de tamaño suficiente, o (nan, None, None)."""
    x = standardised(values)
    if components:
        u, s, _ = np.linalg.svd(x, full_matrices=False)
        x = (u * s)[:, : int(np.searchsorted(np.cumsum(s**2) / np.sum(s**2), 0.8)) + 1]
    best = (np.nan, None, None)
    for k in KS:
        labels = labels_for(x, k, method, n_init)
        sizes = np.unique(labels, return_counts=True)[1]
        if len(sizes) < 2 or sizes.min() < MIN_SIZE:
            continue
        score = float(silhouette_score(x, labels))
        if best[1] is None or score > best[0]:
            best = (score, k, labels)
    return best


def _score(job):
    values, method, components = job
    return best_partition(values, method, components)[0]


def null_draws(values: np.ndarray, n: int) -> dict:
    rng = [np.random.default_rng(seed) for seed in (42, 43, 44)]
    mean, cov = values.mean(axis=0), np.cov(values, rowvar=False)
    frame = pd.DataFrame(values)
    return {
        "permutacion": [np.column_stack([rng[0].permutation(c) for c in values.T]) for _ in range(n)],
        "gaussiano": [rng[1].multivariate_normal(mean, cov, len(values)) for _ in range(n)],
        "copula": [gaussian_copula_draw(frame, rng[2]).to_numpy() for _ in range(n)],
    }


def against(observed: float, null: np.ndarray) -> dict:
    valid = null[np.isfinite(null)]
    p95 = float(np.percentile(valid, 95))
    return {"p95": p95, "p": float((1 + (valid >= observed).sum()) / (1 + len(valid))), "supera": bool(observed > p95), "sin_k": int(len(null) - len(valid))}


def structure(pool, values: np.ndarray, n: int, method: str = "kmeans", components: bool = False) -> dict:
    score, k, _ = best_partition(values, method, components)
    out = {"silueta": score, "k": k}
    for name, draws in null_draws(values, n).items():
        out[name] = against(score, np.array(list(pool.map(_score, [(d, method, components) for d in draws], chunksize=20))))
    out["supera_los_tres"] = all(out[name]["supera"] for name in ("permutacion", "gaussiano", "copula"))
    return out


def split_ari(cube: np.ndarray, k: int, seed: int, n: int) -> float:
    """ARI mediano entre las particiones de dos mitades de las carreras. ``cube``: carrera × piloto × métrica."""
    rng, scores = np.random.default_rng(seed), []
    while len(scores) < n:
        order = rng.permutation(len(cube))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            halves = [np.nanmedian(cube[order[i::2]], axis=0) for i in (0, 1)]
        measured = np.isfinite(halves[0]).all(axis=0) & np.isfinite(halves[1]).all(axis=0)
        a, b = (labels_for(standardised(h[:, measured]), k) for h in halves)
        scores.append(adjusted_rand_score(a, b))
    return float(np.median(scores))


def _reference(job):
    """ARI de una temporada simulada: una sola nube de pilotos más residuos reales por carrera."""
    centre, cov, residuals, k, seed = job
    rng = np.random.default_rng([45, seed])
    truth = rng.multivariate_normal(centre, cov, residuals.shape[1])
    # Residuos de otro piloto, enteros: conservan el ruido entre métricas y las carreras que faltan.
    return split_ari(truth + residuals[:, rng.permutation(residuals.shape[1])], k, seed, 20)


def _mirror(job):
    cov, n_teams, seed = job
    half = np.random.default_rng([46, seed]).multivariate_normal(np.zeros(len(cov)), cov, n_teams)
    return best_partition(np.vstack([half, -half]))[0]


def _power(job):
    """¿La silueta de una temporada simulada supera el percentil 95 de sus propios nulos gaussianos?

    Hasta el 2026-12-25 se comparaba con el umbral de los datos reales, que exageraba la detección.
    """
    cov, n, groups, distance, seed = job
    rng = np.random.default_rng([47, groups, int(distance * 10), seed])
    values = rng.multivariate_normal(np.zeros(len(cov)), cov, n)
    direction = rng.standard_normal(len(cov))
    root = np.linalg.cholesky(cov + 1e-9 * np.eye(len(cov)))
    step = root @ (direction / np.linalg.norm(direction))
    values = values + distance * np.outer(np.arange(n) % groups, step)
    score = best_partition(values, n_init=N_INIT_POWER)[0]
    mean, own = values.mean(axis=0), np.cov(values, rowvar=False)
    null = [best_partition(rng.multivariate_normal(mean, own, n), n_init=N_INIT_POWER)[0] for _ in range(N_NULL_POWER)]
    return bool(score > np.nanpercentile(null, 95))


def _seed(job):
    values, n_init, seed = job
    x = standardised(values)
    found = []
    for k in KS:
        labels = kmeans(x, k, n_init, seed)
        if np.bincount(labels, minlength=k).min() >= MIN_SIZE:
            found.append((float(silhouette_score(x, labels)), k, tuple(labels)))
    score, k, labels = max(found)
    first = {}
    return round(score, 4), k, tuple(first.setdefault(v, len(first)) for v in labels)


def mate_distance(values: np.ndarray, n: int = 100_000, seed: int = 49) -> dict:
    """Distancia media entre compañeros contra parejas al azar. No usa grupos. Los compañeros van uno al lado del otro."""
    x = standardised(values)
    distance = np.sqrt(((x[:, None] - x[None]) ** 2).sum(axis=2))
    observed = float(distance[np.arange(0, len(x), 2), np.arange(1, len(x), 2)].mean())
    order = np.argsort(np.random.default_rng(seed).random((n, len(x))), axis=1)
    null = distance[order[:, 0::2], order[:, 1::2]].mean(axis=1)
    return {"companeros": observed, "azar": float(null.mean()), "p": float((1 + (null <= observed + 1e-12).sum()) / (1 + n))}


def team_icc(values: np.ndarray) -> np.ndarray:
    """Correlación intraclase por métrica. ``values``: equipo × 2 × métrica."""
    between = 2 * values.mean(axis=1).var(axis=0, ddof=1)
    within = values.var(axis=1, ddof=1).mean(axis=0)
    return (between - within) / (between + within)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    table = driver_race_table()
    profile = profiles(table)
    drivers, columns = list(profile.index), list(profile.columns)
    team = table.groupby("Driver")["Team"].first().reindex(drivers)
    values = profile.to_numpy()
    assert np.isfinite(values).all() and (team.value_counts() == 2).all()
    score, k, labels = best_partition(values)
    result = {"pilotos": len(drivers), "metricas": len(columns), "carreras": int(table["race"].nunique())}
    with ProcessPoolExecutor() as pool:
        result["A_estructura"] = structure(pool, values, N_NULL)
        result["semillas"] = {str(n): len(set(pool.map(_seed, [(values, n, s) for s in range(100)], chunksize=5))) for n in (20, N_INIT)}

        cube = np.stack([part.set_index("Driver")[columns].reindex(drivers).to_numpy() for _, part in table.groupby("race")])
        observed = split_ari(cube, k, 45, N_SPLIT)
        residuals = cube - values[None]
        cov = np.cov(values, rowvar=False)
        reference = np.array(list(pool.map(_reference, [(values.mean(axis=0), cov, residuals, k, s) for s in range(N_REF)])))
        result["B_estabilidad"] = {"ari_mediano": observed, "referencia_mediana": float(np.median(reference)), **against(observed, reference)}
        result["B_estabilidad"]["cumple"] = bool(observed >= 0.5 and result["B_estabilidad"]["supera"])
        result["hay_grupos"] = bool(result["A_estructura"]["supera_los_tres"] and result["B_estabilidad"]["cumple"])

        rng = np.random.default_rng(48)
        order = np.argsort(team.to_numpy(), kind="stable")
        together = lambda lab: float((lab[0::2] == lab[1::2]).mean())
        coincidence = together(labels[order])
        result["C_distancia"] = mate_distance(values[order])
        shuffled = np.array([together(rng.permutation(labels)) for _ in range(10_000)])
        result["C_companeros"] = {"equipos_juntos": coincidence, "azar": float(shuffled.mean()), "p": float((1 + (shuffled >= coincidence).sum()) / 10_001)}

        paired = values[order].reshape(-1, 2, len(columns))
        half = (paired[:, 0] - paired[:, 1]) / 2
        own, own_k, _ = best_partition(np.vstack([half, -half]))
        mirror = np.array(list(pool.map(_mirror, [(half.T @ half / len(half), len(half), s) for s in range(N_NULL)], chunksize=20)))
        result["D_sin_auto"] = {"silueta": own, "k": own_k, **against(own, mirror)}

        icc = team_icc(paired)
        shuffled_icc = np.array([team_icc(values[rng.permutation(len(values))].reshape(paired.shape)) for _ in range(10_000)])
        weight = pd.DataFrame({"icc_equipo": icc, "p": (1 + (shuffled_icc >= icc).sum(axis=0)) / 10_001}, index=columns)
        weight["p_holm"] = holm(weight["p"])

        power = []
        for groups, distances in ((2, (0, 4, 6, 8, 12, 20)), (3, (4, 6, 8, 12, 20))):
            for distance in distances:
                hits = list(pool.map(_power, [(cov, len(drivers), groups, distance, s) for s in range(N_POWER)], chunksize=5))
                power.append({"grupos": groups, "separacion_en_desvios": distance, "detectado": float(np.mean(hits))})

        slim = profile[[c for c in columns if "apex_speed" not in c]].to_numpy()
        result["sensibilidad"] = {
            "ward": structure(pool, values, 300, "ward"),
            "componentes": structure(pool, values, 300, "kmeans", True),
            "sin_velocidad_de_apice": structure(pool, slim, 300),
            "24_carreras": structure(pool, profiles(driver_race_table(wet=True)).to_numpy(), 300),
            "matriz_original": structure(pool, profiles(driver_race_table("original")).to_numpy(), 300),
        }
    out = profile.round(3)
    out.insert(0, "Team", team)
    out.insert(1, "grupo_descriptivo", labels)
    out.insert(2, "carreras", table.groupby("Driver")["race"].nunique())
    out.sort_values(["grupo_descriptivo", "Team"]).to_csv(OUT / "perfiles.csv")
    weight.round(4).to_csv(OUT / "peso_del_auto.csv", index_label="metrica")
    pd.DataFrame(power).to_csv(OUT / "potencia.csv", index=False)
    (OUT / "resumen.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))
    print(out.sort_values(["grupo_descriptivo", "Team"]).to_string())
    print(weight.round(3).to_string())
    print(pd.DataFrame(power).to_string(index=False))


if __name__ == "__main__":
    main()
