#!/usr/bin/env python
"""Huella entre compañeros en las carreras secas de 2025. Reglas: ``protocolo_temporada.md``.

Lee ``docs/huella_companeros_2025/vueltas_<gp>.csv``. No usa red ni el archivo. Con ``HUELLA_DIR`` lee y
escribe en otra carpeta: así se repite con las zonas corregidas sin tocar la corrida confirmatoria.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))

import numpy as np
import pandas as pd

from f1_style_clustering.analysis import teammate_fingerprint as tf
from f1_style_clustering.features.screening import style_columns

OUT = Path(os.environ.get("HUELLA_DIR", _ROOT / "docs" / "huella_companeros_2025"))
SEEN = ("italian_grand_prix", "bahrain_grand_prix")
MAX_INVALID = 0.02
TRAIT_MIN_IQR = 0.3
TRAIT_MIN_SHARE = 0.7


def load_races(folder: Path = OUT, prefix: str = "vueltas_") -> dict:
    races = {}
    for path in sorted(folder.glob(f"{prefix}*.csv")):
        frame = tf.with_context(pd.read_csv(path))
        if "invalid_share" in frame:
            frame = frame[~(frame["invalid_share"] > MAX_INVALID)]
        races[path.stem.removeprefix(prefix)] = frame
    return races


def _score(job):
    variant, team, a, b, data, n_perm = job
    return {"variante": variant, "equipo": team, "dupla": f"{a}-{b}", **tf.persistence_pvalue(data, n_permutations=n_perm)}


def traits(scaled: dict, pairs, cols) -> pd.DataFrame:
    """Diferencia de medianas de la dupla por carrera, en IQR del campo, y cuánto se repite su signo."""
    rows = []
    for team, a, b in pairs:
        for col in cols:
            gaps = []
            for frame in scaled.values():
                own = frame[frame["Team"] == team]
                if f"z__{col}" not in own or min((own["Driver"] == d).sum() for d in (a, b)) < tf.MIN_LAPS:
                    continue
                medians = own.groupby("Driver")[f"z__{col}"].median()
                gaps.append(medians[a] - medians[b])
            gaps = np.asarray(gaps)
            if len(gaps) < tf.MIN_RACES:
                continue
            middle = float(np.median(gaps))
            share = float((np.sign(gaps) == np.sign(middle)).mean()) if middle else 0.0
            rows.append({"equipo": team, "dupla": f"{a}-{b}", "columna": col, "carreras": len(gaps),
                         "diferencia_mediana_iqr": middle, "mismo_signo": share,
                         "rasgo": bool(abs(middle) >= TRAIT_MIN_IQR and share >= TRAIT_MIN_SHARE)})
    return pd.DataFrame(rows)


def main() -> None:
    everything = load_races()
    laps = {name: frame for name, frame in everything.items() if name not in SEEN}
    style = list(dict.fromkeys(c for frame in laps.values() for c in style_columns(frame)))
    shape = [c for c in style if "apex_speed" not in c]
    variants = {
        "principal": (style, False, tf.N_PERMUTATIONS),
        "solo_forma": (shape, False, 0),
        "aire_limpio": (style, True, 0),
        "solo_contexto": (list(tf.CONTEXT), False, 0),
    }
    jobs, by_race, scaled_main, main_pairs = [], [], {}, []
    for variant, (cols, clean, n_perm) in variants.items():
        floor = tf.MIN_LAPS_CLEAN if clean else tf.MIN_LAPS
        frames = {n: (f[f["traffic_share"] < tf.CLEAN_AIR_MAX_SHARE] if clean else f) for n, f in laps.items()}
        scaled = {n: tf.field_scaled(f, [c for c in cols if c in f]) for n, f in frames.items() if len(f)}
        pairs = tf.season_pairs(scaled, min_laps=floor)
        if variant == "principal":
            scaled_main, main_pairs = scaled, pairs
        for team, a, b in pairs:
            data = tf.season_pair_data(scaled, team, a, b, cols, min_laps=floor)
            jobs.append((variant, team, a, b, data, n_perm))
            if variant == "principal":
                by_race += [{"equipo": team, "dupla": f"{a}-{b}", "carrera": n, "auc": v,
                             "n_a": int(data[n][1].sum()), "n_b": int((1 - data[n][1]).sum())}
                            for n, v in tf.leave_one_race_out(data).items()]
    with ProcessPoolExecutor(max_workers=os.cpu_count()) as pool:
        table = pd.DataFrame(pool.map(_score, jobs))
    summary = {"carreras": sorted(laps)}
    for variant, rows in table.groupby("variante", sort=False):
        summary[variant] = {"duplas": len(rows), "auc_media": float(rows["auc"].mean()),
                            "duplas_sobre_0_5": int((rows["auc"] > 0.5).sum()), "p_signflip": tf.exact_signflip(rows["auc"] - 0.5)}
    wide = table.pivot(index="dupla", columns="variante", values="auc")
    summary["principal_menos_contexto_p"] = tf.exact_signflip(wide["principal"] - wide["solo_contexto"])
    seen = {n: tf.field_scaled(everything[n], style_columns(everything[n])) for n in SEEN if n in everything}
    check = []
    for team, a, b in main_pairs:
        train = tf.season_pair_data(scaled_main, team, a, b, style)
        for name, value in tf.season_pair_data(seen, team, a, b, style).items():
            check.append({"dupla": f"{a}-{b}", "carrera": name, "auc": tf.leave_one_race_out({**train, name: value})[name]})
    check = pd.DataFrame(check)
    summary["carreras_ya_vistas_auc"] = check.groupby("carrera")["auc"].mean().to_dict() if len(check) else {}
    s = summary
    s["veredicto"] = {
        "primaria": bool(s["principal"]["p_signflip"] < 0.05 and s["principal"]["auc_media"] >= 0.60),
        "forma": bool(s["solo_forma"]["p_signflip"] < 0.05 and s["solo_forma"]["auc_media"] > 0.55),
        "aire_limpio": (None if s.get("aire_limpio", {}).get("duplas", 0) < 6
                        else bool(s["aire_limpio"]["p_signflip"] < 0.05 and s["aire_limpio"]["auc_media"] > 0.55)),
        "supera_contexto": bool(s["principal_menos_contexto_p"] < 0.05),
    }
    table.round(4).to_csv(OUT / "temporada_duplas.csv", index=False)
    pd.DataFrame(by_race).round(4).to_csv(OUT / "temporada_por_carrera.csv", index=False)
    check.round(4).to_csv(OUT / "temporada_carreras_ya_vistas.csv", index=False)
    profile = traits(scaled_main, main_pairs, style)
    profile.round(4).to_csv(OUT / "temporada_rasgos.csv", index=False)
    (OUT / "temporada_resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    print(table.round(3).to_string(index=False))
    print(pd.DataFrame(by_race).groupby("carrera")["auc"].agg(["mean", "count"]).round(3).to_string())
    print(profile[profile["rasgo"]].round(2).to_string(index=False))


if __name__ == "__main__":
    main()
