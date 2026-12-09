"""Negative control for the pilot, on the same block-bootstrap statistic as the cells.

The sign-flip of one race median cannot reject. The cells that were discussed
use the moving-block interval. This control uses that interval, and a p-value
that inverts it. The 0.10 rate in the pre-registration is unchanged.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional

import numpy as np
import pandas as pd
from scipy.stats import kstest

from .external_api import local_api
from .teammate_contrast import (
    ALPHA,
    SEED,
    block_bootstrap_inference,
    partition_deltas,
    position_is_leader,
)
from .teammate_pilot import load_offline_session
from .teammate_preregistro import CONFIRMATORY_CELLS, NEGATIVE_CONTROL_MAX_RATE, TRAFFIC_GAP_S
from .teammate_zones import RACES

logger = logging.getLogger(__name__)


def _seed(key: str) -> int:
    import hashlib

    digest = hashlib.sha256(key.encode()).digest()
    return int(SEED) + int.from_bytes(digest[:4], "little") % 100_000


def p_decile_rows(p_values: Iterable[float], partition: str) -> list[dict]:
    """Ten bins from 0 to 1. The last bin includes 1."""
    p = np.asarray(list(p_values), dtype=float)
    p = p[np.isfinite(p)]
    edges = np.linspace(0.0, 1.0, 11)
    rows = []
    for index in range(10):
        low, high = float(edges[index]), float(edges[index + 1])
        if index < 9:
            count = int(np.sum((p >= low) & (p < high)))
        else:
            count = int(np.sum((p >= low) & (p <= high)))
        rows.append(
            {
                "particion": partition,
                "decil": index + 1,
                "desde": low,
                "hasta": high,
                "n": count,
                "fraccion": float(count / p.size) if p.size else float("nan"),
            }
        )
    return rows


def uniformity(p_values: Iterable[float]) -> dict:
    p = np.asarray(list(p_values), dtype=float)
    p = p[np.isfinite(p)]
    if p.size == 0:
        return {"n": 0, "ks": float("nan"), "ks_p": float("nan")}
    stat, ks_p = kstest(p, "uniform")
    return {"n": int(p.size), "ks": float(stat), "ks_p": float(ks_p)}


def _leader_keys(cache_dir: Path, repo: Path) -> set[tuple[str, str, int]]:
    keys = set()
    with local_api(repo):
        for label, event, date, rnd, _kind in RACES:
            session = load_offline_session(cache_dir, event, date, rnd)
            laps = session.laps
            for _, lap in laps.iterlaps():
                if position_is_leader(lap.get("Position")):
                    keys.add((label, str(lap["Driver"]), int(lap["LapNumber"])))
    return keys


def _control_frame(out: Path, cache_dir: Path, repo: Path) -> pd.DataFrame:
    features = pd.read_csv(out / "features_zona.csv")
    laps = pd.read_csv(out / "vueltas.csv")
    leaders = _leader_keys(cache_dir, repo)
    laps["lap"] = pd.to_numeric(laps["lap"], errors="coerce").astype(int)
    structural = laps["motivo_estructural"].isna() | (laps["motivo_estructural"].astype(str).str.strip() == "")
    gap = pd.to_numeric(laps["gap_ahead_s"], errors="coerce")
    leader = [
        (str(race), str(driver), int(lap)) in leaders
        for race, driver, lap in zip(laps["race"], laps["driver"], laps["lap"])
    ]
    # Rule A, plus the leader correction. A missing gap on a non-leader stays out.
    clear = gap.ge(TRAFFIC_GAP_S) | pd.Series(leader, index=laps.index)
    kept = laps.loc[structural & clear, ["race", "driver", "lap", "compound", "tyre_life", "stint"]].copy()
    return features.merge(kept, on=["race", "driver", "lap"], how="inner")


def _cells(frame: pd.DataFrame, mode: str, n_boot: int) -> pd.DataFrame:
    rows = []
    grouped = frame.groupby(["race", "driver"], sort=True)
    for (race, driver), driver_laps in grouped:
        for feature, typology in CONFIRMATORY_CELLS:
            piece = driver_laps.loc[driver_laps["typology"].astype(str) == typology, ["lap", feature]]
            if piece.empty or feature not in driver_laps.columns:
                continue
            per_lap = piece.groupby("lap", sort=True)[feature].median()
            work = driver_laps.drop_duplicates("lap").merge(
                per_lap.rename("value"), left_on="lap", right_index=True, how="inner"
            )
            deltas = partition_deltas(work, work["value"], mode=mode)
            if deltas.empty:
                continue
            fitted = block_bootstrap_inference(
                deltas["delta"],
                deltas["stint"],
                n_boot=n_boot,
                seed=_seed(f"{mode}|{race}|{driver}|{typology}|{feature}"),
            )
            if not np.isfinite(fitted["p"]):
                continue
            rows.append(
                {
                    "particion": mode,
                    "race": race,
                    "driver": driver,
                    "feature": feature,
                    "tipologia": typology,
                    "n": fitted["n"],
                    "mediana": fitted["mediana"],
                    "ic_low": fitted["ic_low"],
                    "ic_high": fitted["ic_high"],
                    "p": fitted["p"],
                    "ic_excluye_cero": bool(fitted["ic_excluye_cero"]),
                    "ic_percentil_excluye_cero": bool(fitted.get("ic_percentil_excluye_cero", False)),
                    "p_menor_005": bool(fitted["p"] < ALPHA),
                }
            )
    return pd.DataFrame(rows)


def _summary(frame: pd.DataFrame, partition: str) -> dict:
    """Rates on cells with at least 10 pairs, the same floor as the contrast.

    Fewer pairs than that leave the moving block with nothing to resample.
    The unfiltered rates are kept beside them so the cut is visible.
    """
    from .teammate_preregistro import MIN_MATCHED_LAPS

    work = frame if frame is not None else pd.DataFrame()
    all_p = work["p"].to_numpy(dtype=float) if not work.empty else np.asarray([])
    all_ic = work["ic_excluye_cero"].to_numpy(dtype=bool) if not work.empty else np.asarray([], dtype=bool)
    finite = np.isfinite(all_p)
    kept = work.loc[work["n"] >= MIN_MATCHED_LAPS] if not work.empty and "n" in work.columns else work
    p = kept["p"].to_numpy(dtype=float) if not kept.empty else np.asarray([])
    ic = kept["ic_excluye_cero"].to_numpy(dtype=bool) if not kept.empty else np.asarray([], dtype=bool)
    check = uniformity(p)
    p_rate = float(np.mean(p < ALPHA)) if p.size else float("nan")
    ic_rate = float(np.mean(ic)) if ic.size else float("nan")
    raw_p = float(np.mean(all_p[finite] < ALPHA)) if finite.any() else float("nan")
    raw_ic = float(np.mean(all_ic)) if all_ic.size else float("nan")
    before = np.asarray([], dtype=bool)
    if not kept.empty and "ic_percentil_excluye_cero" in kept.columns:
        before = kept["ic_percentil_excluye_cero"].to_numpy(dtype=bool)
    before_rate = float(np.mean(before)) if before.size else float("nan")
    return {
        "particion": partition,
        "n_celdas": int(check["n"]),
        "n_celdas_sin_piso": int(finite.sum()),
        "fraccion_p_menor_005": p_rate,
        "fraccion_ic_excluye_cero": ic_rate,
        "fraccion_ic_percentil": before_rate,
        "fraccion_p_sin_piso": raw_p,
        "fraccion_ic_sin_piso": raw_ic,
        "ks": check["ks"],
        "ks_p": check["ks_p"],
        "umbral": NEGATIVE_CONTROL_MAX_RATE,
        "piso_pares": MIN_MATCHED_LAPS,
        "p_bajo_umbral": bool(np.isfinite(p_rate) and p_rate <= NEGATIVE_CONTROL_MAX_RATE),
        "ic_bajo_umbral": bool(np.isfinite(ic_rate) and ic_rate <= NEGATIVE_CONTROL_MAX_RATE),
    }


def run_block_control(cache_dir: Path, out: Path, repo: Optional[Path] = None, n_boot: int = 2000) -> pd.DataFrame:
    """Write the block-bootstrap control and the even/odd sensitivity."""
    logging.getLogger("f1_style_clustering").setLevel(logging.WARNING)
    try:
        import fastf1

        fastf1.set_log_level("WARNING")
    except Exception:
        pass
    repo = repo or Path(__file__).resolve().parents[3]
    frame = _control_frame(out, cache_dir, repo)
    print(f"control: {frame.groupby(['race','driver']).ngroups} piloto-carreras", flush=True)
    blocks = _cells(frame, "bloques", n_boot)
    print(f"bloques: {len(blocks)} celdas", flush=True)
    evens = _cells(frame, "pares", n_boot)
    print(f"pares: {len(evens)} celdas", flush=True)
    out.mkdir(parents=True, exist_ok=True)
    blocks.to_csv(out / "control_bloques.csv", index=False)
    evens.to_csv(out / "control_pares_impares.csv", index=False)
    from .teammate_preregistro import MIN_MATCHED_LAPS

    blocks["estimable"] = blocks["n"] >= MIN_MATCHED_LAPS
    evens["estimable"] = evens["n"] >= MIN_MATCHED_LAPS
    deciles = pd.DataFrame(
        p_decile_rows(blocks.loc[blocks["estimable"], "p"], "bloques")
        + p_decile_rows(evens.loc[evens["estimable"], "p"], "pares")
    )
    deciles.to_csv(out / "control_p_deciles.csv", index=False)
    summary = pd.DataFrame([_summary(blocks, "bloques"), _summary(evens, "pares")])
    summary.to_csv(out / "control_p_resumen.csv", index=False)
    # The file the previous round wrote was the sign-flip. This replaces it.
    blocks.to_csv(out / "control_negativo_zonas.csv", index=False)
    return summary
