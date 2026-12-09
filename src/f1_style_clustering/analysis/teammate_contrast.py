"""Paired teammate contrasts.

Thresholds live in ``teammate_preregistro`` and were committed before the
season run. This module does not download telemetry and does not impute.
"""

from __future__ import annotations

import hashlib
import logging
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

from .teammate_preregistro import (
    ALPHA,
    BLOCK_LENGTH,
    CONFIRMATORY_CELLS,
    EXACT_SIGNFLIP_MAX,
    FEATURE_UNITS,
    LAP_WINDOW,
    MER,
    MIN_MATCHED_LAPS,
    MIN_USEFUL_FRACTION,
    MIN_VALID_RACES,
    MIN_ZONE_SAMPLES,
    MIXED_FORMULA,
    MIXED_OPTIMIZERS,
    N_BOOT,
    N_MONTE_CARLO,
    N_POWER_SIM,
    NEGATIVE_CONTROL_MAX_RATE,
    PACE_LAP_TIME_TOL_S,
    POWER_TARGET,
    PRIMARY_FEATURES,
    Q_THRESHOLD,
    RACES_2025,
    SATURATION_FRACTION,
    SEED,
    SHAPE_FEATURES,
    SIGN_CONSISTENCY_MIN,
    SPEED_TRAP_MAX_KMH,
    SURVIVAL_FRACTION_MAX_DIFF,
    TEAMMATE_GAP_S,
    TRAFFIC_GAP_S,
    TRAFFIC_GAP_SENSITIVITY_S,
    TRIM_FRACTION,
    TYRE_LIFE_TOL,
    TYRE_LIFE_TOL_SENSITIVITY,
    WINDOW_FALLBACK_LAPS,
)

logger = logging.getLogger(__name__)

DRY_COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}
_BIG = 1.0e9
_ZERO = 1.0e-12


class CacheIncomplete(RuntimeError):
    """One or more 2025 races are not in the local cache. Nothing is downloaded."""

    def __init__(self, missing: Sequence[str]):
        self.missing = list(missing)
        joined = ", ".join(self.missing)
        super().__init__(
            "Faltan carreras de 2025 en la caché local. No se descarga telemetría. " + joined
        )


def require_races(found: Iterable[str], expected: Sequence[str] = RACES_2025) -> None:
    """Fail loudly when a pre-registered race is absent."""
    have = {str(name) for name in found}
    missing = [name for name in expected if name not in have]
    if missing:
        raise CacheIncomplete(missing)


def canonical_pair(driver_1: str, driver_2: str) -> Tuple[str, str]:
    a, b = str(driver_1), str(driver_2)
    if a == b:
        raise ValueError(f"un piloto no se empareja consigo mismo: {a}")
    return (a, b) if a < b else (b, a)


def classify_status(status, n_laps: Optional[float] = None) -> str:
    """finish, dsq, dns or dnf. A post-race disqualification stays in the sample."""
    text = "" if status is None or (isinstance(status, float) and not np.isfinite(status)) else str(status).strip()
    if text == "" or text.lower() in {"nan", "none", "nat"}:
        if n_laps is None or (isinstance(n_laps, float) and not np.isfinite(n_laps)) or int(n_laps) <= 0:
            return "dns"
        return "dnf"
    low = text.lower()
    if low in {"dns", "dnf"} and low == "dns":
        return "dns"
    if any(token in low for token in ("did not start", "withdrew", "did not qualify")) or low == "dns":
        return "dns"
    # Ergast marks a classified driver who finished a lap down as "Lapped".
    # That is not a retirement.
    if low == "lapped":
        return "finish"
    if "disqualified" in low or "excluded" in low:
        return "dsq"
    if low == "finished" or (low.startswith("+") and "lap" in low):
        return "finish"
    return "dnf"


def _started(kind: str) -> bool:
    return kind in {"finish", "dnf", "dsq"}


def shared_start_table(entries: pd.DataFrame) -> pd.DataFrame:
    """Races both drivers started for the same team, before any lap filter.

    DNS does not count. DNF does. Cross-team rows are not pairs.
    """
    frame = entries.copy()
    frame["driver"] = frame["driver"].astype(str)
    frame["team"] = frame["team"].astype(str)
    frame["race"] = frame["race"].astype(str)
    n_laps = frame["n_laps"] if "n_laps" in frame.columns else pd.Series(np.nan, index=frame.index)
    frame["kind"] = [classify_status(status, n) for status, n in zip(frame["status"], n_laps)]
    rows: List[dict] = []
    for (race, team), group in frame.groupby(["race", "team"], sort=True):
        drivers = group.drop_duplicates("driver").sort_values("driver")
        codes = drivers["driver"].tolist()
        kinds = dict(zip(drivers["driver"], drivers["kind"]))
        for i, left in enumerate(codes):
            for right in codes[i + 1 :]:
                both_started = _started(kinds[left]) and _started(kinds[right])
                rows.append(
                    {
                        "race": race,
                        "team": team,
                        "driver_a": left,
                        "driver_b": right,
                        "kind_a": kinds[left],
                        "kind_b": kinds[right],
                        "shared_start": bool(both_started),
                    }
                )
    return pd.DataFrame(rows)


def choose_pairs(shared: pd.DataFrame, comparable_laps: Optional[pd.DataFrame] = None) -> pd.DataFrame:
    """One pair per team. Shared starts first, then matched laps, then the name.

    ``comparable_laps`` is only the tie-break. It is not used to drop a pair
    that started more races. Input order does not matter.
    """
    if shared is None or shared.empty:
        return pd.DataFrame(
            columns=["team", "driver_a", "driver_b", "n_shared", "n_comparable_laps", "rank", "elegida", "descartada"]
        )
    starts = shared.loc[shared["shared_start"]].copy()
    counts = (
        starts.groupby(["team", "driver_a", "driver_b"], sort=True)
        .size()
        .rename("n_shared")
        .reset_index()
    )
    if counts.empty:
        return counts.assign(n_comparable_laps=0, rank=pd.Series(dtype=int), elegida=False, descartada=True)
    laps = comparable_laps if comparable_laps is not None else pd.DataFrame()
    if laps is not None and not laps.empty:
        lap_counts = (
            laps.groupby(["team", "driver_a", "driver_b"], sort=True)["n_comparable"]
            .sum()
            .rename("n_comparable_laps")
            .reset_index()
        )
        counts = counts.merge(lap_counts, on=["team", "driver_a", "driver_b"], how="left")
    else:
        counts["n_comparable_laps"] = 0
    counts["n_comparable_laps"] = counts["n_comparable_laps"].fillna(0).astype(int)
    counts = counts.sort_values(
        ["team", "n_shared", "n_comparable_laps", "driver_a", "driver_b"],
        ascending=[True, False, False, True, True],
        kind="mergesort",
    )
    counts["rank"] = counts.groupby("team").cumcount() + 1
    counts["elegida"] = counts["rank"] == 1
    counts["descartada"] = ~counts["elegida"]
    return counts.reset_index(drop=True)


def gap_seconds(distance_m, speed_kmh) -> float:
    """Time gap. Missing inputs stay missing. Nothing is filled in."""
    try:
        distance = float(distance_m)
        speed = float(speed_kmh)
    except (TypeError, ValueError):
        return float("nan")
    if not np.isfinite(distance) or not np.isfinite(speed) or speed <= 0:
        return float("nan")
    return float(distance / (speed / 3.6))


def is_traffic(gap_s, threshold_s: float = TRAFFIC_GAP_S) -> bool:
    """True when a measured gap is strictly inside the threshold.

    A missing gap is not clean air. ``+inf`` is clean air: the car is the
    leader, or nobody ahead has a valid position. Callers treat a missing
    gap as ``sin_gap`` and do not treat infinity as traffic.
    """
    try:
        gap = float(gap_s)
    except (TypeError, ValueError):
        return False
    if not np.isfinite(gap):
        return False
    return bool(gap < float(threshold_s))


def position_is_leader(position) -> bool:
    """True when the lap position is exactly 1."""
    try:
        value = float(position)
    except (TypeError, ValueError):
        return False
    return bool(np.isfinite(value) and int(value) == 1)


