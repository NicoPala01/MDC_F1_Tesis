#!/usr/bin/env python
"""Matrices por vuelta de una temporada del export, con las variantes de ``decisiones.md``.

    python scripts/huella_extraer.py --archive /ruta/2025 --year 2025 --out docs/huella_companeros_2025

``vueltas_<gp>.csv`` es la matriz de temporada del pipeline. En ``sensibilidad/`` van
``incompletas_<gp>.csv`` (conserva las vueltas a las que les falta una columna) y
``coast15_<gp>.csv`` (coast con acelerador ≤ 15 en vez de ≤ 5) y ``velocidad_<gp>.csv``
(seis columnas sacadas sólo de la velocidad) y ``por_curva_<gp>.csv`` (centrada en cada curva).
``zonas_<gp>.csv`` es la tabla larga, una fila por vuelta y zona, sin centrar. Una carrera ya escrita se saltea.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MPLBACKEND", "Agg")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import numpy as np
import pandas as pd

from archive_session import build_archive_session
from f1_style_clustering.analysis.round2 import prepare_style_matrix
from f1_style_clustering.config import load_circuit_config, load_config, uncorrected_lap_matrix
from f1_style_clustering.features import aggregators, metrics
from f1_style_clustering.features.preprocessor import normalize_typology_session_median
from f1_style_clustering.features.screening import style_columns
from f1_style_clustering.pipeline import _normalize_lap_matrix
from f1_style_clustering.season import event_slug, season_exclude_columns

META = ["Driver", "Team", "LapNumber", "Compound", "TyreLife"]
MAX_MISSING = 0.5
COAST_SENSITIVITY = 15.0
CHANNELS = ("Distance", "Speed", "Throttle", "Brake", "ThrottleRate", "TimeDelta", "SpeedMS")


PEDAL_FEATURES = ("brake_point_rel", "trail_brake_frac", "apex_speed_rel", "throttle_attack", "coast_frac", "full_throttle_frac")
SPEED_FEATURES = ("v_entrada", "v_minima", "v_salida", "v_media", "pos_minima", "pos_caida")
DROP_KMH = 5.0
ZONE_COLUMNS = ("corner", "typology", *PEDAL_FEATURES, *SPEED_FEATURES, "coast15", "metros_de_freno_antes")


def speed_only(fragment: pd.DataFrame, track_length=None) -> dict:
    """La zona descrita sólo con velocidad. Las posiciones son fracción del largo de la zona."""
    if fragment is None or len(fragment) < 4:
        return dict.fromkeys(SPEED_FEATURES, np.nan)
    speed = fragment["Speed"].to_numpy(float)
    along = fragment["Distance"].to_numpy(float) - float(fragment["Distance"].iloc[0])
    if track_length:
        along = np.where(along < 0, along + track_length, along)
    order = np.argsort(along, kind="stable")
    speed, along = speed[order], along[order] / max(along.max(), 1e-9)
    low = int(speed.argmin())
    peak = np.maximum.accumulate(speed)
    falling = np.flatnonzero(peak - speed > DROP_KMH)
    return {"v_entrada": speed[0], "v_minima": speed[low], "v_salida": speed[-1], "v_media": float(np.trapezoid(speed, along)),
            "pos_minima": along[low], "pos_caida": along[falling[0]] if len(falling) else np.nan}


def braking_before(telemetry: pd.DataFrame, fragment: pd.DataFrame) -> float:
    """Metros que el freno llevaba pisado antes de la primera muestra de la zona. 0 si no lo estaba."""
    if fragment is None or fragment.empty or not bool(fragment["Brake"].iloc[0]):
        return 0.0
    distance, brake = telemetry["Distance"].to_numpy(float), telemetry["Brake"].to_numpy(bool)
    start = first = int(np.abs(distance - float(fragment["Distance"].iloc[0])).argmin())
    while first > 0 and brake[first - 1]:
        first -= 1
    return float(distance[start] - distance[first])


def with_incomplete_laps(lap_typ: pd.DataFrame, exclude, candidates=PEDAL_FEATURES) -> pd.DataFrame:
    """La misma matriz sin descartar vueltas. Se va la columna que falta en más de la mitad."""
    features = [c for c in candidates if c in lap_typ]
    wide = lap_typ.pivot_table(index=["Driver", "LapNumber"], columns="typology", values=features, aggfunc="median")
    wide.columns = [f"{typ}__{feature}" for feature, typ in wide.columns]
    wide = wide.drop(columns=[c for c in exclude if c in wide])
    wide = wide.loc[:, wide.isna().mean() <= MAX_MISSING]
    meta = lap_typ.groupby(["Driver", "LapNumber"])[["Team", "Compound", "TyreLife"]].first()
    return _normalize_lap_matrix(wide.join(meta).reset_index(), True, True)[0]


def is_dry(race_dir: Path) -> bool:
    used = set()
    for path in race_dir.glob("*/laptimes.json"):
        used |= {str(c) for c in json.loads(path.read_text(encoding="utf-8"))["compound"]}
    return bool(used) and not used & {"INTERMEDIATE", "WET"}


def both_coast_matrices(session, config, circuits, exclude):
    """``prepare_style_matrix`` con los dos umbrales de coast, leyendo la telemetría una sola vez.

    Las columnas y cuentas son las del pipeline. Sólo se evita repetir la lectura, arrastrar
    canales que no se usan y contar muestras para avisos.
    """
    coast, build, prepare = aggregators.get_coast_frac, aggregators.build_long_style_table, aggregators.prepare_lap_telemetry
    add_lap = aggregators.WindowSampling.add_lap
    wide_coast, speeds, extra, long, current = [], [], [], [], []

    def coast_and_record(fragment, track_length=None):
        wide_coast.append(metrics.get_coast_frac(fragment, track_length, COAST_SENSITIVITY))
        speeds.append(speed_only(fragment, track_length))
        extra.append(braking_before(current[-1], fragment))
        return coast(fragment, track_length)

    def light_telemetry(lap):
        full = prepare(lap)
        current[:] = [None if full is None else pd.DataFrame({c: full[c].to_numpy() for c in CHANNELS if c in full})]
        return current[0]

    def build_and_keep(*args, **kwargs):
        long.append(build(*args, **kwargs))
        return long[0]

    aggregators.get_coast_frac, aggregators.prepare_lap_telemetry = coast_and_record, light_telemetry
    aggregators.build_long_style_table = build_and_keep
    aggregators.WindowSampling.add_lap = lambda *args, **kwargs: None
    try:
        base = prepare_style_matrix(session, config, circuits, exclude_columns=exclude)
        if len(wide_coast) != len(long[0]):
            raise RuntimeError("una fila de la tabla larga no tiene su coast alternativo")
        other = long[0].assign(coast_frac=wide_coast)
        aggregators.build_long_style_table = lambda *args, **kwargs: other
        by_speed = pd.concat([long[0].reset_index(drop=True), pd.DataFrame(speeds)], axis=1)
        by_speed = by_speed.assign(coast15=wide_coast, metros_de_freno_antes=extra)
        return base, by_speed, long[0], prepare_style_matrix(session, config, circuits, exclude_columns=exclude)
    finally:
        aggregators.get_coast_frac, aggregators.build_long_style_table = coast, build
        aggregators.prepare_lap_telemetry, aggregators.WindowSampling.add_lap = prepare, add_lap


def extract(job) -> str:
    archive, year, event, out = job
    slug, side = event_slug(event), out / "sensibilidad"
    targets = [out / f"vueltas_{slug}.csv", side / f"incompletas_{slug}.csv", side / f"coast15_{slug}.csv",
               side / f"velocidad_{slug}.csv", side / f"por_curva_{slug}.csv",
               side / f"zonas_{slug}.csv"]
    if all(t.is_file() for t in targets):
        return f"{slug}: ya estaba"
    config, circuits = uncorrected_lap_matrix(load_config()), load_circuit_config()
    exclude = season_exclude_columns(config)
    session = build_archive_session(event, archive, year=year)
    base, by_speed, long, other = both_coast_matrices(session, config, circuits, exclude)
    relative = normalize_typology_session_median(by_speed, feature_cols=list(SPEED_FEATURES))
    frames = [base["frame"], with_incomplete_laps(base["lap_typ"], exclude), other["frame"],
              with_incomplete_laps(relative, [], SPEED_FEATURES),
              with_incomplete_laps(normalize_typology_session_median(long, list(PEDAL_FEATURES), "corner"), exclude), by_speed]
    laps = pd.DataFrame(session.laps)[["Driver", "LapNumber", "Stint"]]
    for target, frame in zip(targets, frames):
        if target.is_file():
            continue
        table = pd.DataFrame(frame)
        table = table[[c for c in META if c in table] + [c for c in table if "__" in str(c) or c in ZONE_COLUMNS]].reset_index(drop=True)
        table = table.merge(laps, on=["Driver", "LapNumber"], how="left").merge(session.traffic, on=["Driver", "LapNumber"], how="left")
        table.round(6).to_csv(target, index=False)
    return f"{slug}: {len(frames[0])} vueltas, {len(frames[1])} con incompletas"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--year", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--event", action="append")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    args = parser.parse_args()
    (args.out / "sensibilidad").mkdir(parents=True, exist_ok=True)
    events = args.event or sorted(p.parent.name for p in args.archive.glob("*/Race") if is_dry(p))
    with ProcessPoolExecutor(max_workers=args.workers, max_tasks_per_child=1) as pool:
        for line in pool.map(extract, [(args.archive, args.year, e, args.out) for e in events]):
            print(line, flush=True)


if __name__ == "__main__":
    main()
