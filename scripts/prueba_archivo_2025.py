#!/usr/bin/env python
"""Corre el pipeline por defecto sobre el export de TracingInsights y guarda la matriz por vuelta.

    python scripts/prueba_archivo_2025.py --archive /ruta/2025 --event "Italian Grand Prix"

``--mode suelta`` es ``run_pipeline.py --circuit``. ``--mode temporada`` saca
``season.exclude_columns``, guarda la matriz por vuelta y corre los tres nulos.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import pandas as pd

from archive_session import build_archive_session
from f1_style_clustering.analysis.round2 import prepare_style_matrix
from f1_style_clustering.analysis.triple_null import run_triple_null
from f1_style_clustering.config import load_circuit_config, load_config, uncorrected_lap_matrix
from f1_style_clustering.features.screening import style_columns
from f1_style_clustering.pipeline import run_pipeline
from f1_style_clustering.season import event_slug, season_exclude_columns

OUT = _ROOT / "docs" / "huella_companeros_2025"


def run_single(session, config, circuits) -> dict:
    """La corrida suelta de una carrera, con las columnas por defecto."""
    result = run_pipeline(session, config=config, circuit_config=circuits)
    if result.get("error"):
        return {"error": result["error"]}
    labels = pd.Series(result["cluster_labels"])
    row = result["eval_df"]
    return {"vueltas": len(labels), "columnas": len(style_columns(result["df_raw"])),
            "pilotos": int(result["df_raw"]["Driver"].nunique()), "k": int(result["k_used"]),
            "regla": result["k_rule"], "tamanos": sorted(labels.value_counts().tolist(), reverse=True),
            "evaluacion": json.loads(pd.DataFrame(row).reset_index().to_json(orient="records"))}


def run_season_mode(session, config, circuits, out: Path, slug: str, replicates: int) -> dict:
    """Matriz de temporada, su K-means y los tres nulos. Guarda la matriz por vuelta."""
    prepared = prepare_style_matrix(session, config, circuits, exclude_columns=season_exclude_columns(config))
    frame = pd.DataFrame(prepared["frame"]).copy()
    cols = style_columns(frame)
    laps = pd.DataFrame(session.laps)[["Driver", "LapNumber", "Stint"]]
    keep = [c for c in ("Driver", "Team", "LapNumber", "Compound", "TyreLife") if c in frame.columns]
    table = frame[keep + cols].reset_index(drop=True)
    table = table.merge(laps, on=["Driver", "LapNumber"], how="left")
    table = table.merge(session.traffic, on=["Driver", "LapNumber"], how="left")
    table.round(6).to_csv(out / f"vueltas_{slug}.csv", index=False)
    if replicates <= 0:
        return {"vueltas": len(frame), "columnas": len(cols), "zonas": prepared["zone_source"], "dropna": prepared["dropna"]}
    null = run_triple_null(frame[cols], config, n_replicates=replicates, seed=42)
    if null.get("error"):
        return {"vueltas": len(frame), "error": null["error"]}
    real = null["real"]
    return {"vueltas": len(frame), "columnas": len(cols), "k": real.get("k"), "silueta": real.get("silhouette"),
            "supera_los_tres": null["structure"],
            "nulos": {n: {k: b[k] for k in ("n", "percentile", "p95", "beats_p95")} for n, b in null["nulls"].items()}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--mode", choices=["suelta", "temporada"], default="temporada")
    parser.add_argument("--out", default=str(OUT))
    parser.add_argument("--replicates", type=int, default=50)
    args = parser.parse_args()
    config, circuits = uncorrected_lap_matrix(load_config()), load_circuit_config()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    slug = event_slug(args.event)
    session = build_archive_session(args.event, Path(args.archive))
    if args.mode == "suelta":
        report = run_single(session, config, circuits)
    else:
        report = run_season_mode(session, config, circuits, out, slug, args.replicates)
    report = {"evento": args.event, "modo": args.mode, **report}
    text = json.dumps(report, indent=2, ensure_ascii=False, default=float)
    (out / f"pipeline_{slug}_{args.mode}.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