def _gap_missing(value) -> bool:
    """Missing measurement. ``+inf`` is a measured clean-air gap, not a hole."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return True
    try:
        gap = float(value)
    except (TypeError, ValueError):
        return True
    if gap == float("inf"):
        return False
    return not np.isfinite(gap)


def _valid_ahead_id(value) -> bool:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return False
    text = str(value).strip()
    return text not in {"", "nan", "None", "NaN", "<NA>"}


def classify_ahead_gap(distance_m, speed_kmh, *, position=None, driver_ahead=None) -> float:
    """Seconds to the car ahead.

    ``+inf`` means clean air. ``nan`` means the gap was not measured.

    A leader (position 1) is clean air even when ``DistanceToDriverAhead``
    is NaN. The same applies when the telemetry channel is present and no
    sample shows a car ahead with a valid identity. An absent channel stays
    missing. This does not move the 1.5 s threshold.
    """
    if distance_m is None:
        return float("nan")
    distance = np.asarray(pd.to_numeric(pd.Series(distance_m), errors="coerce"), dtype=float)
    if distance.size == 0:
        return float("nan")
    if position_is_leader(position):
        return float("inf")
    ahead = None if driver_ahead is None else np.asarray(driver_ahead, dtype=object)
    if ahead is not None and ahead.shape[0] == distance.shape[0]:
        valid = np.array([_valid_ahead_id(item) for item in ahead], dtype=bool)
        if not valid.any():
            return float("inf")
    else:
        valid = np.ones(distance.shape[0], dtype=bool)
    speed = np.asarray(pd.to_numeric(pd.Series(speed_kmh), errors="coerce"), dtype=float)
    if speed.shape[0] != distance.shape[0]:
        return float("nan")
    gaps = np.array(
        [gap_seconds(dist, spd) if flag else float("nan") for dist, spd, flag in zip(distance, speed, valid)],
        dtype=float,
    )
    finite = gaps[np.isfinite(gaps)]
    if finite.size == 0:
        return float("nan")
    return float(finite.min())


def _as_bool(value) -> bool:
    if value is None or (isinstance(value, float) and not np.isfinite(value)):
        return False
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "t", "yes"}
    return bool(value)


def lap_exclusion_reason(
    row: pd.Series,
    *,
    last_lap: int,
    traffic_gap_s: float = TRAFFIC_GAP_S,
    teammate_gap_s: float = TEAMMATE_GAP_S,
    has_accuracy: bool = False,
    has_deleted: bool = False,
    has_ahead: bool = True,
    has_teammate: bool = True,
) -> Optional[str]:
    """First reason a lap is not eligible, or None when it is.

    The order is the loss table's order. One lap counts once.
    """
    status = row.get("track_status")
    if status is None or (isinstance(status, float) and not np.isfinite(status)) or str(status) != "1":
        return "track_status"
    compound = str(row.get("compound") or "").strip().upper()
    if compound not in DRY_COMPOUNDS:
        return "compuesto"
    if _as_bool(row.get("pit")):
        return "boxes"
    lap = int(row["lap"])
    if lap <= 1 or lap >= int(last_lap):
        return "primera_o_ultima"
    if has_deleted and _as_bool(row.get("deleted")):
        return "borrada"
    if has_accuracy and not _as_bool(row.get("accurate")):
        return "no_precisa"
    if has_ahead:
        # A leader, or a lap with nobody ahead, is clean air. Infinity is not
        # a missing measurement. sin_gap stays for a gap that was not observed.
        if position_is_leader(row.get("position")) or _as_bool(row.get("sin_auto_adelante")):
            ahead = float("inf")
        else:
            ahead = row.get("gap_ahead_s")
        if _gap_missing(ahead):
            return "sin_gap"
        if is_traffic(ahead, traffic_gap_s):
            return "trafico"
    if has_teammate:
        mate = row.get("gap_teammate_s")
        try:
            mate_value = float(mate)
        except (TypeError, ValueError):
            mate_value = float("nan")
        # A missing teammate gap is not an invented clear lap and not a drop.
        # Only a measured gap inside the threshold removes the lap.
        if np.isfinite(mate_value) and is_traffic(mate_value, teammate_gap_s):
            return "gap_companero"
    return None


def race_is_mixed(laps: pd.DataFrame) -> bool:
    if laps is None or laps.empty:
        return False
    if "rainfall" in laps.columns:
        rain = laps["rainfall"]
        if rain.notna().any() and bool(rain.map(_as_bool).any()):
            return True
    if "compound" not in laps.columns:
        return False
    compounds = laps["compound"].astype(str).str.strip().str.upper()
    return bool(compounds.isin({"INTERMEDIATE", "WET"}).any())


def match_laps(
    laps: pd.DataFrame,
    *,
    lap_window: int = 2,
    tyre_tol: float = TYRE_LIFE_TOL,
    lap_time_tol: Optional[float] = None,
) -> pd.DataFrame:
    """Minimum-cost pairing. Same compound only. Deterministic given the rows.

    Cost is |Δlap| then |ΔTyreLife| then the lap number. Rows are sorted before
    the matrix is built, so the input order does not matter.
    """
    columns = [
        "lap_a",
        "lap_b",
        "tyre_a",
        "tyre_b",
        "compound",
        "stint_a",
        "stint_b",
        "lap_time_a",
        "lap_time_b",
        "d_tyre_life",
        "lap_mean",
    ]
    empty = pd.DataFrame(columns=columns)
    if laps is None or laps.empty:
        return empty
    work = laps.copy()
    work["driver"] = work["driver"].astype(str)
    drivers = sorted(work["driver"].unique())
    if len(drivers) != 2:
        return empty
    driver_a, driver_b = drivers
    left = work.loc[work["driver"] == driver_a].sort_values(["lap", "tyre_life"], kind="mergesort").reset_index(drop=True)
    right = work.loc[work["driver"] == driver_b].sort_values(["lap", "tyre_life"], kind="mergesort").reset_index(drop=True)
    if left.empty or right.empty:
        return empty
    n, m = len(left), len(right)
    cost = np.full((n, m), _BIG)
    for i, a in left.iterrows():
        for j, b in right.iterrows():
            if str(a["compound"]).upper() != str(b["compound"]).upper():
                continue
            d_lap = abs(int(a["lap"]) - int(b["lap"]))
            d_tyre = abs(float(a["tyre_life"]) - float(b["tyre_life"]))
            if d_lap > int(lap_window) or d_tyre > float(tyre_tol):
                continue
            if lap_time_tol is not None:
                ta, tb = float(a.get("lap_time", np.nan)), float(b.get("lap_time", np.nan))
                if not np.isfinite(ta) or not np.isfinite(tb) or abs(ta - tb) > float(lap_time_tol):
                    continue
            cost[i, j] = d_lap + 0.01 * d_tyre + 1.0e-4 * int(a["lap"])
    if not np.isfinite(cost).any() or np.all(cost >= _BIG):
        return empty
    rows, cols = linear_sum_assignment(cost)
    kept = []
    for i, j in zip(rows, cols):
        if cost[i, j] >= _BIG:
            continue
        a = left.loc[i]
        b = right.loc[j]
        kept.append(
            {
                "lap_a": int(a["lap"]),
                "lap_b": int(b["lap"]),
                "tyre_a": float(a["tyre_life"]),
                "tyre_b": float(b["tyre_life"]),
                "compound": str(a["compound"]).upper(),
                "stint_a": a.get("stint"),
                "stint_b": b.get("stint"),
                "lap_time_a": float(a["lap_time"]) if "lap_time" in a and np.isfinite(float(a["lap_time"])) else np.nan,
                "lap_time_b": float(b["lap_time"]) if "lap_time" in b and np.isfinite(float(b["lap_time"])) else np.nan,
                "d_tyre_life": float(a["tyre_life"]) - float(b["tyre_life"]),
                "lap_mean": 0.5 * (int(a["lap"]) + int(b["lap"])),
            }
        )
    if not kept:
        return empty
    return pd.DataFrame(kept)


def window_means(
    laps: pd.DataFrame,
    feature_frame: pd.DataFrame,
    feature: str,
    *,
    window: int = WINDOW_FALLBACK_LAPS,
    tyre_tol: float = TYRE_LIFE_TOL,
) -> pd.DataFrame:
    """Mean difference by lap window and compound when no lap pair exists.

    Not a forced pairing and not an input to the confirmatory model.
    """
    if laps is None or laps.empty or feature_frame is None or feature_frame.empty:
        return pd.DataFrame(columns=["compound", "window", "delta_mean", "n_a", "n_b"])
    work = laps.copy()
    drivers = sorted(work["driver"].astype(str).unique())
    if len(drivers) != 2 or feature not in feature_frame.columns:
        return pd.DataFrame(columns=["compound", "window", "delta_mean", "n_a", "n_b"])
    feat = feature_frame.copy()
    feat["driver"] = feat["driver"].astype(str)
    rows = []
    work["window"] = (work["lap"].astype(int) // int(window)).astype(int)
    for (compound, bin_id), group in work.groupby(["compound", "window"], sort=True):
        parts = {}
        for driver in drivers:
            sub = group.loc[group["driver"] == driver]
            if sub.empty:
                parts[driver] = None
                continue
            joined = sub.merge(
                feat.loc[feat["driver"] == driver, ["lap", feature]],
                left_on="lap",
                right_on="lap",
                how="inner",
            )
            parts[driver] = joined
        left, right = parts[drivers[0]], parts[drivers[1]]
        if left is None or right is None or left.empty or right.empty:
            continue
        if abs(float(left["tyre_life"].median()) - float(right["tyre_life"].median())) > float(tyre_tol):
            continue
        rows.append(
            {
                "compound": str(compound).upper(),
                "window": int(bin_id),
                "delta_mean": float(left[feature].mean() - right[feature].mean()),
                "n_a": int(len(left)),
                "n_b": int(len(right)),
            }
        )
    return pd.DataFrame(rows)


def survival_fractions(eligible: pd.DataFrame, matched: pd.DataFrame) -> pd.DataFrame:
    """Share of eligible laps that landed in a pair, per driver."""
    drivers = sorted(eligible["driver"].astype(str).unique()) if eligible is not None and not eligible.empty else []
    rows = []
    matched_laps = {drivers[0]: set(), drivers[1]: set()} if len(drivers) == 2 else {}
    if matched is not None and not matched.empty and len(drivers) == 2:
        matched_laps[drivers[0]] = set(matched["lap_a"].astype(int))
        matched_laps[drivers[1]] = set(matched["lap_b"].astype(int))
    for driver in drivers:
        sub = eligible.loc[eligible["driver"].astype(str) == driver]
        laps = set(sub["lap"].astype(int))
        survived = laps & matched_laps.get(driver, set())
        n_el = len(laps)
        n_ok = len(survived)
        survived_rows = sub.loc[sub["lap"].astype(int).isin(survived)]
        rows.append(
            {
                "driver": driver,
                "n_elegibles": n_el,
                "n_sobrevivientes": n_ok,
                "fraccion": float(n_ok / n_el) if n_el else float("nan"),
                "mediana_vuelta": float(survived_rows["lap"].median()) if n_ok else float("nan"),
                "iqr_vuelta": _iqr(survived_rows["lap"]) if n_ok else float("nan"),
                "mediana_tyre": float(survived_rows["tyre_life"].median()) if n_ok else float("nan"),
                "iqr_tyre": _iqr(survived_rows["tyre_life"]) if n_ok else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def _iqr(values) -> float:
    numeric = pd.to_numeric(pd.Series(values), errors="coerce").to_numpy(dtype=float)
    numeric = numeric[np.isfinite(numeric)]
    if numeric.size == 0:
        return float("nan")
    return float(np.quantile(numeric, 0.75) - np.quantile(numeric, 0.25))


def fraction_imbalance(survival: pd.DataFrame, limit: float = SURVIVAL_FRACTION_MAX_DIFF) -> bool:
    if survival is None or len(survival) < 2:
        return False
    fractions = survival["fraccion"].to_numpy(dtype=float)
    if not np.all(np.isfinite(fractions)):
        return False
    return bool(abs(float(fractions[0]) - float(fractions[1])) > float(limit))


def zone_identity(corner_number, apex_distance) -> str:
    """Number plus apex distance, so a repeated FastF1 Number stays two zones."""
    distance = int(round(float(apex_distance)))
    return f"Turn_{int(corner_number)}_{distance}"


def zone_has_samples(n_samples, minimum: int = MIN_ZONE_SAMPLES) -> bool:
    try:
        n = int(n_samples)
    except (TypeError, ValueError):
        return False
    return n >= int(minimum)


def degeneracy(values_a, values_b, diffs) -> dict:
    """Saturated or zero-IQR features do not get a [0, 0] interval.

    They stay in the FDR family with p = 1.
    """
    pooled = np.concatenate(
        [
            pd.to_numeric(pd.Series(values_a), errors="coerce").to_numpy(dtype=float),
            pd.to_numeric(pd.Series(values_b), errors="coerce").to_numpy(dtype=float),
        ]
    )
    pooled = pooled[np.isfinite(pooled)]
    diff = pd.to_numeric(pd.Series(diffs), errors="coerce").to_numpy(dtype=float)
    diff = diff[np.isfinite(diff)]
    n_zero = int(np.sum(np.abs(diff) <= _ZERO)) if diff.size else 0
    iqr = _iqr(pooled) if pooled.size else float("nan")
    saturated = False
    if pooled.size:
        _, counts = np.unique(np.round(pooled, 8), return_counts=True)
        saturated = bool(counts.max() / pooled.size >= SATURATION_FRACTION)
    all_zero = bool(diff.size and n_zero == diff.size)
    mostly_zero = bool(diff.size and (n_zero / diff.size) >= 0.9)
    iqr_zero = bool(np.isfinite(iqr) and iqr <= _ZERO)
    empty = diff.size == 0
    flag = bool(saturated or all_zero or mostly_zero or iqr_zero or empty)
    return {
        "flag_degenerada": flag,
        "n_diff_cero": n_zero,
        "iqr": iqr if np.isfinite(iqr) else float("nan"),
        "vacia": empty,
    }


def bh_qvalues(p_values: Sequence[float]) -> np.ndarray:
    """Benjamini-Hochberg. NaN stays NaN and does not enter the ranking."""
    p = np.asarray(p_values, dtype=float)
    q = np.full(p.shape, np.nan)
    finite = np.isfinite(p)
    if not finite.any():
        return q
    idx = np.flatnonzero(finite)
    ranked = p[idx]
    order = np.argsort(ranked, kind="mergesort")
    m = ranked.size
    raw = ranked[order] * m / np.arange(1, m + 1)
    mono = np.minimum.accumulate(raw[::-1])[::-1]
    mono = np.clip(mono, 0.0, 1.0)
    placed = np.empty(m)
    placed[order] = mono
    q[idx] = placed
    return q


def by_qvalues(p_values: Sequence[float]) -> np.ndarray:
    """Benjamini-Yekutieli. Same ranking as BH, times the harmonic sum."""
    p = np.asarray(p_values, dtype=float)
    q = np.full(p.shape, np.nan)
    finite = np.isfinite(p)
    if not finite.any():
        return q
    idx = np.flatnonzero(finite)
    m = idx.size
    harmonic = float(np.sum(1.0 / np.arange(1, m + 1)))
    ranked = p[idx]
    order = np.argsort(ranked, kind="mergesort")
    raw = ranked[order] * m * harmonic / np.arange(1, m + 1)
    mono = np.minimum.accumulate(raw[::-1])[::-1]
    mono = np.clip(mono, 0.0, 1.0)
    placed = np.empty(m)
    placed[order] = mono
    q[idx] = placed
    return q


def sign_consistency(effects: Sequence[float], weights: Optional[Sequence[float]] = None) -> dict:
    """Unweighted share of races and the share weighted by information.

    A zero effect is in the denominator and supports neither sign. Both shares
    have to clear the pre-registered floor.
    """
    values = np.asarray(effects, dtype=float)
    mask = np.isfinite(values)
    values = values[mask]
    if weights is None:
        w = np.ones(values.shape, dtype=float)
    else:
        w = np.asarray(weights, dtype=float)[mask]
    if values.size == 0 or not np.isfinite(w).any() or float(np.nansum(w)) <= 0:
        return {"sin_ponderar": float("nan"), "ponderada": float("nan"), "consistente": False, "signo": 0}
    signs = np.sign(np.where(np.abs(values) <= _ZERO, 0.0, values))
    total_w = float(np.sum(w))
    pos = float(np.sum(w[signs > 0]))
    neg = float(np.sum(w[signs < 0]))
    weighted = max(pos, neg) / total_w
    unweighted = max(float(np.mean(signs > 0)), float(np.mean(signs < 0)))
    majority = 1 if pos > neg else (-1 if neg > pos else 0)
    if pos == neg:
        majority = 0
    return {
        "sin_ponderar": unweighted,
        "ponderada": weighted,
        "consistente": bool(unweighted >= SIGN_CONSISTENCY_MIN and weighted >= SIGN_CONSISTENCY_MIN and majority != 0),
        "signo": int(majority),
    }


def _weighted_mean(values, weights) -> float:
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    if not ok.any():
        return float("nan")
    return float(np.sum(w[ok] * v[ok]) / np.sum(w[ok]))


def _signflip_stats(values: np.ndarray, weights: np.ndarray, seed: int) -> Tuple[float, np.ndarray]:
    observed = _weighted_mean(values, weights)
    n = int(values.size)
    if n == 0 or not np.isfinite(observed):
        return float("nan"), np.asarray([])
    if np.all(np.abs(values) <= _ZERO):
        return 0.0, np.asarray([0.0])
    if n <= EXACT_SIGNFLIP_MAX:
        signs = np.array(
            [[1.0 if (i >> bit) & 1 else -1.0 for bit in range(n)] for i in range(1 << n)],
            dtype=float,
        )
        stats = (signs * values) @ weights / float(np.sum(weights))
        return observed, stats
    rng = np.random.default_rng(int(seed))
    signs = rng.choice(np.array([-1.0, 1.0]), size=(N_MONTE_CARLO, n))
    stats = (signs * values) @ weights / float(np.sum(weights))
    return observed, stats


def signflip_pvalue(values, weights=None, seed: int = SEED) -> float:
    """Two-sided sign flip. Exact through 16 units, Monte Carlo after that.

    Monte Carlo uses (1 + hits) / (1 + n) so the p-value is never zero.
    The exact fraction already includes the observed pattern.
    """
    v = np.asarray(values, dtype=float)
    if weights is None:
        w = np.ones(v.shape, dtype=float)
    else:
        w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w)
    v, w = v[ok], w[ok]
    if v.size == 0:
        return float("nan")
    if np.all(np.abs(v) <= _ZERO):
        return 1.0
    observed, stats = _signflip_stats(v, w, seed)
    if stats.size == 0 or not np.isfinite(observed):
        return float("nan")
    hits = int(np.sum(np.abs(stats) >= abs(observed) - 1.0e-9))
    if v.size <= EXACT_SIGNFLIP_MAX:
        return float(hits / stats.size)
    return float((1 + hits) / (1 + stats.size))


def stint_signflip_pvalue(deltas, stints, seed: int = SEED) -> float:
    """Flip every paired difference in a stint together. Never lap by lap."""
    d = np.asarray(deltas, dtype=float)
    s = pd.Series(stints).astype(str).to_numpy()
    ok = np.isfinite(d)
    d, s = d[ok], s[ok]
    if d.size == 0:
        return float("nan")
    if np.all(np.abs(d) <= _ZERO):
        return 1.0
    codes, inverse = np.unique(s, return_inverse=True)
    # One contribution per stint: the median of its paired differences.
    stint_stats = np.array([float(np.median(d[inverse == i])) for i in range(codes.size)])
    return signflip_pvalue(stint_stats, seed=seed)


def _block_positions(n: int, block: int, rng: np.random.Generator) -> np.ndarray:
    if n <= 0:
        return np.asarray([], dtype=int)
    block = max(1, min(int(block), n))
    if n == block:
        return np.arange(n)
    n_blocks = int(np.ceil(n / block))
    starts = rng.integers(0, n - block + 1, size=n_blocks)
    return np.concatenate([np.arange(start, start + block) for start in starts])[:n]


def bootstrap_median_ci(
    deltas,
    stints=None,
    *,
    method: str = "block",
    n_boot: int = N_BOOT,
    block: int = BLOCK_LENGTH,
    seed: int = SEED,
) -> Tuple[float, float]:
    """Percentile interval of the median. ``method`` is block, lap or race.

    ``race`` resamples whole stints as if they were races of one observation
    when the caller passes one row per race. The block method resamples
    contiguous laps inside each stint.
    """
    d = np.asarray(deltas, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    if d.size == 0:
        return float("nan"), float("nan")
    if d.size == 1 or n_boot < 1:
        value = float(np.median(d))
        return value, value
    rng = np.random.default_rng(int(seed))
    if method == "lap":
        draws = d[rng.integers(0, d.size, size=(int(n_boot), d.size))]
        medians = np.median(draws, axis=1)
    elif method == "race":
        draws = d[rng.integers(0, d.size, size=(int(n_boot), d.size))]
        medians = np.mean(draws, axis=1)
    else:
        labels = np.asarray(stints)[ok] if stints is not None else np.zeros(d.size)
        labels = pd.Series(labels).astype(str).to_numpy()
        order = list(pd.unique(labels))
        groups = {label: d[labels == label] for label in order}
        # One stint cannot be resampled as a cluster. The interval stays empty
        # rather than a point of width 0.
        if len(groups) < 2:
            return float("nan"), float("nan")
        keys = np.asarray(order)
        medians = np.empty(int(n_boot))
        for b in range(int(n_boot)):
            chosen = rng.choice(keys, size=keys.size, replace=True)
            pieces = []
            for key in chosen:
                group = groups[key]
                if group.size <= block:
                    take = rng.integers(0, group.size, size=group.size)
                else:
                    take = _block_positions(group.size, block, rng)
                pieces.append(group[take])
            medians[b] = float(np.median(np.concatenate(pieces)))
    low, high = np.quantile(medians, [0.025, 0.975])
    if not (high > low):
        return float("nan"), float("nan")
    return float(low), float(high)


def block_bootstrap_inference(
    deltas,
    stints=None,
    *,
    n_boot: int = N_BOOT,
    block: int = BLOCK_LENGTH,
    seed: int = SEED,
) -> dict:
    """Median and a t interval from moving-block draws of length 3.

    The draws are the same moving blocks as ``bootstrap_median_ci``. The
    percentile interval of those draws excludes 0 too often when each stint
    has only a few blocks. The reported interval is ``mediana ± t_{df} · se``,
    with ``se`` the standard deviation of the bootstrap medians and ``df``
    the number of non-overlapping blocks minus one. ``p`` is the two-sided
    t probability on ``|mediana| / se``, so ``p < 0,05`` and exclusion of 0
    are the same event. ``ic_percentil_excluye_cero`` keeps the uncorrected
    percentile check.
    """
    d = np.asarray(deltas, dtype=float)
    ok = np.isfinite(d)
    d = d[ok]
    empty = {
        "n": int(d.size),
        "mediana": float("nan"),
        "ic_low": float("nan"),
        "ic_high": float("nan"),
        "p": float("nan"),
        "ic_excluye_cero": False,
    }
    if d.size == 0:
        return empty
    median = float(np.median(d))
    # A block that swallows the whole sample does not resample. That interval
    # is not a test: p stays missing instead of collapsing to 0.
    if d.size <= int(block) or n_boot < 1:
        return {
            "n": int(d.size),
            "mediana": median,
            "ic_low": float("nan"),
            "ic_high": float("nan"),
            "p": float("nan"),
            "ic_excluye_cero": False,
        }
    rng = np.random.default_rng(int(seed))
    labels = np.asarray(stints)[ok] if stints is not None else np.zeros(d.size)
    labels = pd.Series(labels).astype(str).to_numpy()
    groups = [d[labels == label] for label in pd.unique(labels)]
    medians = np.empty(int(n_boot))
    for draw in range(int(n_boot)):
        pieces = [group[_block_positions(group.size, block, rng)] for group in groups]
        medians[draw] = float(np.median(np.concatenate(pieces)))
    pct_low, pct_high = np.quantile(medians, [0.025, 0.975])
    # The percentile interval is too narrow when a stint holds only a few
    # moving blocks: it excludes 0 far more often than 5% under a null split.
    # The interval used for the control is a t interval on the same draws.
    # Degrees of freedom are the non-overlapping blocks minus one, so a short
    # stint pays for having little information. Block length stays 3.
    se = float(np.std(medians, ddof=1))
    n_blocks = int(sum(max(1, group.size // int(block)) for group in groups))
    df = max(1, n_blocks - 1)
    if not np.isfinite(se) or se <= 0:
        return {
            "n": int(d.size),
            "mediana": median,
            "ic_low": float("nan"),
            "ic_high": float("nan"),
            "p": float("nan"),
            "ic_excluye_cero": False,
            "ic_percentil_excluye_cero": bool(pct_low > 0.0 or pct_high < 0.0),
            "df": df,
        }
    from scipy.stats import t as student_t

    crit = float(student_t.ppf(0.975, df))
    low = float(median - crit * se)
    high = float(median + crit * se)
    p_value = float(2.0 * (1.0 - student_t.cdf(abs(median) / se, df)))
    return {
        "n": int(d.size),
        "mediana": median,
        "ic_low": low,
        "ic_high": high,
        "p": p_value,
        "ic_excluye_cero": bool(low > 0.0 or high < 0.0),
        "ic_percentil_excluye_cero": bool(pct_low > 0.0 or pct_high < 0.0),
        "df": df,
    }


def minimum_signflip_p(n_races: int) -> float:
    """Smallest two-sided exact sign-flip p for ``n`` nonzero race medians.

    The global sign flip matches the absolute value of any nonzero pattern,
    so the floor is ``2 / 2^n``. Enumeration in ``signflip_pvalue`` is exact
    through 16 races. This floor is the mathematical minimum, not a Monte
    Carlo estimate.
    """
    n = int(n_races)
    if n < 1:
        return float("nan")
    return float(2.0 / (2 ** n))


def bh_rank1_threshold(family_size: int, alpha: float = ALPHA) -> float:
    """BH critical value at rank 1. A p larger than this cannot be rejected first."""
    size = int(family_size)
    if size < 1:
        return float("nan")
    return float(alpha) / float(size)


def trim_extreme(deltas, fraction: float = TRIM_FRACTION) -> np.ndarray:
    """Drop the largest absolute fraction. No drop when floor(fraction · n) is 0."""
    d = np.asarray(deltas, dtype=float)
    d = d[np.isfinite(d)]
    k = int(np.floor(float(fraction) * d.size))
    if k <= 0 or d.size - k < 1:
        return d
    order = np.argsort(np.abs(d), kind="mergesort")
    return d[order[:-k]]


def residual_sigma(deltas, races) -> float:
    """SD after subtracting each race's median, so the season effect is not in σ."""
    frame = pd.DataFrame({"delta": pd.to_numeric(pd.Series(deltas), errors="coerce"), "race": pd.Series(races).astype(str)})
    frame = frame.loc[np.isfinite(frame["delta"])]
    if frame.empty:
        return float("nan")
    demeaned = frame["delta"] - frame.groupby("race")["delta"].transform("median")
    values = demeaned.to_numpy(dtype=float)
    values = values[np.isfinite(values)]
    if values.size < 2:
        return float("nan")
    return float(np.std(values, ddof=1))


