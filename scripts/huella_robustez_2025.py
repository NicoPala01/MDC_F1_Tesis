#!/usr/bin/env python
"""Chequeos de la huella escritos DESPUÉS de ver ``resumen.json``. Exploratorios: no deciden."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import pandas as pd

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.features.screening import style_columns
from huella_companeros_2025 import OUT, RACES

FAMILIES = {
    "frenada": ("brake_point", "trail_brake"),
    "velocidad_apice": ("apex_speed",),
    "coast": ("coast",),
    "acelerador": ("throttle",),
}


def main() -> None:
    laps = [pd.read_csv(OUT / f"vueltas_{slug}.csv") for slug in RACES.values()]
    style = [c for c in style_columns(laps[0]) if c in laps[1].columns]
    pairs = tf.teammate_pairs(*laps)
    member = {f: [c for c in style if any(k in c for k in keys)] for f, keys in FAMILIES.items()}
    sets = {"todas": style}
    sets.update({f"solo {f}": cols for f, cols in member.items()})
    sets.update({f"sin {f}": [c for c in style if c not in cols] for f, cols in member.items()})
    rows = []
    for name, cols in sets.items():
        scaled = [tf.field_scaled(f, cols) for f in laps]
        auc = {f"{a}-{b}": tf.transfer_auc(*scaled, a, b)["auc"] for _, a, b in pairs}
        values = pd.Series(auc)
        rows.append({"columnas": name, "n": len(cols), "media": values.mean(), "sobre_0_5": int((values > 0.5).sum()),
                     "p_signflip": tf.exact_signflip(values - 0.5),
                     "peor_media_sin_una_dupla": min(values.drop(k).mean() for k in values.index), **auc})
    table = pd.DataFrame(rows).round(3)
    table.to_csv(OUT / "robustez_exploratoria.csv", index=False)
    print(table.to_string(index=False))
    gaps = []
    scaled = [tf.field_scaled(f, style) for f in laps]
    for _, a, b in pairs:
        for c in [c for c in scaled[0].filter(like="z__") if c in scaled[1]]:
            d = [f.loc[f.Driver == a, c].median() - f.loc[f.Driver == b, c].median() for f in scaled]
            gaps.append({"dupla": f"{a}-{b}", "columna": c[3:], "italia": d[0], "barein": d[1]})
    gaps = pd.DataFrame(gaps)
    gaps["mismo_signo"] = gaps.italia * gaps.barein > 0
    gaps.round(3).to_csv(OUT / "diferencias_por_columna.csv", index=False)
    print(gaps.groupby("columna")["mismo_signo"].sum().sort_values(ascending=False).to_string())
    big = gaps[gaps.mismo_signo & (gaps[["italia", "barein"]].abs().min(axis=1) > 0.4)]
    print(big.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
