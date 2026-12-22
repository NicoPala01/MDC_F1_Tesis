"""Contrast inputs that are actually versioned on ``main``.

The lap matrix is not in the tree. This reader uses the continuous-profile
tables and does not touch component medians or the published teammate distance.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Tuple

import pandas as pd

from .teammate_contrast import choose_pairs

MOTIVO_SIN_MATRIZ = "sin_matriz_de_vueltas"
WET = ("INTERMEDIATE", "WET")


def load_published(root: Path) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Team-race pairs and the lap counts that survived the published matrix.

    ``distance``, ``mediana``, ``bajo`` and ``alto`` are dropped on read.
    """
    pairs = pd.read_csv(root / "docs" / "perfil_continuo_2025" / "companeros.csv")
    profiles = pd.read_csv(root / "docs" / "perfil_continuo_2025" / "perfiles.csv")
    pairs = pairs.drop(columns=[c for c in ("distance",) if c in pairs.columns])
    profiles = profiles.drop(columns=[c for c in ("mediana", "bajo", "alto") if c in profiles.columns])
    return pairs, profiles


def parse_compounds(text) -> Dict[str, int]:
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return {}
    out: Dict[str, int] = {}
    for part in str(text).split(";"):
        if not part or ":" not in part:
            continue
        name, count = part.split(":", 1)
        out[name.strip().upper()] = int(count)
    return out


def is_wet_histogram(text) -> bool:
    compounds = parse_compounds(text)
    return any(compounds.get(name, 0) > 0 for name in WET)


def driver_laps(profiles: pd.DataFrame) -> pd.DataFrame:
    """One row per driver and race. ``n`` is repeated on every component."""
    frame = profiles.copy()
    frame["n"] = pd.to_numeric(frame["n"], errors="coerce")
    grouped = (
        frame.sort_values(["carrera", "piloto", "componente"], kind="mergesort")
        .groupby(["carrera", "piloto"], sort=True)
        .agg(n=("n", "max"), compuestos=("compuestos", "first"))
        .reset_index()
    )
    grouped["lluvia"] = grouped["compuestos"].map(is_wet_histogram)
    return grouped


def wet_races(laps: pd.DataFrame) -> set:
    return set(laps.loc[laps["lluvia"], "carrera"].astype(str))


def run_published(root: Path, out: Path) -> Dict[str, pd.DataFrame]:
    pairs, profiles = load_published(root)
    laps = driver_laps(profiles)
    wet = wet_races(laps)
    shared = pairs.rename(columns={"carrera": "race", "TeamName": "team"}).copy()
    shared["driver_a"] = shared["driver_a"].astype(str)
    shared["driver_b"] = shared["driver_b"].astype(str)
    shared["shared_start"] = True
    chosen = choose_pairs(shared)
    calendar = sorted(shared["race"].astype(str).unique())
    carrera_rows = []
    survival_rows = []
    for _, pair in chosen.iterrows():
        if int(pair["rank"]) > 2:
            continue
        rol = "principal" if int(pair["rank"]) == 1 else "segunda"
        theirs = shared.loc[
            (shared["team"] == pair["team"])
            & (shared["driver_a"] == pair["driver_a"])
            & (shared["driver_b"] == pair["driver_b"]),
            "race",
        ].astype(str)
        present = set(theirs)
        for race in calendar:
            if race in wet:
                motivo = "lluvia_o_mixta"
            elif race not in present:
                motivo = "ausente_en_matriz"
            else:
                motivo = MOTIVO_SIN_MATRIZ
            both = laps.loc[
                (laps["carrera"] == race) & (laps["piloto"].isin([pair["driver_a"], pair["driver_b"]]))
            ]
            compounds = []
            for _, driver_row in both.iterrows():
                compounds.append(f"{driver_row['piloto']}={driver_row['compuestos']}")
                survival_rows.append(
                    {
                        "team": pair["team"],
                        "driver_a": pair["driver_a"],
                        "driver_b": pair["driver_b"],
                        "race": race,
                        "rol": rol,
                        "driver": driver_row["piloto"],
                        "n_matriz": int(driver_row["n"]) if pd.notna(driver_row["n"]) else None,
                        "compuestos": driver_row["compuestos"],
                        "fraccion": None,
                        "motivo": "denominador_ausente",
                    }
                )
            carrera_rows.append(
                {
                    "team": pair["team"],
                    "driver_a": pair["driver_a"],
                    "driver_b": pair["driver_b"],
                    "race": race,
                    "rol": rol,
                    "n_comparables": None,
                    "motivo_NA": motivo,
                    "compuesto": ";".join(compounds),
                    "tolerancia_edad": None,
                    "n_zonas_validas": None,
                    "en_matriz": race in present,
                }
            )
    duplas = chosen.copy()
    listed = []
    for _, pair in duplas.iterrows():
        present = set(
            shared.loc[
                (shared["team"] == pair["team"])
                & (shared["driver_a"] == pair["driver_a"])
                & (shared["driver_b"] == pair["driver_b"]),
                "race",
            ].astype(str)
        )
        listed.append(";".join(sorted(present)))
    duplas["carreras"] = listed
    empty_effect = {
        "efecto": None,
        "IC95_boot": "",
        "q_FDR": None,
        "q_BY": None,
        "consistencia_signo": None,
        "motivo": MOTIVO_SIN_MATRIZ,
    }
    temporada = chosen.loc[chosen["rank"] <= 2, ["team", "driver_a", "driver_b", "rank"]].copy()
    for column, value in empty_effect.items():
        temporada[column] = value
    tables = {
        "duplas": duplas,
        "carrera": pd.DataFrame(carrera_rows),
        "supervivencia": pd.DataFrame(survival_rows),
        "temporada": temporada,
        "mde": temporada[["team", "driver_a", "driver_b"]].assign(mde=None, motivo=MOTIVO_SIN_MATRIZ),
        "control_negativo": pd.DataFrame([{"tasa": None, "motivo": "sin_vueltas_para_partir"}]),
    }
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        frame.to_csv(out / f"{name}.csv", index=False)
    inventory = {
        "addendum_commit": _commit(root),
        "fuente": [
            "docs/perfil_continuo_2025/companeros.csv",
            "docs/perfil_continuo_2025/perfiles.csv",
        ],
        "commit_main": "c4f5e1f816b9a0d5b5edf551d750a4a8308948e0",
        "cache": False,
        "lluvia": sorted(wet),
        "n_duplas": int(len(duplas)),
        "efectos": None,
        "mde": None,
        "motivo_efectos": MOTIVO_SIN_MATRIZ,
    }
    (out / "corrida_publicada.json").write_text(
        json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    return tables


def _commit(root: Path) -> str:
    import subprocess

    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", "docs/addendum_companeros_2025.md"],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""
    return out.stdout.strip()


def pair_counts(pairs: pd.DataFrame) -> pd.Series:
    return pairs.groupby(["TeamName", "driver_a", "driver_b"]).size().sort_values(ascending=False)
