#!/usr/bin/env python
"""Huella entre compañeros sobre las matrices por vuelta de ``docs/huella_companeros_2025/``.

No necesita red ni el archivo: lee ``vueltas_<gp>.csv``. Escribe ``duplas.csv`` y ``resumen.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

import numpy as np
import pandas as pd

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.features.screening import style_columns

OUT = _ROOT / "docs" / "huella_companeros_2025"
RACES = {"italia": "italian_grand_prix", "barein": "bahrain_grand_prix"}


def main() -> None:
    laps = {name: tf.with_context(pd.read_csv(OUT / f"vueltas_{slug}.csv")) for name, slug in RACES.items()}
    style = [c for c in style_columns(laps["italia"]) if c in laps["barein"].columns]
    shape = [c for c in style if "apex_speed" not in c]
    variants = {
        "principal": (style, None),
        "solo_forma": (shape, None),
        "aire_limpio": (style, tf.CLEAN_AIR_MAX_SHARE),
        "solo_contexto": (list(tf.CONTEXT), None),
    }
    pairs = tf.teammate_pairs(*laps.values())
    rivals = tf.rival_pairs(*laps.values())
    rows, summary = [], {}
    for variant, (cols, max_traffic) in variants.items():
        used = {n: (f if max_traffic is None else f[f["traffic_share"] < max_traffic]) for n, f in laps.items()}
        scaled = {n: tf.field_scaled(f, cols) for n, f in used.items()}
        own = []
        for team, a, b in pairs:
            row = {"variante": variant, "equipo": team, "dupla": f"{a}-{b}"}
            for name, frame in scaled.items():
                res = tf.within_race(frame, a, b, n_permutations=tf.N_PERMUTATIONS if variant == "principal" else 0)
                row.update({f"{name}_{k}": v for k, v in res.items()})
            moved = tf.transfer_auc(scaled["italia"], scaled["barein"], a, b)
            row.update(italia_a_barein=moved["auc_1_2"], barein_a_italia=moved["auc_2_1"], transferencia=moved["auc"])
            own.append(row)
        rows += own
        frame = pd.DataFrame(own)
        other = np.array([tf.transfer_auc(scaled["italia"], scaled["barein"], a, b)["auc"] for a, b in rivals])
        moved = frame["transferencia"].dropna()
        summary[variant] = {
            "columnas": len(cols),
            "duplas": int(len(moved)),
            "transferencia_media": float(moved.mean()) if len(moved) else None,
            "duplas_sobre_0_5": int((moved > 0.5).sum()),
            "p_signflip": tf.exact_signflip(moved - 0.5),
            "italia_auc_media": float(frame["italia_auc"].mean()),
            "barein_auc_media": float(frame["barein_auc"].mean()),
            "rivales_transferencia_media": float(np.nanmean(other)) if np.isfinite(other).any() else None,
            "rivales_n": int(np.isfinite(other).sum()),
        }
    main_, form, clean = (summary[k] for k in ("principal", "solo_forma", "aire_limpio"))
    summary["veredicto"] = {
        "primaria": bool(main_["p_signflip"] < 0.05 and main_["transferencia_media"] >= 0.60),
        "forma_acompana": bool((form["transferencia_media"] or 0) > 0.55),
        "aire_limpio_acompana": bool((clean["transferencia_media"] or 0) > 0.55),
        "supera_contexto": bool(main_["transferencia_media"] > (summary["solo_contexto"]["transferencia_media"] or 0)),
    }
    pd.DataFrame(rows).round(4).to_csv(OUT / "duplas.csv", index=False)
    (OUT / "resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(pd.DataFrame(rows).round(3).to_string())


if __name__ == "__main__":
    main()
