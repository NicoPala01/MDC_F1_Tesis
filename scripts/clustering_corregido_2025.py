#!/usr/bin/env python
"""Clustering 2025 con la matriz corregida, al lado de la original. Reglas: ``docs/huella_companeros_2025/decisiones.md``.

    python scripts/clustering_corregido_2025.py matrices --archive /ruta/2025
    python scripts/clustering_corregido_2025.py analisis
    python scripts/clustering_corregido_2025.py tablas

``matrices`` lee la telemetría una vez por carrera y arma las dos matrices. ``analisis`` corre lo
declarado, un JSON por carrera y método, y saltea lo que ya está. Semillas y réplicas: las del proyecto.
``tablas --previas`` toma el GMM y la grilla de otra corrida en las carreras cuya matriz no cambió, y lo comprueba.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")
os.environ.setdefault("MPLBACKEND", "Agg")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import pandas as pd

from archive_session import build_archive_session
from f1_style_clustering.analysis.continuous_profile import congruence_summary, pairwise_congruence, run_race_profile
from f1_style_clustering.analysis.gmm_select import run_race_gmm
from f1_style_clustering.analysis.model_grid import GridSettings, run_matrix
from f1_style_clustering.analysis.round2 import jsonable, prepare_style_matrix, teams_from_results_frame
from f1_style_clustering.analysis.triple_null import N_REPLICATES, run_triple_null
from f1_style_clustering.config import load_circuit_config, load_config, uncorrected_lap_matrix
from f1_style_clustering.features.aggregators import build_long_style_table, real_corner_names
from f1_style_clustering.features import aggregators
from f1_style_clustering.features.screening import style_columns
from f1_style_clustering.features.zoi import extract_circuit_zones, resolve_selected_corners
from huella_extraer import CHANNELS
from f1_style_clustering.season import event_slug, season_exclude_columns

OUT = _ROOT / "docs" / "clustering_corregido_2025"
MATRICES, RUNS = OUT / "matrices", OUT / "runs"
VERSIONS = ("original", "corregida")
JOBS = [("nulos", "original"), ("nulos", "corregida"), ("perfil", "original"), ("perfil", "corregida"),
        ("gmm", "corregida"), ("grilla", "corregida")]


def build(job) -> str:
    archive, event = job
    slug = event_slug(event)
    if all((MATRICES / f"{slug}_{v}.csv").is_file() for v in VERSIONS):
        return f"{slug}: ya estaba"
    config, circuits = load_config(), load_circuit_config()
    # Lectura liviana: mismos números, sin canales que no se usan ni el recuento para avisos.
    prepare = aggregators.prepare_lap_telemetry
    if not hasattr(prepare, "light"):
        def light(lap):
            full = prepare(lap)
            return None if full is None else pd.DataFrame({c: full[c].to_numpy() for c in CHANNELS if c in full})
        light.light = True
        aggregators.prepare_lap_telemetry = light
        aggregators.WindowSampling.add_lap = lambda *args, **kwargs: None
    session = build_archive_session(event, archive)
    selected, _ = resolve_selected_corners(session, circuits)
    zones = extract_circuit_zones(session, circuit_config=circuits, selected_corners=selected)
    filt = config["data_filtering"]
    long_df = build_long_style_table(session, analysis_zones=zones, circuit_config=circuits, push_mode=bool(filt["push_mode"]),
                                     min_valid_laps=int(filt["min_valid_laps_per_driver"]), include_throttle_onset=False)
    info = {"zonas": int(long_df["corner"].nunique()), "zonas_reales": len(real_corner_names(long_df)),
            "teams": teams_from_results_frame(session.results).to_dict()}
    for version, cfg in zip(VERSIONS, (uncorrected_lap_matrix(config), config)):
        prepared = prepare_style_matrix(session, cfg, circuits, exclude_columns=season_exclude_columns(cfg), long_df=long_df)
        prepared["frame"].to_csv(MATRICES / f"{slug}_{version}.csv", index_label="LapId")
        info[version] = {"vueltas": len(prepared["frame"]), "columnas": style_columns(prepared["frame"]),
                         "descartadas": prepared["dropna"].get("n_dropped"), "poco_medidas": prepared["dropna"].get("low_coverage_columns")}
    (MATRICES / f"{slug}.json").write_text(json.dumps(jsonable(info), indent=1, ensure_ascii=False), encoding="utf-8")
    return f"{slug}: {info['zonas_reales']}/{info['zonas']} zonas, {info['original']['vueltas']} -> {info['corregida']['vueltas']} vueltas"


def analyse(job) -> str:
    slug, method, version = job
    target = RUNS / f"{slug}_{method}_{version}.json"
    if target.is_file():
        return f"{target.stem}: ya estaba"
    start = time.time()
    config = load_config()
    config["clustering"]["seed_stability_on_ties_only"] = True  # el mismo k, en una cuarta parte del tiempo
    frame = pd.read_csv(MATRICES / f"{slug}_{version}.csv", index_col="LapId", float_precision="round_trip")
    teams = pd.Series(json.loads((MATRICES / f"{slug}.json").read_text(encoding="utf-8"))["teams"])
    if method == "nulos":
        result = run_triple_null(frame[style_columns(frame)], config, n_replicates=N_REPLICATES, seed=42,
                                 drivers=frame["Driver"].astype(str).tolist(), teams=teams)
    elif method == "perfil":
        result = run_race_profile(frame, teams)
    elif method == "gmm":
        result = run_race_gmm(frame, workers=1)
    else:
        result = run_matrix(frame, GridSettings.from_config(config), workers=1)
    target.write_text(json.dumps(jsonable(result), ensure_ascii=False), encoding="utf-8")
    return f"{target.stem}: {time.time() - start:.0f} s"


def pooled(function, jobs, workers) -> None:
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for future in as_completed([pool.submit(function, job) for job in jobs]):
            print(future.result(), flush=True)


def reuse(folder: Path, slug: str, row: dict) -> tuple:
    """GMM y grilla de una corrida anterior, sólo si la matriz de esa carrera no cambió.

    Se comprueba con lo que sí se volvió a correr: vueltas, k, silueta, los tres nulos y el perfil continuo.
    """
    old = pd.read_csv(folder / "por_carrera.csv").set_index("carrera").loc[slug]
    for column, value in row.items():
        if column.endswith("_corregida") and not (pd.isna(value) and pd.isna(old[column])) and abs(float(value) - float(old[column])) > 1e-4:
            raise SystemExit(f"{slug}: {column} cambió de {old[column]} a {value}; hay que correr gmm y grilla")
    grid = pd.read_csv(folder / "grilla.csv")
    keep = ["gmm_k", "gmm_gauss", "gmm_copula", "gmm_supera_dos", "grilla_superan", "grilla_modelos", "consenso"]
    return old[keep].to_dict(), grid[grid["carrera"] == slug].to_dict("records")


def tables(previous: Path | None = None) -> None:
    rows, models, loadings = [], [], {version: {} for version in VERSIONS}
    read = lambda slug, name: json.loads((RUNS / f"{slug}_{name}.json").read_text(encoding="utf-8"))
    for path in sorted(MATRICES.glob("*_grand_prix.json")):
        slug, info = path.stem, json.loads(path.read_text(encoding="utf-8"))
        row = {"carrera": slug, "zonas": info["zonas"], "zonas_reales": info["zonas_reales"]}
        for version in VERSIONS:
            null, profile = read(slug, f"nulos_{version}"), read(slug, f"perfil_{version}")
            real = null.get("real") or {}
            loadings[version][slug] = pd.DataFrame(profile["loadings"]).set_index("feature")
            row |= {f"vueltas_{version}": info[version]["vueltas"], f"columnas_{version}": len(info[version]["columnas"]),
                    f"k_{version}": real.get("k"), f"silueta_{version}": real.get("silhouette")}
            for name, short in (("column_permutation", "perm"), ("gaussian", "gauss"), ("gaussian_copula", "copula")):
                row[f"{short}_{version}"] = ((null.get("nulls") or {}).get(name) or {}).get("percentile")
            row |= {f"supera_tres_{version}": bool(null.get("structure")), f"componentes_{version}": profile["n_components"],
                    f"companeros_cerca_{version}": profile["teammates"]["closer"], f"companeros_percentil_{version}": profile["teammates"]["percentile"]}
        if previous is not None and not (RUNS / f"{slug}_grilla_corregida.json").is_file():
            kept, kept_models = reuse(previous, slug, row)
            rows.append(row | kept)
            models += kept_models
            continue
        gmm, grid = read(slug, "gmm_corregida"), read(slug, "grilla_corregida")
        winners = [m["method"] for m in grid["models"] if m["beats_all"]]
        row |= {"gmm_k": gmm["k"], "gmm_gauss": gmm["gaussian"].get("percentile"), "gmm_copula": gmm["gaussian_copula"].get("percentile"),
                "gmm_supera_dos": bool(gmm["gaussian"].get("beats_p95") and gmm["gaussian_copula"].get("beats_p95")),
                "grilla_superan": len(winners), "grilla_modelos": " ".join(winners), "consenso": len(winners) >= len(grid["models"]) / 2}
        rows.append(row)
        models += [{"carrera": slug, "modelo": m["method"], "k": m.get("k"), "estructura": m.get("structure"), "supera_los_tres": m["beats_all"]} for m in grid["models"]]
    table = pd.DataFrame(rows)
    table.round(4).to_csv(OUT / "por_carrera.csv", index=False)
    pd.DataFrame(models).round(4).to_csv(OUT / "grilla.csv", index=False)
    flags = [c for c in table if c.startswith(("supera_tres", "companeros_cerca")) or c in ("gmm_supera_dos", "consenso")]
    summary = {"carreras": len(table), **{c: int(table[c].fillna(False).astype(bool).sum()) for c in flags},
               "estructura_y_consenso": int((table["supera_tres_corregida"] & table["consenso"]).sum()),
               "zonas": int(table["zonas"].sum()), "zonas_reales": int(table["zonas_reales"].sum()),
               "vueltas_original": int(table["vueltas_original"].sum()), "vueltas_corregida": int(table["vueltas_corregida"].sum()),
               **{f"congruencia_mediana_{v}": round(congruence_summary(pairwise_congruence(loadings[v]))["median"], 3) for v in VERSIONS}}
    (OUT / "resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))
    print(table.round(3).to_string(index=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paso", choices=["matrices", "analisis", "tablas"])
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--previas", type=Path, help="tablas: carpeta con las tablas de otra corrida, para las carreras sin cambios")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    args = parser.parse_args()
    for folder in (MATRICES, RUNS):
        folder.mkdir(parents=True, exist_ok=True)
    if args.paso == "matrices":
        if args.archive is None:
            parser.error("matrices necesita --archive")
        events = sorted(p.parents[1].name for p in args.archive.glob("*Grand Prix/Race/corners.json") if any(p.parent.glob("*/1*_tel.json")))
        pooled(build, [(args.archive, e) for e in events], args.workers)
    elif args.paso == "analisis":
        slugs = sorted(p.stem for p in MATRICES.glob("*_grand_prix.json"))
        order = {"nulos": 0, "perfil": 1, "gmm": 2, "grilla": 3}
        pooled(analyse, [(s, m, v) for m, v in sorted(JOBS, key=lambda j: order[j[0]]) for s in slugs], args.workers)
    else:
        tables(args.previas)


if __name__ == "__main__":
    main()
