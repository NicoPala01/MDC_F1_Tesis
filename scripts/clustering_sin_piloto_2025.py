#!/usr/bin/env python
"""Tres nulos de una carrera sin un piloto. Exploratorio: mira si una clase o un canal malo de un solo auto decide el resultado."""

from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor

import clustering_corregido_2025 as cc
import pandas as pd

CASES = [("bahrain_grand_prix", "RUS"), ("abu_dhabi_grand_prix", "ANT")]


def run(case) -> dict:
    slug, driver = case
    frame = pd.read_csv(cc.MATRICES / f"{slug}_corregida.csv", index_col="LapId", float_precision="round_trip")
    frame = frame[frame["Driver"] != driver]
    config = cc.load_config()
    config["clustering"]["seed_stability_on_ties_only"] = True
    result = cc.run_triple_null(frame[cc.style_columns(frame)], config, n_replicates=cc.N_REPLICATES, seed=42)
    return {"carrera": slug, "sin": driver, "vueltas": len(frame), "k": result["real"].get("k"), "silueta": result["real"].get("silhouette"),
            **{name: null["percentile"] for name, null in result["nulls"].items()}, "supera_tres": bool(result["structure"])}


if __name__ == "__main__":
    with ProcessPoolExecutor() as pool:
        table = pd.DataFrame(pool.map(run, CASES))
    table.round(4).to_csv(cc.OUT / "sin_piloto.csv", index=False)
    print(table.to_string(index=False))