def _race_median_power(stint_sizes_by_race, delta: float, sigma: float, n_sim: int, seed: int) -> float:
    races = [int(sum(sizes)) for sizes in stint_sizes_by_race]
    if any(n <= 0 for n in races):
        return float("nan")
    rng = np.random.default_rng(int(seed))
    n_races = len(races)
    medians = np.empty((int(n_sim), n_races))
    weights = np.asarray(races, dtype=float)
    for r, n in enumerate(races):
        medians[:, r] = np.median(rng.normal(delta, sigma, size=(int(n_sim), n)), axis=1)
        observed = (medians * weights).sum(axis=1) / weights.sum()
    if n_races <= EXACT_SIGNFLIP_MAX:
        signs = np.array(
            [[1.0 if (i >> bit) & 1 else -1.0 for bit in range(n_races)] for i in range(1 << n_races)],
            dtype=float,
        )
        stats = (medians @ (signs * weights).T) / weights.sum()
        pvals = np.mean(np.abs(stats) >= np.abs(observed)[:, None] - 1.0e-9, axis=1)
    else:
        pvals = np.array([signflip_pvalue(medians[i], weights, seed=seed + i) for i in range(int(n_sim))])
    return float(np.mean(pvals < ALPHA))


def minimum_detectable_effect(
    stint_sizes_by_race: Sequence[Sequence[int]],
    sigma: float,
    mer: float,
    *,
    n_sim: int = N_POWER_SIM,
    seed: int = SEED,
    power_target: float = POWER_TARGET,
) -> dict:
    """Smallest |δ| on a 0.05·σ grid with power at the sign-flip test.

    ``sigma`` is the residual SD. The observed season effect is not an input.
    """
    out = {
        "mde": None,
        "mde_sobre_sd": None,
        "potencia_en_mer": None,
        "sigma": None if sigma is None or not np.isfinite(sigma) else float(sigma),
        "n_carreras": int(len(stint_sizes_by_race)),
    }
    if sigma is None or not np.isfinite(sigma) or sigma <= 0 or len(stint_sizes_by_race) < 2:
        return out
    out["potencia_en_mer"] = _race_median_power(stint_sizes_by_race, float(mer), float(sigma), n_sim, seed)
    for step in range(1, 81):
        ratio = 0.05 * step
        power = _race_median_power(stint_sizes_by_race, ratio * float(sigma), float(sigma), n_sim, seed + step)
        if power >= power_target:
            out["mde"] = float(ratio * float(sigma))
            out["mde_sobre_sd"] = float(ratio)
            return out
    out["mde_sobre_sd"] = None
    return out


