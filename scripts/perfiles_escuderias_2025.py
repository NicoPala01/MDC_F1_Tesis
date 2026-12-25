#!/usr/bin/env python
"""Perfil de cada escudería y si se repite. Reglas: ``docs/perfiles_escuderias_2025/protocolo.md``.

Necesita las matrices de ``clustering_corregido_2025.py matrices`` y las tablas de ``huella_extraer.py``.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd

from f1_style_clustering.analysis.teammate_fingerprint import field_scaled
from f1_style_clustering.features.screening import style_columns
from perfiles_pilotos_2025 import MIN_LAPS, SPLIT_TEAM, driver_race_table

OUT = _ROOT / "docs" / "perfiles_escuderias_2025"
FINGERPRINT = Path(os.environ.get("HUELLA_DIR", _ROOT / "docs" / "huella_companeros_2025"))
MIN_SIZE, MIN_SIGN, MIN_RACES, MIN_TRAIN = 0.3, 0.7, 8, 3


def to_cube(table: pd.DataFrame, drivers, races, columns) -> np.ndarray:
    """Carrera × piloto × métrica, NaN donde no se midió. Los compañeros van uno al lado del otro."""
    return np.stack([table[table["race"] == r].set_index("Driver").reindex(drivers)[columns].to_numpy(float) for r in races])


def speed_table(races) -> pd.DataFrame:
    parts = []
    for race in races:
        laps = pd.read_csv(FINGERPRINT / "sensibilidad" / f"velocidad_{race}.csv")
        scaled = field_scaled(laps, style_columns(laps)).rename(columns=lambda c: c.removeprefix("z__"))
        scaled = scaled[scaled["Driver"].map(SPLIT_TEAM).fillna(scaled["Team"]) == scaled["Team"]]
        groups = scaled.drop(columns="LapNumber").groupby(["Driver", "Team"])
        parts.append(groups.median()[groups.size() >= MIN_LAPS].assign(race=race).reset_index())
    return pd.concat(parts, ignore_index=True)


def pace(drivers, races) -> np.ndarray:
    laps = pd.read_csv(FINGERPRINT / "contexto_vueltas.csv")
    field = laps.groupby(["race", "LapNumber"])["lap_time"].transform("median")
    laps["pace"] = 100 * (laps["lap_time"] / field - 1)
    return laps.pivot_table(index="race", columns="Driver", values="pace", aggfunc="median").reindex(index=races, columns=drivers).to_numpy()


def without_pace(cube: np.ndarray, speed: np.ndarray) -> np.ndarray:
    """Residuo, dentro de cada carrera y entre pilotos, de cada métrica contra el ritmo."""
    out = cube.copy()
    for r in range(cube.shape[0]):
        for m in range(cube.shape[2]):
            ok = np.isfinite(cube[r, :, m]) & np.isfinite(speed[r])
            out[r, ~ok, m] = np.nan
            if ok.sum() > 2:
                out[r, ok, m] -= np.polyval(np.polyfit(speed[r, ok], cube[r, ok, m], 1), speed[r, ok])
    return out


def _centres(cube: np.ndarray, held: int):
    """Media por piloto en las otras carreras y desvío de cada métrica; NaN si la métrica no alcanza."""
    train = np.delete(cube, held, axis=0)
    seen = np.isfinite(train)
    count = seen.sum(axis=0)
    mean = np.where(seen, train, 0.0).sum(axis=0) / np.maximum(count, 1)
    usable = (count >= MIN_TRAIN).all(axis=0)
    spread = np.array([np.std(train[..., m][seen[..., m]]) if usable[m] else np.nan for m in range(cube.shape[2])])
    return np.where(usable, mean, np.nan), np.where(spread > 1e-9, spread, np.nan)


def _distance(points: np.ndarray, centres: np.ndarray, spread: np.ndarray) -> np.ndarray:
    """Punto × centro, media sobre las métricas medidas. Una fila sin métricas queda en NaN."""
    square = ((points[:, None] - centres[None]) / spread) ** 2
    seen = np.isfinite(square)
    return np.where(seen.any(axis=2), np.sqrt(np.where(seen, square, 0.0).sum(axis=2) / np.maximum(seen.sum(axis=2), 1)), np.nan)


def team_hits(cube: np.ndarray) -> np.ndarray:
    """Prueba A: carrera × piloto, 1 si el equipo más cercano es el propio."""
    own = np.arange(cube.shape[1]) // 2
    hits = np.full(cube.shape[:2], np.nan)
    for r in range(cube.shape[0]):
        mean, spread = _centres(cube, r)
        d = _distance(cube[r], (mean[0::2] + mean[1::2]) / 2, spread)
        ok = np.isfinite(d).all(axis=1)
        hits[r, ok] = d[ok].argmin(axis=1) == own[ok]
    return hits


def driver_distances(cube: np.ndarray) -> np.ndarray:
    """Carrera × piloto en la carrera × centro de cada piloto en las otras."""
    return np.stack([_distance(cube[r], *_centres(cube, r)) for r in range(cube.shape[0])])


def mate_scores(distances: np.ndarray, mate: np.ndarray):
    """Prueba B, por carrera y piloto: fracción de rivales más lejos que ``mate`` y acierto esperado entre 10 equipos."""
    n = len(mate)
    farther = distances > distances[:, np.arange(n), mate][..., None]
    rival = np.ones((n, n), bool)
    rival[np.arange(n), np.arange(n)] = rival[np.arange(n), mate] = False
    share = (farther & rival).sum(axis=2) / (n - 2)
    # Un representante al azar por equipo rival: el producto, sobre los equipos, de cuántos de sus dos quedan más lejos.
    pair_mean = (farther.astype(float) + farther[:, :, mate]) / 2
    leaders = np.array([i for i in range(n) if i < mate[i]])
    factor = np.where(rival[:, leaders][None], pair_mean[:, :, leaders], 1.0)
    top = factor.prod(axis=2)
    absent = ~np.isfinite(distances).all(axis=2)
    share[absent] = top[absent] = np.nan
    return share, top


def random_mates(n: int, rng) -> np.ndarray:
    order, mate = rng.permutation(n), np.empty(n, int)
    mate[order[0::2]], mate[order[1::2]] = order[1::2], order[0::2]
    return mate


def test_b(cube: np.ndarray, n: int = 10_000):
    distances = driver_distances(cube)
    mate = np.arange(cube.shape[1]) ^ 1
    share, top = mate_scores(distances, mate)
    rng = np.random.default_rng(43)
    null = np.array([[np.nanmean(v) for v in mate_scores(distances, random_mates(len(mate), rng))] for _ in range(n)])
    seen = [float(np.nanmean(share)), float(np.nanmean(top))]
    p = [(1 + int((null[:, i] >= seen[i]).sum())) / (1 + n) for i in (0, 1)]
    return {"fraccion_rivales_mas_lejos": seen[0], "p": p[0], "acierto_entre_10": seen[1], "azar_acierto": float(null[:, 1].mean()), "p_acierto": p[1]}, share, distances


def describe(cube: np.ndarray, teams, drivers, columns) -> pd.DataFrame:
    rng, rows = np.random.default_rng(44), []
    team_cube = (cube[:, 0::2] + cube[:, 1::2]) / 2
    for t, team in enumerate(teams):
        others = np.delete(team_cube, t, axis=1)
        for m, column in enumerate(columns):
            enough = np.isfinite(others[..., m]).sum(axis=1) >= 5
            centre = np.array([np.nanmedian(row) if ok else np.nan for row, ok in zip(others[..., m], enough)])
            value = team_cube[:, t, m] - centre
            value = value[np.isfinite(value)]
            row = {"equipo": team, "metrica": column, "carreras": len(value)}
            if len(value) >= MIN_RACES:
                size = float(np.median(value))
                boot = np.median(rng.choice(value, (2000, len(value))), axis=1)
                same = float((np.sign(value) == np.sign(size)).mean())
                each = [np.nanmedian(cube[:, 2 * t + i, m] - centre) for i in (0, 1)]
                trait = abs(size) >= MIN_SIZE and same >= MIN_SIGN
                row |= {"diferencia": size, "bajo": np.percentile(boot, 2.5), "alto": np.percentile(boot, 97.5), "mismo_signo": same,
                        "piloto_1": drivers[2 * t], "dif_1": each[0], "piloto_2": drivers[2 * t + 1], "dif_2": each[1], "rasgo": trait,
                        "compartido": trait and all(np.sign(e) == np.sign(size) and abs(e) >= MIN_SIZE for e in each)}
            rows.append(row)
    return pd.DataFrame(rows)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    table = driver_race_table()
    roster = table.groupby("Driver")["Team"].first().reset_index().sort_values(["Team", "Driver"])
    drivers, teams = list(roster["Driver"]), list(roster["Team"].drop_duplicates())
    assert (roster["Team"].value_counts() == 2).all() and len(teams) == 10
    races = sorted(table["race"].unique())
    columns = [c for c in table if c not in ("race", "Driver", "Team")]
    cube = to_cube(table, drivers, races, columns)

    traits = describe(cube, teams, drivers, columns)
    traits.round(3).to_csv(OUT / "rasgos.csv", index=False)

    hits = team_hits(cube)
    rng, n = np.random.default_rng(42), len(drivers)
    null = []
    for _ in range(1000):
        shuffled = np.stack([race[(2 * rng.permutation(n // 2)[:, None] + [0, 1]).ravel()] for race in cube])
        null.append(np.nanmean(team_hits(shuffled)))
    accuracy = float(np.nanmean(hits))
    result = {"carreras": len(races), "pilotos": n, "metricas": len(columns),
              "A_equipo": {"acierto": accuracy, "azar": float(np.mean(null)), "p": (1 + sum(v >= accuracy for v in null)) / 1001}}
    result["B_companero"], share, distances = test_b(cube)

    apex = np.array(["apex_speed" in c for c in columns])
    speed = speed_table(races)
    speed_columns = [c for c in speed if c not in ("race", "Driver", "Team")]
    controls = {"sin_ritmo": without_pace(cube, pace(drivers, races)), "solo_pedales": cube[..., ~apex],
                "solo_velocidad": to_cube(speed, drivers, races, speed_columns)}
    per_team = {"todo": share}
    result["controles"] = {}
    for name, other in controls.items():
        result["controles"][name], per_team[name], _ = test_b(other)

    # Percentil de cada pareja de compañeros entre las 180 parejas de equipos distintos, con la misma cuenta.
    def similarity(i: int, j: int) -> float:
        mate = np.arange(n) ^ 1
        out = []
        for a, b in ((i, j), (j, i)):
            valid = np.isfinite(distances[:, a]).all(axis=1)
            others = [k for k in range(n) if k not in (a, b) and k != (mate[a] if b != mate[a] else -1)]
            out.append((distances[valid][:, a, others] > distances[valid][:, a, [b]]).mean(axis=1).mean())
        return float(np.mean(out))

    rivals = np.array([similarity(i, j) for i in range(n) for j in range(i + 1, n) if i // 2 != j // 2])
    rows = []
    for t, team in enumerate(teams):
        own = share[:, [2 * t, 2 * t + 1]]
        value = float(np.nanmean(np.nanmean(own, axis=0)))
        rows.append({"equipo": team, "pilotos": f"{drivers[2 * t]}-{drivers[2 * t + 1]}", "parecido_companeros": value,
                     "lectura": "coinciden" if value >= 0.8 else "a medias" if value >= 0.6 else "no coinciden",
                     "percentil_entre_rivales": float((rivals < value).mean() * 100),
                     "acierto_equipo": float(np.nanmean(hits[:, [2 * t, 2 * t + 1]])),
                     **{name: float(np.nanmean(np.nanmean(s[:, [2 * t, 2 * t + 1]], axis=0))) for name, s in per_team.items() if name != "todo"}})
    summary = pd.DataFrame(rows)
    summary.round(4).to_csv(OUT / "por_equipo.csv", index=False)
    result["se_reconoce_el_equipo"] = bool(result["A_equipo"]["p"] < 0.05 and result["B_companero"]["p"] < 0.05)
    (OUT / "resumen.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=1, ensure_ascii=False))
    print(summary.round(3).to_string(index=False))
    print(traits[traits["rasgo"] == True].drop(columns=["rasgo"]).round(2).to_string(index=False))  # noqa: E712


if __name__ == "__main__":
    main()