def fit_mixed_model(frame: pd.DataFrame, seed: int = SEED) -> dict:
    """Random intercepts for race and race:stint. Fixed pairs, not a population.

    Covariates are centered. Compound uses sum-to-zero coding when both levels
    exist. A failure to converge is reported and is not turned into a p-value.
    """
    import statsmodels.formula.api as smf

    result = {
        "converged": False,
        "intercept": None,
        "warning": [],
        "variance_race": None,
        "variance_stint": None,
        "signo_estable": None,
        "formula": MIXED_FORMULA,
    }
    if frame is None or frame.empty or frame["race"].nunique() < 2 or len(frame) < 8:
        result["warning"].append("pocas_filas")
        return result
    work = frame.copy()
    work["d_tyre_life"] = pd.to_numeric(work["d_tyre_life"], errors="coerce")
    work["lap"] = pd.to_numeric(work["lap"], errors="coerce")
    work["delta"] = pd.to_numeric(work["delta"], errors="coerce")
    work = work.loc[np.isfinite(work["delta"]) & np.isfinite(work["d_tyre_life"]) & np.isfinite(work["lap"])].copy()
    if work["race"].nunique() < 2 or len(work) < 8:
        result["warning"].append("pocas_filas")
        return result
    work["d_tyre_life"] = work["d_tyre_life"] - work["d_tyre_life"].mean()
    work["lap"] = work["lap"] - work["lap"].mean()
    work["stint_key"] = work["race"].astype(str) + ":" + work["stint"].astype(str)
    terms = []
    if float(work["d_tyre_life"].std(ddof=0)) > _ZERO:
        terms.append("d_tyre_life")
    else:
        result["warning"].append("d_tyre_sin_variacion")
    if float(work["lap"].std(ddof=0)) > _ZERO:
        terms.append("lap")
    else:
        result["warning"].append("vuelta_sin_variacion")
    if "compound" in work.columns and work["compound"].nunique() >= 2:
        terms.append("C(compound, Sum)")
    else:
        result["warning"].append("compuesto_unico")
    formula = "delta ~ " + (" + ".join(terms) if terms else "1")
    result["formula"] = formula
    vc = {"stint": "0 + C(stint_key)"} if work["stint_key"].nunique() > work["race"].nunique() else None
    if vc is None:
        result["warning"].append("sin_stint_anidado")

    def _model(with_stint: bool):
        kwargs = {"groups": work["race"], "re_formula": "1"}
        if with_stint and vc is not None:
            kwargs["vc_formula"] = vc
        return smf.mixedlm(formula, work, **kwargs)

    model = _model(True)
    fits = {}
    rng = np.random.default_rng(int(seed))
    for offset, method in enumerate(MIXED_OPTIMIZERS):
        try:
            kwargs = {"method": method, "reml": True, "disp": False}
            if offset == 1 and "lbfgs" in fits and fits["lbfgs"] is not None:
                start = np.asarray(fits["lbfgs"].params, dtype=float)
                kwargs["start_params"] = start + rng.normal(0.0, 0.01, size=start.size)
            fits[method] = model.fit(**kwargs)
        except Exception as exc:  # noqa: BLE001 - a singular fit is reported, then retried without the stint term
            fits[method] = None
            result["warning"].append(f"{method}:{type(exc).__name__}")
    if fits.get("lbfgs") is None and fits.get("powell") is None and vc is not None:
        result["warning"].append("reintento_sin_stint")
        model = _model(False)
        fits = {}
        for offset, method in enumerate(MIXED_OPTIMIZERS):
            try:
                kwargs = {"method": method, "reml": True, "disp": False}
                if offset == 1 and fits.get("lbfgs") is not None:
                    start = np.asarray(fits["lbfgs"].params, dtype=float)
                    kwargs["start_params"] = start + rng.normal(0.0, 0.01, size=start.size)
                fits[method] = model.fit(**kwargs)
            except Exception as exc:  # noqa: BLE001
                fits[method] = None
                result["warning"].append(f"{method}:{type(exc).__name__}")
    primary = fits.get("lbfgs") or fits.get("powell")
    if primary is None:
        result["warning"].append("no_converge")
        return result
    result["converged"] = bool(getattr(primary, "converged", False))
    if not result["converged"]:
        result["warning"].append("no_converge")
    intercept = float(primary.fe_params.get("Intercept", np.nan))
    result["intercept"] = intercept if np.isfinite(intercept) else None
    race_var = float(np.asarray(primary.cov_re).ravel()[0]) if primary.cov_re is not None else float("nan")
    vcomp = np.asarray(getattr(primary, "vcomp", []), dtype=float).ravel()
    stint_var = float(vcomp[0]) if vcomp.size else float("nan")
    result["variance_race"] = race_var if np.isfinite(race_var) else None
    result["variance_stint"] = stint_var if np.isfinite(stint_var) else None
    if (np.isfinite(race_var) and race_var < 1.0e-8) or (np.isfinite(stint_var) and stint_var < 1.0e-8):
        result["warning"].append("varianza_aleatoria_0")
        logger.warning("varianza aleatoria en 0")
    other = fits.get("powell") if primary is fits.get("lbfgs") else fits.get("lbfgs")
    if other is not None and np.isfinite(intercept):
        other_intercept = float(other.fe_params.get("Intercept", np.nan))
        if np.isfinite(other_intercept):
            result["signo_estable"] = bool(np.sign(intercept) == np.sign(other_intercept) or abs(intercept) <= _ZERO)
        else:
            result["signo_estable"] = False
            result["warning"].append("optimizador_inestable")
    else:
        result["signo_estable"] = False
        result["warning"].append("sin_segundo_optimizador")
    return result


def fewest_races_pair(pair_races: pd.DataFrame) -> Optional[Tuple[str, str, str]]:
    """Pair with the fewest valid races. Lexicographically last pair breaks a tie."""
    if pair_races is None or pair_races.empty:
        return None
    ordered = pair_races.sort_values(
        ["n_carreras", "team", "driver_a", "driver_b"],
        ascending=[True, False, False, False],
        kind="mergesort",
    )
    row = ordered.iloc[0]
    return str(row["team"]), str(row["driver_a"]), str(row["driver_b"])


def even_odd_deltas(driver_laps: pd.DataFrame, values: pd.Series) -> pd.DataFrame:
    """Pair a driver's even laps with the next odd lap. A negative control."""
    work = driver_laps.copy()
    work["value"] = pd.to_numeric(values, errors="coerce").to_numpy()
    work["lap"] = work["lap"].astype(int)
    rows = []
    for race, group in work.groupby("race", sort=True):
        group = group.sort_values("lap", kind="mergesort")
        odds = group.loc[group["lap"] % 2 == 1]
        evens = group.loc[group["lap"] % 2 == 0]
        for _, even in evens.iterrows():
            candidates = odds.loc[(odds["lap"] - even["lap"]).abs() <= 2]
            candidates = candidates.loc[candidates["compound"].astype(str) == str(even["compound"])]
            candidates = candidates.loc[(candidates["tyre_life"] - even["tyre_life"]).abs() <= TYRE_LIFE_TOL]
            if candidates.empty:
                continue
            odd = candidates.sort_values("lap", kind="mergesort").iloc[0]
            if not np.isfinite(even["value"]) or not np.isfinite(odd["value"]):
                continue
            rows.append(
                {
                    "race": race,
                    "delta": float(even["value"]) - float(odd["value"]),
                    "stint": even.get("stint"),
                }
            )
    return pd.DataFrame(rows)


def partition_side(lap: int, mode: str = "bloques", width: int = BLOCK_LENGTH) -> str:
    """``A`` or ``B``. Blocks of ``width`` laps alternate. Even laps are the sensitivity."""
    number = int(lap)
    if mode == "pares":
        return "A" if number % 2 == 0 else "B"
    if ((number - 1) // int(width)) % 2 == 0:
        return "A"
    return "B"


def partition_deltas(driver_laps: pd.DataFrame, values: pd.Series, mode: str = "bloques") -> pd.DataFrame:
    """False-teammate deltas. The lap stays inside the same ±2 window as the contrast.

    ``bloques`` is laps 1–3 against 4–6, then 7–9 against 10–12. ``pares`` is
    the even-against-odd sensitivity. ``d_lap`` is stored and is not a second
    adjustment: the cell statistic is still the median of the paired deltas.
    """
    work = driver_laps.copy()
    work["value"] = pd.to_numeric(values, errors="coerce").to_numpy()
    work["lap"] = work["lap"].astype(int)
    work["side"] = [partition_side(lap, mode=mode) for lap in work["lap"]]
    rows = []
    for race, group in work.groupby("race", sort=True):
        group = group.sort_values(["lap", "tyre_life"], kind="mergesort")
        left = group.loc[group["side"] == "A"]
        right = group.loc[group["side"] == "B"]
        if left.empty or right.empty:
            continue
        for _, even in left.iterrows():
            candidates = right.loc[(right["lap"] - even["lap"]).abs() <= LAP_WINDOW]
            candidates = candidates.loc[candidates["compound"].astype(str) == str(even["compound"])]
            candidates = candidates.loc[(candidates["tyre_life"] - even["tyre_life"]).abs() <= TYRE_LIFE_TOL]
            if candidates.empty:
                continue
            odd = candidates.assign(_d=(candidates["lap"] - even["lap"]).abs()).sort_values(
                ["_d", "lap"], kind="mergesort"
            ).iloc[0]
            if not np.isfinite(even["value"]) or not np.isfinite(odd["value"]):
                continue
            rows.append(
                {
                    "race": race,
                    "delta": float(even["value"]) - float(odd["value"]),
                    "stint": even.get("stint"),
                    "lap_a": int(even["lap"]),
                    "lap_b": int(odd["lap"]),
                    "d_lap": int(even["lap"]) - int(odd["lap"]),
                }
            )
    return pd.DataFrame(rows)


def negative_control_rate(deltas_by_cell: Dict[str, pd.DataFrame], seed: int = SEED) -> dict:
    """Share of cells with p < alpha. Above the floor, confirmatory claims stay unread.

    A sign-flip whose smallest possible p is already above alpha cannot alarm.
    That control is not evidence, so ``interpretar`` stays false.
    """
    pvals = []
    n_races = 0
    for name, frame in sorted(deltas_by_cell.items()):
        if frame is None or frame.empty:
            continue
        race = frame.groupby("race")["delta"].median()
        n_races = max(n_races, int(race.size))
        pvals.append(signflip_pvalue(race.to_numpy(), seed=seed))
    pvals = np.asarray(pvals, dtype=float)
    pvals = pvals[np.isfinite(pvals)]
    rate = float(np.mean(pvals < ALPHA)) if pvals.size else float("nan")
    floor = minimum_signflip_p(n_races) if n_races else float("nan")
    powerless = bool(np.isfinite(floor) and floor > ALPHA)
    return {
        "n_celdas": int(pvals.size),
        "tasa": rate,
        "interpretar": bool((not powerless) and np.isfinite(rate) and rate <= NEGATIVE_CONTROL_MAX_RATE),
        "motivo": "sin_potencia" if powerless else "",
        "p_minimo": floor,
    }


def subsample_sign(reference_delta: float, subsampled_delta: float) -> bool:
    """True when halving the sample rate does not flip a non-zero paired difference."""
    if not np.isfinite(reference_delta) or not np.isfinite(subsampled_delta):
        return False
    if abs(reference_delta) <= _ZERO or abs(subsampled_delta) <= _ZERO:
        return abs(reference_delta) <= _ZERO and abs(subsampled_delta) <= _ZERO
    return bool(np.sign(reference_delta) == np.sign(subsampled_delta))


def interval_excludes_zero(text) -> bool:
    """True when a stored ``low;high`` interval lies entirely above or below 0."""
    if not isinstance(text, str) or ";" not in text:
        return False
    left, right = text.split(";", 1)
    try:
        low = float(left)
        high = float(right)
    except ValueError:
        return False
    if not np.isfinite(low) or not np.isfinite(high):
        return False
    return bool(low > 0.0 or high < 0.0)


def format_interval(low: float, high: float, degenerate: bool) -> str:
    if degenerate or not np.isfinite(low) or not np.isfinite(high):
        return ""
    return f"{low:.6g};{high:.6g}"


def frame_hash(frames: Dict[str, pd.DataFrame]) -> str:
    digest = hashlib.sha256()
    for name in sorted(frames):
        frame = frames[name]
        payload = frame.to_csv(index=False) if frame is not None else ""
        digest.update(name.encode())
        digest.update(payload.encode())
    return digest.hexdigest()


def _normalize_ahead_gaps(laps: pd.DataFrame) -> pd.DataFrame:
    """One rule for a missing gap, shared by the pilot count and ``analyze_season``.

    Position 1 is clean air. A driver with no finite gap on any lap of the
    race is clean air too: that is a car with nobody ahead, not a missing
    channel on a single lap. Any other missing gap stays missing.
    """
    if laps is None or laps.empty or "gap_ahead_s" not in laps.columns:
        return laps
    out = laps.copy()
    out["gap_ahead_s"] = pd.to_numeric(out["gap_ahead_s"], errors="coerce")
    if "position" in out.columns:
        leaders = out["position"].map(position_is_leader)
        out.loc[leaders, "gap_ahead_s"] = np.inf
    if "sin_auto_adelante" in out.columns:
        flagged = out["sin_auto_adelante"].map(_as_bool)
        out.loc[flagged, "gap_ahead_s"] = np.inf
    if "race" in out.columns and "driver" in out.columns:
        for _, idx in out.groupby(["race", "driver"], sort=False).groups.items():
            if not np.isfinite(out.loc[idx, "gap_ahead_s"]).any():
                out.loc[idx, "gap_ahead_s"] = np.inf
    return out


def _eligible_laps(
    laps: pd.DataFrame, traffic_gap_s: float, apply_gaps: bool = True
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Return eligible laps and a loss table. One reason per excluded lap.

    ``apply_gaps=False`` stops after the structural rules. The pre-registration
    calls a lap useful when it is green, dry, out of the pits and not the
    first or last, before the traffic cut.
    """
    laps = _normalize_ahead_gaps(laps)
    losses = []
    kept = []
    has_accuracy = "accurate" in laps.columns
    has_deleted = "deleted" in laps.columns
    has_ahead = apply_gaps and "gap_ahead_s" in laps.columns
    has_teammate = apply_gaps and "gap_teammate_s" in laps.columns and bool(
        np.isfinite(pd.to_numeric(laps["gap_teammate_s"], errors="coerce")).any()
    )
    for race, group in laps.groupby("race", sort=True):
        last = int(group["lap"].max())
        for _, row in group.iterrows():
            reason = lap_exclusion_reason(
                row,
                last_lap=last,
                traffic_gap_s=traffic_gap_s,
                has_accuracy=has_accuracy,
                has_deleted=has_deleted,
                has_ahead=has_ahead,
                has_teammate=has_teammate,
            )
            if reason is None:
                kept.append(row)
            else:
                losses.append({"race": race, "driver": row["driver"], "lap": int(row["lap"]), "motivo": reason})
                logger.info("vuelta excluida %s %s L%s %s", race, row["driver"], int(row["lap"]), reason)
    eligible = pd.DataFrame(kept) if kept else laps.iloc[0:0].copy()
    lost = pd.DataFrame(losses)
    return eligible, lost


def _pair_zone_deltas(matched: pd.DataFrame, zones: pd.DataFrame, driver_a: str, driver_b: str) -> pd.DataFrame:
    if matched.empty or zones is None or zones.empty:
        return pd.DataFrame()
    features = [c for c in list(PRIMARY_FEATURES) + ["apex_speed_rel", "full_throttle_frac"] if c in zones.columns]
    left = zones.loc[zones["driver"].astype(str) == driver_a]
    right = zones.loc[zones["driver"].astype(str) == driver_b]
    rows = []
    for _, pair in matched.iterrows():
        a = left.loc[left["lap"].astype(int) == int(pair["lap_a"])]
        b = right.loc[right["lap"].astype(int) == int(pair["lap_b"])]
        common = sorted(set(a["zone"]).intersection(set(b["zone"])))
        for zone in common:
            za = a.loc[a["zone"] == zone].iloc[0]
            zb = b.loc[b["zone"] == zone].iloc[0]
            if not zone_has_samples(za.get("n_samples")) or not zone_has_samples(zb.get("n_samples")):
                continue
            typology = str(za.get("typology") or "")
            if typology != str(zb.get("typology") or ""):
                continue
            for feature in features:
                va, vb = float(za[feature]), float(zb[feature])
                if not np.isfinite(va) or not np.isfinite(vb):
                    continue
                rows.append(
                    {
                        "lap_a": int(pair["lap_a"]),
                        "lap_b": int(pair["lap_b"]),
                        "compound": pair["compound"],
                        "stint": pair["stint_a"],
                        "d_tyre_life": float(pair["d_tyre_life"]),
                        "lap_mean": float(pair["lap_mean"]),
                        "zone": zone,
                        "typology": typology,
                        "feature": feature,
                        "value_a": va,
                        "value_b": vb,
                        "delta": va - vb,
                        "drs": bool(za["drs"]) if "drs" in za.index and not pd.isna(za["drs"]) else False,
                    }
                )
    return pd.DataFrame(rows)


def _cell_summary(deltas: pd.DataFrame, n_boot: int, seed: int, degenerate_as_null: bool = True) -> dict:
    diff = deltas["delta"].to_numpy(dtype=float)
    flag = degeneracy(deltas["value_a"], deltas["value_b"], diff)
    median = float(np.median(diff)) if diff.size else float("nan")
    if flag["flag_degenerada"] and degenerate_as_null:
        return {
            **flag,
            "diff_mediana": median if diff.size else float("nan"),
            "p_perm": 1.0,
            "ic_block": ("", ""),
            "ic_lap": ("", ""),
            "ic_race": ("", ""),
        }
    low_b, high_b = bootstrap_median_ci(diff, deltas["stint"], method="block", n_boot=n_boot, seed=seed)
    low_l, high_l = bootstrap_median_ci(diff, method="lap", n_boot=n_boot, seed=seed)
    low_r, high_r = bootstrap_median_ci(diff, method="race", n_boot=n_boot, seed=seed)
    return {
        **flag,
        "diff_mediana": median,
        "p_perm": stint_signflip_pvalue(diff, deltas["stint"], seed=seed),
        "ic_block": (low_b, high_b),
        "ic_lap": (low_l, high_l),
        "ic_race": (low_r, high_r),
    }


def _season_from_typology(typology_rows: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """Race medians, sign flip, block interval of the weighted mean, MDE inputs."""
    if typology_rows is None or typology_rows.empty:
        return {}
    race_rows = []
    for race, group in typology_rows.groupby("race", sort=True):
        race_rows.append(
            {
                "race": race,
                "median": float(np.median(group["delta"])),
                "n": int(len(group)),
                "stint_sizes": group.groupby("stint").size().tolist(),
            }
        )
    races = pd.DataFrame(race_rows)
    sigma = residual_sigma(typology_rows["delta"], typology_rows["race"])
    consistency = sign_consistency(races["median"], races["n"])
    effect = _weighted_mean(races["median"], races["n"])
    p = signflip_pvalue(races["median"], races["n"], seed=seed)
    # Block interval of the season weighted mean: resample inside every race's stints.
    rng = np.random.default_rng(seed)
    boots = np.empty(int(n_boot))
    for b in range(int(n_boot)):
        pieces = []
        weights = []
        for _, group in typology_rows.groupby("race", sort=True):
            labels = group["stint"].astype(str).to_numpy()
            values = group["delta"].to_numpy(dtype=float)
            taken = []
            for label in pd.unique(labels):
                chunk = values[labels == label]
                taken.append(chunk[_block_positions(chunk.size, BLOCK_LENGTH, rng)])
            sample = np.concatenate(taken) if taken else np.asarray([])
            if sample.size:
                pieces.append(float(np.median(sample)))
                weights.append(float(sample.size))
        boots[b] = _weighted_mean(pieces, weights)
    low, high = (np.quantile(boots, [0.025, 0.975]) if np.isfinite(boots).any() else (np.nan, np.nan))
    lap_low, lap_high = bootstrap_median_ci(typology_rows["delta"], method="lap", n_boot=n_boot, seed=seed)
    race_low, race_high = bootstrap_median_ci(races["median"], method="race", n_boot=n_boot, seed=seed)
    return {
        "efecto": effect,
        "n_carreras": int(len(races)),
        "p": p,
        "consistencia": consistency,
        "sigma": sigma,
        "stints": races["stint_sizes"].tolist(),
        "ic_block": (float(low), float(high)),
        "ic_lap": (lap_low, lap_high),
        "ic_carrera": (race_low, race_high),
        "race_medians": races,
        "flag_degenerada": bool(np.all(np.abs(races["median"]) <= _ZERO)),
    }


def analyze_season(
    entries: pd.DataFrame,
    laps: pd.DataFrame,
    zones: pd.DataFrame,
    *,
    n_boot: int = N_BOOT,
    n_power: int = N_POWER_SIM,
    seed: int = SEED,
    fit_mixed: bool = False,
    traffic_gap_s: float = TRAFFIC_GAP_S,
    tyre_tol: float = TYRE_LIFE_TOL,
    min_valid_races: int = MIN_VALID_RACES,
    degenerate_as_null: bool = True,
) -> Dict[str, pd.DataFrame]:
    """Full contrast. MDE is computed from residual SD before the effect table is read out.

    ``fit_mixed`` is off in unit tests that only need the tables. The season
    script turns it on.
    """
    shared = shared_start_table(entries)
    # Comparable-lap tie break needs every candidate matched first. Shared-start
    # counts above do not use these laps.
    eligible, losses = _eligible_laps(laps, traffic_gap_s)
    # Useful laps, for the 50% gate and the survival share, ignore the gap.
    structural, _ = _eligible_laps(laps, traffic_gap_s, apply_gaps=False)
    comparable_rows = []
    matched_by_key = {}
    candidate_keys = shared.loc[shared["shared_start"], ["team", "driver_a", "driver_b", "race"]].drop_duplicates()
    for _, key in candidate_keys.iterrows():
        race_laps = eligible.loc[
            (eligible["race"].astype(str) == key["race"])
            & (eligible["driver"].astype(str).isin([key["driver_a"], key["driver_b"]]))
        ]
        matched = match_laps(race_laps, tyre_tol=tyre_tol)
        matched_by_key[(key["team"], key["driver_a"], key["driver_b"], key["race"])] = matched
        comparable_rows.append(
            {
                "team": key["team"],
                "driver_a": key["driver_a"],
                "driver_b": key["driver_b"],
                "n_comparable": int(len(matched)),
            }
        )
    chosen = choose_pairs(shared, pd.DataFrame(comparable_rows))
    # Effects only for the chosen pair and, separately, the second pair.
    carrera_rows = []
    zona_rows = []
    temporada_pieces = []
    supervivencia_rows = []
    mde_rows = []
    sensibilidad_rows = []
    control_cells = {}
    stored_cells = {}

    def _consume(pair_row, rol: str):
        team, driver_a, driver_b = pair_row["team"], pair_row["driver_a"], pair_row["driver_b"]
        races = shared.loc[
            (shared["team"] == team) & (shared["driver_a"] == driver_a) & (shared["driver_b"] == driver_b)
        ]
        typology_store = []
        for _, race_row in races.iterrows():
            race = race_row["race"]
            if not bool(race_row["shared_start"]):
                motivo = "dns" if race_row["kind_a"] == "dns" or race_row["kind_b"] == "dns" else "no_largaron"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
                carrera_rows.append(
                    {
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "rol": rol,
                        "n_comparables": 0,
                        "motivo_NA": motivo,
                        "compuesto": "",
                        "tolerancia_edad": int(tyre_tol),
                        "n_zonas_validas": 0,
                    }
                )
                continue
            race_laps_all = laps.loc[
                (laps["race"].astype(str) == race) & (laps["driver"].astype(str).isin([driver_a, driver_b]))
            ]
            motivo = ""
            if race_row["kind_a"] == "dnf" or race_row["kind_b"] == "dnf":
                motivo = "dnf"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            elif race_is_mixed(laps.loc[laps["race"].astype(str) == race]):
                motivo = "lluvia_o_mixta"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            elif "gap_ahead_s" not in laps.columns or not np.isfinite(
                pd.to_numeric(race_laps_all["gap_ahead_s"], errors="coerce")
            ).any():
                motivo = "sin_gap"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            matched = matched_by_key.get((team, driver_a, driver_b, race), pd.DataFrame())
            race_eligible = eligible.loc[
                (eligible["race"].astype(str) == race) & (eligible["driver"].astype(str).isin([driver_a, driver_b]))
            ]
            race_structural = structural.loc[
                (structural["race"].astype(str) == race)
                & (structural["driver"].astype(str).isin([driver_a, driver_b]))
            ]
            survival = survival_fractions(race_structural, matched if motivo == "" else pd.DataFrame())
            for _, srow in survival.iterrows():
                registradas = race_laps_all.loc[race_laps_all["driver"].astype(str) == srow["driver"]]
                supervivencia_rows.append(
                    {
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "driver": srow["driver"],
                        "rol": rol,
                        "n_registradas": int(len(registradas)),
                        "n_elegibles": int(srow["n_elegibles"]),
                        "n_sobrevivientes": int(srow["n_sobrevivientes"]),
                        "fraccion": srow["fraccion"],
                        "mediana_vuelta": srow["mediana_vuelta"],
                        "iqr_vuelta": srow["iqr_vuelta"],
                        "mediana_tyre": srow["mediana_tyre"],
                        "iqr_tyre": srow["iqr_tyre"],
                    }
                )
            n_registradas = len(race_laps_all)
            # Útil is green, dry, no pit, not first or last. Traffic is a later cut.
            n_utiles = len(race_structural)
            if motivo == "" and n_registradas and (n_utiles / n_registradas) < MIN_USEFUL_FRACTION:
                motivo = "pocas_vueltas_carrera"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            if motivo == "" and fraction_imbalance(survival):
                motivo = "fraccion_desigual"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            if motivo == "" and (matched is None or len(matched) < MIN_MATCHED_LAPS):
                motivo = "pocas_vueltas" if matched is not None and len(matched) else "sin_pares"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            speed_gap = _speed_trap_gap(race_eligible)
            if motivo == "" and speed_gap is not None and abs(speed_gap) > SPEED_TRAP_MAX_KMH:
                motivo = "brecha_punta"
                logger.info("motivo_NA %s %s %s", team, race, motivo)
            compounds = sorted(matched["compound"].unique()) if matched is not None and not matched.empty else []
            zone_deltas = (
                _pair_zone_deltas(matched, zones.loc[zones["race"].astype(str) == race], driver_a, driver_b)
                if motivo == ""
                else pd.DataFrame()
            )
            n_zonas = int(zone_deltas["zone"].nunique()) if not zone_deltas.empty else 0
            carrera_rows.append(
                {
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "race": race,
                    "rol": rol,
                    "n_comparables": int(len(matched)) if matched is not None else 0,
                    "motivo_NA": motivo,
                    "compuesto": "+".join(compounds),
                    "tolerancia_edad": int(tyre_tol),
                    "n_zonas_validas": n_zonas,
                }
            )
            if motivo != "" or zone_deltas.empty:
                continue
            if "speed_trap" in race_eligible.columns and speed_gap is not None:
                sensibilidad_rows.append(
                    {
                        "rol": rol,
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "tipo": "brecha_punta",
                        "valor": speed_gap,
                    }
                )
            if rol == "principal":
                traffic_signs = traffic_threshold_signs(
                    race_laps_all,
                    zones.loc[zones["race"].astype(str) == race],
                    driver_a,
                    driver_b,
                    "trail_brake_frac",
                    "slow",
                )
                for threshold, sign in traffic_signs.items():
                    sensibilidad_rows.append(
                        {
                            "rol": rol,
                            "team": team,
                            "driver_a": driver_a,
                            "driver_b": driver_b,
                            "race": race,
                            "tipo": f"trafico_{int(threshold)}s" if float(threshold).is_integer() else f"trafico_{threshold}s",
                            "valor": sign,
                        }
                    )
                tyre_signs = tyre_tolerance_signs(
                    race_eligible,
                    zones.loc[zones["race"].astype(str) == race],
                    driver_a,
                    driver_b,
                    "trail_brake_frac",
                    "slow",
                )
                sensibilidad_rows.append(
                    {
                        "rol": rol,
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "tipo": "tolerancia_edad",
                        "valor": tyre_signs["estable"],
                    }
                )
                trimmed = trim_extreme(zone_deltas["delta"].to_numpy(dtype=float))
                sensibilidad_rows.append(
                    {
                        "rol": rol,
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "tipo": "recorte_1pct",
                        "valor": int(len(trimmed)),
                    }
                )
            for (zone, feature), group in zone_deltas.groupby(["zone", "feature"], sort=True):
                summary = _cell_summary(
                    group, n_boot=n_boot, seed=seed, degenerate_as_null=degenerate_as_null
                )
                zona_rows.append(
                    {
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "rol": rol,
                        "zone": zone,
                        "tipologia": group["typology"].iloc[0],
                        "feature": feature,
                        "diff_mediana": summary["diff_mediana"],
                        "IC95_boot": format_interval(*summary["ic_block"], summary["flag_degenerada"] and degenerate_as_null),
                        "ic95_vuelta": format_interval(*summary["ic_lap"], summary["flag_degenerada"] and degenerate_as_null),
                        "ic95_carrera": format_interval(*summary["ic_race"], summary["flag_degenerada"] and degenerate_as_null),
                        "p_perm": summary["p_perm"],
                        "flag_degenerada": bool(summary["flag_degenerada"]),
                        "n_diff_cero": int(summary["n_diff_cero"]),
                    }
                )
            collapsed = (
                zone_deltas.groupby(
                    ["lap_a", "typology", "feature", "compound", "stint", "d_tyre_life", "lap_mean"],
                    sort=True,
                )
                .agg(delta=("delta", "median"), value_a=("value_a", "median"), value_b=("value_b", "median"))
                .reset_index()
            )
            collapsed["race"] = race
            typology_store.append(collapsed)
            if rol == "principal":
                # Even against odd laps of the same driver, on the zone features.
                # That is the pre-registered negative control, not the teammate delta.
                for driver in (driver_a, driver_b):
                    driver_zones = zones.loc[
                        (zones["race"].astype(str) == race) & (zones["driver"].astype(str) == driver)
                    ]
                    driver_laps = eligible.loc[
                        (eligible["race"].astype(str) == race) & (eligible["driver"].astype(str) == driver)
                    ]
                    if driver_zones.empty or driver_laps.empty:
                        continue
                    for feature, typology_name in CONFIRMATORY_CELLS:
                        if feature not in driver_zones.columns:
                            continue
                        piece = driver_zones.loc[
                            driver_zones["typology"].astype(str) == typology_name, ["lap", feature]
                        ]
                        if piece.empty:
                            continue
                        per_lap = piece.groupby("lap", sort=True)[feature].median()
                        work = driver_laps.merge(
                            per_lap.rename("value"), left_on="lap", right_index=True, how="inner"
                        )
                        if work.empty:
                            continue
                        deltas = even_odd_deltas(work, work["value"])
                        if deltas.empty:
                            continue
                        key = f"{driver}|{typology_name}|{feature}"
                        control_cells.setdefault(key, []).append(deltas[["race", "delta", "stint"]])
        if not typology_store:
            return
        typology = pd.concat(typology_store, ignore_index=True)
        # Residual SD and MDE before the confirmatory table is assembled.
        for feature, typology_name in CONFIRMATORY_CELLS:
            cell = typology.loc[(typology["feature"] == feature) & (typology["typology"] == typology_name)]
            if cell.empty:
                continue
            sigma = residual_sigma(cell["delta"], cell["race"])
            stints = [group.groupby("stint").size().tolist() for _, group in cell.groupby("race", sort=True)]
            mde = minimum_detectable_effect(stints, sigma, MER[feature], n_sim=n_power, seed=seed)
            mde_rows.append(
                {
                    "rol": rol,
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "feature": feature,
                    "tipologia": typology_name,
                    "unidad": FEATURE_UNITS[feature],
                    **mde,
                }
            )
            season = _season_from_typology(cell, n_boot=n_boot, seed=seed)
            if not season:
                continue
            cell_key = (rol, team, driver_a, driver_b, feature, typology_name)
            stored_cells[cell_key] = cell
            temporada_pieces.append(
                {
                    "rol": rol,
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "feature": feature,
                    "tipologia": typology_name,
                    "n_carreras": season["n_carreras"],
                    "efecto": season["efecto"],
                    "efecto_sd": (season["efecto"] / season["sigma"]) if season["sigma"] and np.isfinite(season["sigma"]) and season["sigma"] > 0 else float("nan"),
                    "p_signflip": 1.0 if season["flag_degenerada"] and degenerate_as_null else season["p"],
                    "consistencia_signo": season["consistencia"]["sin_ponderar"],
                    "consistencia_ponderada": season["consistencia"]["ponderada"],
                    "consistente": season["consistencia"]["consistente"],
                    "IC95_boot": format_interval(*season["ic_block"], season["flag_degenerada"] and degenerate_as_null),
                    "ic95_vuelta": format_interval(*season["ic_lap"], season["flag_degenerada"] and degenerate_as_null),
                    "ic95_carrera": format_interval(*season["ic_carrera"], season["flag_degenerada"] and degenerate_as_null),
                    "mer": MER[feature],
                    "supera_mer": bool(np.isfinite(season["efecto"]) and abs(season["efecto"]) >= MER[feature]),
                    "flag_degenerada": bool(season["flag_degenerada"]),
                    "forma": feature in SHAPE_FEATURES,
                }
            )

    if not chosen.empty:
        for _, pair_row in chosen.iterrows():
            if pair_row["rank"] == 1:
                _consume(pair_row, "principal")
            elif pair_row["rank"] == 2:
                _consume(pair_row, "segunda")

    temporada = pd.DataFrame(temporada_pieces)
    if not temporada.empty:
        for (rol, team, driver_a, driver_b), group in temporada.groupby(["rol", "team", "driver_a", "driver_b"], sort=True):
            mask = (
                (temporada["rol"] == rol)
                & (temporada["team"] == team)
                & (temporada["driver_a"] == driver_a)
                & (temporada["driver_b"] == driver_b)
            )
            p = temporada.loc[mask, "p_signflip"].to_numpy()
            temporada.loc[mask, "q_FDR"] = bh_qvalues(p)
            temporada.loc[mask, "q_BY"] = by_qvalues(p)
            temporada.loc[mask, "n_familia"] = int(np.isfinite(p).sum())
        global_p = temporada.loc[temporada["rol"] == "principal", "p_signflip"].to_numpy()
        if global_p.size:
            temporada.loc[temporada["rol"] == "principal", "q_FDR_global"] = bh_qvalues(global_p)
        temporada["_min_races"] = int(min_valid_races)
        temporada["_degenerate_blocks"] = bool(degenerate_as_null)
        temporada["ritmo_mismo_signo"] = False
        for idx, row in temporada.iterrows():
            if row["forma"] or row["rol"] != "principal" or int(row["n_carreras"]) < _race_gate(row):
                continue
            valid = [
                item["race"]
                for item in carrera_rows
                if item["rol"] == "principal"
                and item["motivo_NA"] == ""
                and item["team"] == row["team"]
                and item["driver_a"] == row["driver_a"]
                and item["driver_b"] == row["driver_b"]
            ]
            pair_laps = eligible.loc[
                eligible["race"].astype(str).isin(valid)
                & eligible["driver"].astype(str).isin([row["driver_a"], row["driver_b"]])
            ]
            pair_zones = zones.loc[
                zones["race"].astype(str).isin(valid)
                & zones["driver"].astype(str).isin([row["driver_a"], row["driver_b"]])
            ]
            pace = pace_sign(pair_laps, pair_zones, row["driver_a"], row["driver_b"], row["feature"], row["tipologia"])
            same = (
                pace.get("signo", 0) != 0
                and np.sign(row["efecto"]) == pace["signo"]
                and abs(pace.get("efecto", 0.0)) >= MER[row["feature"]]
            )
            temporada.at[idx, "ritmo_mismo_signo"] = bool(same)
        temporada["decision"] = [_decision(row) for _, row in temporada.iterrows()]
        temporada["estilo"] = [_style_label(row) for _, row in temporada.iterrows()]
    zonas = pd.DataFrame(zona_rows)
    if not zonas.empty:
        for key, group in zonas.groupby(["rol", "team", "driver_a", "driver_b", "race"], sort=False):
            q = bh_qvalues(group["p_perm"].to_numpy())
            zonas.loc[group.index, "q_FDR"] = q
    control_frames = {}
    for feature, pieces in control_cells.items():
        control_frames[feature] = pd.concat(pieces, ignore_index=True)
    control = negative_control_rate(control_frames, seed=seed) if control_frames else {
        "n_celdas": 0,
        "tasa": float("nan"),
        "interpretar": False,
    }
    mixed_rows = []
    if fit_mixed and stored_cells:
        mixed_rows = _fit_requested_models(stored_cells, seed)
    tables = {
        "duplas": chosen,
        "carrera": pd.DataFrame(carrera_rows),
        "zonas": zonas,
        "temporada": temporada.drop(columns=[c for c in ("_sigma", "_frame") if c in temporada.columns], errors="ignore"),
        "supervivencia": pd.DataFrame(supervivencia_rows),
        "perdidas": losses.sort_values(["race", "driver", "lap", "motivo"], kind="mergesort").reset_index(drop=True)
        if isinstance(losses, pd.DataFrame) and not losses.empty
        else losses,
        "mde": pd.DataFrame(mde_rows),
        "sensibilidad": pd.DataFrame(sensibilidad_rows),
        "mixto": pd.DataFrame(mixed_rows),
        "control_negativo": pd.DataFrame([control]),
    }
    tables["hash"] = pd.DataFrame([{"sha256": frame_hash({k: v for k, v in tables.items() if k != "hash"})}])
    return tables


def _race_gate(row: pd.Series) -> int:
    value = row.get("_min_races", MIN_VALID_RACES)
    try:
        return int(value)
    except (TypeError, ValueError):
        return MIN_VALID_RACES


def _style_label(row: pd.Series) -> str:
    if row.get("rol") != "principal":
        return "no_confirmatorio"
    n_races = int(row["n_carreras"])
    gate = _race_gate(row)
    if n_races < gate:
        # Six or seven races stay below the pre-registered minimum of eight.
        # They are descriptive. They are not confirmatory, and the gate stays.
        if gate == MIN_VALID_RACES and n_races in (6, 7):
            return "descriptiva"
        return "pocas_carreras"
    if row["flag_degenerada"] and bool(row.get("_degenerate_blocks", True)):
        return "degenerada"
    if not _decision(row):
        return "no"
    if not row["forma"] and not bool(row.get("ritmo_mismo_signo")):
        return "no_se_sostiene_sin_ritmo"
    return "estilo"


def _decision(row: pd.Series) -> bool:
    if row.get("rol") != "principal":
        return False
    blocks = bool(row.get("_degenerate_blocks", True)) and bool(row["flag_degenerada"])
    if int(row["n_carreras"]) < _race_gate(row) or blocks:
        return False
    q = row.get("q_FDR", np.nan)
    if not np.isfinite(q) or q >= Q_THRESHOLD:
        return False
    if not row["supera_mer"] or not row["consistente"]:
        return False
    return True


def _speed_trap_gap(eligible: pd.DataFrame) -> Optional[float]:
    if eligible is None or eligible.empty or "speed_trap" not in eligible.columns:
        return None
    medians = eligible.groupby(eligible["driver"].astype(str))["speed_trap"].median()
    if len(medians) < 2 or not np.all(np.isfinite(medians.to_numpy(dtype=float))):
        return None
    drivers = sorted(medians.index)
    return float(medians[drivers[0]] - medians[drivers[1]])


def _fit_requested_models(stored_cells: dict, seed: int) -> List[dict]:
    """One pre-registered mixed model per confirmatory cell with enough races."""
    rows = []
    for (rol, team, driver_a, driver_b, feature, typology), frame in sorted(stored_cells.items()):
        if rol != "principal" or frame["race"].nunique() < MIN_VALID_RACES:
            continue
        fitted = fit_mixed_model(frame.rename(columns={"lap_mean": "lap"}), seed=seed)
        # fit_mixed_model expects a column named lap. The cell frame uses lap_mean.
        if "lap" not in frame.columns and "lap_mean" in frame.columns:
            pass
        fitted.update(
            {
                "alcance": "dupla_tipologia",
                "team": team,
                "driver_a": driver_a,
                "driver_b": driver_b,
                "feature": feature,
                "tipologia": typology,
            }
        )
        rows.append(fitted)
    return rows


def pace_sign(laps: pd.DataFrame, zones: pd.DataFrame, driver_a: str, driver_b: str, feature: str, typology: str) -> dict:
    """Version (b): same pairing plus a lap-time window. Matching stays inside the race."""
    if laps is None or laps.empty or "lap_time" not in laps.columns or not np.isfinite(pd.to_numeric(laps["lap_time"], errors="coerce")).any():
        return {"signo": 0, "n": 0, "motivo": "sin_tiempo_de_vuelta"}
    pieces = []
    race_values = laps["race"].astype(str) if "race" in laps.columns else pd.Series(["_"] * len(laps), index=laps.index)
    zone_race = zones["race"].astype(str) if zones is not None and not zones.empty and "race" in zones.columns else None
    for race, group in laps.groupby(race_values, sort=True):
        matched = match_laps(group, lap_time_tol=PACE_LAP_TIME_TOL_S)
        zone_group = zones if zone_race is None else zones.loc[zone_race == race]
        deltas = _pair_zone_deltas(matched, zone_group, driver_a, driver_b)
        if deltas.empty:
            continue
        cell = deltas.loc[(deltas["feature"] == feature) & (deltas["typology"] == typology), "delta"]
        if not cell.empty:
            pieces.append(float(np.median(cell)))
    if not pieces:
        return {"signo": 0, "n": 0, "motivo": "sin_pares"}
    effect = float(np.mean(pieces))
    signo = int(np.sign(effect)) if abs(effect) > _ZERO else 0
    return {"signo": signo, "n": int(len(pieces)), "efecto": effect, "motivo": ""}


def tyre_tolerance_signs(
    laps: pd.DataFrame,
    zones: pd.DataFrame,
    driver_a: str,
    driver_b: str,
    feature: str,
    typology: str,
    tolerances: Sequence[int] = TYRE_LIFE_TOL_SENSITIVITY,
) -> dict:
    signs = {}
    for tol in tolerances:
        matched = match_laps(laps, tyre_tol=tol)
        deltas = _pair_zone_deltas(matched, zones, driver_a, driver_b)
        cell = deltas.loc[(deltas["feature"] == feature) & (deltas["typology"] == typology), "delta"] if not deltas.empty else pd.Series(dtype=float)
        if cell.empty:
            signs[int(tol)] = None
            continue
        median = float(np.median(cell))
        signs[int(tol)] = int(np.sign(median)) if abs(median) > _ZERO else 0
    present = [value for value in signs.values() if value is not None]
    return {"signos": signs, "estable": bool(present) and len(set(present)) == 1}


def traffic_threshold_signs(
    laps: pd.DataFrame,
    zones: pd.DataFrame,
    driver_a: str,
    driver_b: str,
    feature: str,
    typology: str,
    thresholds: Sequence[float] = TRAFFIC_GAP_SENSITIVITY_S,
) -> dict:
    signs = {}
    for threshold in thresholds:
        eligible, _ = _eligible_laps(laps, float(threshold))
        pair = eligible.loc[eligible["driver"].astype(str).isin([driver_a, driver_b])]
        matched = match_laps(pair)
        deltas = _pair_zone_deltas(matched, zones, driver_a, driver_b)
        cell = deltas.loc[(deltas["feature"] == feature) & (deltas["typology"] == typology), "delta"] if not deltas.empty else pd.Series(dtype=float)
        if cell.empty:
            signs[float(threshold)] = None
            continue
        median = float(np.median(cell))
        signs[float(threshold)] = int(np.sign(median)) if abs(median) > _ZERO else 0
    return signs


def car_swap_signs(season: pd.DataFrame, feature: str, typology: str) -> pd.DataFrame:
    """Exploratory: a driver who raced for two teams, focal minus teammate.

    Not part of the confirmatory family. Tsunoda and Lawson are the case the
    review named; the function does not hardcode them.
    """
    if season is None or season.empty:
        return pd.DataFrame()
    cell = season.loc[(season["feature"] == feature) & (season["tipologia"] == typology)]
    records = []
    for _, row in cell.iterrows():
        records.append({"driver": row["driver_a"], "team": row["team"], "teammate": row["driver_b"], "efecto": row["efecto"]})
        records.append({"driver": row["driver_b"], "team": row["team"], "teammate": row["driver_a"], "efecto": -row["efecto"] if np.isfinite(row["efecto"]) else np.nan})
    long = pd.DataFrame(records)
    if long.empty:
        return long
    counts = long.groupby("driver")["team"].nunique()
    movers = counts[counts >= 2].index
    return long.loc[long["driver"].isin(movers)].reset_index(drop=True)
