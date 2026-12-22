"""Pair counts under traffic rules. No paired difference, interval, or p-value.

Rule A is the whole-lap 1.5 s minimum already in ``vueltas.csv``.
``A_lider`` is the same rule after leaders are clean air.
Rule B drops a zone when the minimum gap inside its window, extended
backward by 0, 100 or 200 m, is under 1.5 s. Those windows are provisional.
No contrast is fit under B.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

from ..config import load_circuit_config
from ..features.zoi import in_distance_window
from .external_api import local_api
from .teammate_contrast import classify_ahead_gap, match_laps, position_is_leader
from .teammate_pilot import PILOT_PAIRS, load_offline_session
from .teammate_preregistro import TRAFFIC_GAP_S
from .teammate_zones import RACES, _zones_for

LOOKBACKS = (0, 100, 200)
TYPOLOGIES = ("slow", "medium", "fast")


def _extend_start(start: float, lookback: float, track_length: Optional[float]) -> float:
    value = float(start) - float(lookback)
    if track_length and track_length > 0 and value < 0:
        value += float(track_length)
    return value


def _sample_gaps(telemetry: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    distance = pd.to_numeric(telemetry["Distance"], errors="coerce").to_numpy(dtype=float)
    ahead_m = pd.to_numeric(telemetry["DistanceToDriverAhead"], errors="coerce").to_numpy(dtype=float)
    speed = pd.to_numeric(telemetry["Speed"], errors="coerce").to_numpy(dtype=float)
    if "DriverAhead" in telemetry.columns:
        valid = np.array([str(item).strip() not in {"", "nan", "None", "NaN", "<NA>"} and pd.notna(item) for item in telemetry["DriverAhead"]], dtype=bool)
    else:
        valid = np.ones(distance.shape[0], dtype=bool)
    gap = np.full(distance.shape[0], np.nan)
    ok = valid & np.isfinite(ahead_m) & np.isfinite(speed) & (speed > 0)
    gap[ok] = ahead_m[ok] / (speed[ok] / 3.6)
    return distance, gap, valid


def _window_gap(distance, gap, valid, start, end, track_length) -> float:
    """Minimum gap in the window. ``+inf`` when the window has samples and nobody ahead."""
    mask = np.asarray(in_distance_window(distance, start, end, track_length), dtype=bool)
    finite_distance = np.isfinite(distance)
    mask = mask & finite_distance
    if not mask.any():
        return float("nan")
    if not valid[mask].any():
        return float("inf")
    values = gap[mask]
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    return float(values.min())


def _zone_clean(zones: Dict[str, dict], typology_of: Dict[str, str], distance, gap, valid, lookback: int) -> set[str]:
    clean = set()
    by_type: dict[str, list[float]] = {}
    for name, zone in zones.items():
        typology = typology_of.get(name)
        if typology not in TYPOLOGIES:
            continue
        braking = zone.get("braking")
        exit_window = zone.get("exit")
        if not braking or not exit_window:
            continue
        start = _extend_start(braking[0], lookback, zone.get("track_length"))
        measured = _window_gap(distance, gap, valid, start, float(exit_window[1]), zone.get("track_length"))
        by_type.setdefault(typology, []).append(measured)
    for typology, measured in by_type.items():
        # Clean when at least one zone of this typology is clear air.
        if any(np.isfinite(value) and value >= TRAFFIC_GAP_S or value == float("inf") for value in measured):
            clean.add(typology)
    return clean


def _matched(frame: pd.DataFrame, driver_a: str, driver_b: str) -> int:
    sub = frame.loc[frame["driver"].isin([driver_a, driver_b])]
    if sub["driver"].nunique() < 2:
        return 0
    return int(len(match_laps(sub)))


def run_feasibility(cache_dir: Path, out: Path, repo: Optional[Path] = None) -> pd.DataFrame:
    logging.getLogger("f1_style_clustering").setLevel(logging.WARNING)
    try:
        import fastf1

        fastf1.set_log_level("WARNING")
    except Exception:
        pass
    repo = repo or Path(__file__).resolve().parents[3]
    laps = pd.read_csv(out / "vueltas.csv")
    features = pd.read_csv(out / "features_zona.csv")
    laps["lap"] = pd.to_numeric(laps["lap"], errors="coerce").astype(int)
    structural = laps["motivo_estructural"].isna() | (laps["motivo_estructural"].astype(str).str.strip() == "")
    base = laps.loc[structural].copy()
    circuits = load_circuit_config()
    recovered = []
    clean_b: dict[tuple, set] = {}
    with local_api(repo):
        for label, event, date, rnd, kind in RACES:
            print(f"factibilidad {label}", flush=True)
            session = load_offline_session(cache_dir, event, date, rnd)
            zones = _zones_for(session, kind, circuits)
            mode = (
                features.loc[features["race"].astype(str) == label]
                .groupby("corner")["typology"]
                .agg(lambda s: s.dropna().astype(str).mode().iloc[0] if s.dropna().size else "")
            )
            typology_of = {str(name): str(value) for name, value in mode.items()}
            for name, zone in zones.items():
                raw = zone.get("typology")
                if name not in typology_of and raw not in (None, "None", ""):
                    typology_of[name] = str(raw)
            race_laps = base.loc[base["race"].astype(str) == label]
            position = {}
            lap_rows = {}
            for _, lap in session.laps.iterlaps():
                key = (str(lap["Driver"]), int(lap["LapNumber"]))
                position[key] = lap.get("Position")
                lap_rows[key] = lap
            n_done = 0
            for _, row in race_laps.iterrows():
                key = (str(row["driver"]), int(row["lap"]))
                pos = position.get(key)
                gap = row.get("gap_ahead_s")
                try:
                    gap_value = float(gap)
                except (TypeError, ValueError):
                    gap_value = float("nan")
                was_missing = not np.isfinite(gap_value)
                leader = position_is_leader(pos)
                if was_missing and leader:
                    recovered.append(
                        {"race": label, "driver": key[0], "lap": key[1], "position": pos, "recuperada": True, "motivo": "lider"}
                    )
                elif was_missing:
                    stored = lap_rows.get(key)
                    measured = float("nan")
                    telemetry = None
                    if stored is not None:
                        try:
                            telemetry = stored.get_telemetry()
                        except Exception:
                            telemetry = None
                    if telemetry is not None and "DistanceToDriverAhead" in getattr(telemetry, "columns", []):
                        ahead = telemetry["DriverAhead"] if "DriverAhead" in telemetry.columns else None
                        speed = telemetry["Speed"] if "Speed" in telemetry.columns else np.nan
                        measured = classify_ahead_gap(
                            telemetry["DistanceToDriverAhead"], speed, position=pos, driver_ahead=ahead
                        )
                    recovered.append(
                        {
                            "race": label,
                            "driver": key[0],
                            "lap": key[1],
                            "position": pos,
                            "recuperada": bool(measured == float("inf")),
                            "motivo": "sin_auto_adelante" if measured == float("inf") else "sigue_sin_gap",
                        }
                    )
                n_done += 1
                if n_done % 100 == 0:
                    print(f"  {label} {n_done}", flush=True)
                # Zone rule. Leaders are clean air in every typology. Others need the trace.
                if leader:
                    clean_b[(label, key[0], key[1])] = set(TYPOLOGIES)
                    continue
                stored = lap_rows.get(key)
                try:
                    telemetry = None if stored is None else stored.get_telemetry()
                except Exception:
                    telemetry = None
                if telemetry is None or "Distance" not in getattr(telemetry, "columns", []):
                    clean_b[(label, key[0], key[1])] = set()
                    continue
                distance, gap_trace, valid = _sample_gaps(telemetry)
                per_lookback = {}
                for lookback in LOOKBACKS:
                    per_lookback[lookback] = _zone_clean(zones, typology_of, distance, gap_trace, valid, lookback)
                clean_b[(label, key[0], key[1])] = per_lookback
    recovered_df = pd.DataFrame(recovered)
    if recovered_df.empty:
        recovered_df = pd.DataFrame(columns=["race", "driver", "lap", "position", "recuperada", "motivo"])
    out.mkdir(parents=True, exist_ok=True)
    recovered_df.to_csv(out / "lider_vueltas.csv", index=False)
    summary_rows = []
    for (race, driver), group in recovered_df.groupby(["race", "driver"], sort=True):
        summary_rows.append(
            {
                "race": race,
                "driver": driver,
                "n_sin_gap": int(len(group)),
                "n_recuperadas": int(group["recuperada"].sum()),
                "n_siguen_sin_gap": int((~group["recuperada"]).sum()),
            }
        )
    pd.DataFrame(summary_rows).to_csv(out / "lider_recuperadas.csv", index=False)

    gap = pd.to_numeric(base["gap_ahead_s"], errors="coerce")
    leader_index = {
        (row["race"], row["driver"], int(row["lap"]))
        for _, row in recovered_df.loc[recovered_df["recuperada"]].iterrows()
    }
    is_leader_row = [
        (race, driver, int(lap)) in leader_index
        for race, driver, lap in zip(base["race"], base["driver"], base["lap"])
    ]
    base = base.copy()
    base["limpia_A"] = gap.ge(TRAFFIC_GAP_S).to_numpy()
    base["limpia_A_lider"] = (gap.ge(TRAFFIC_GAP_S) | pd.Series(is_leader_row, index=base.index)).to_numpy()
    rows = []
    for team, driver_a, driver_b in PILOT_PAIRS:
        for label, *_rest in RACES:
            race_rows = base.loc[base["race"].astype(str) == label]
            for typology in TYPOLOGIES:
                a_frame = race_rows.loc[race_rows["limpia_A"]]
                lider_frame = race_rows.loc[race_rows["limpia_A_lider"]]
                record = {
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "race": label,
                    "tipologia": typology,
                    "n_A": _matched(a_frame, driver_a, driver_b),
                    "n_A_lider": _matched(lider_frame, driver_a, driver_b),
                }
                for lookback in LOOKBACKS:
                    keep = []
                    for driver, lap in zip(race_rows["driver"], race_rows["lap"]):
                        found = clean_b.get((label, str(driver), int(lap)))
                        if isinstance(found, dict):
                            keep.append(typology in found.get(lookback, ()))
                        elif isinstance(found, set):
                            keep.append(typology in found)
                        else:
                            keep.append(False)
                    chosen = race_rows.iloc[np.flatnonzero(np.asarray(keep, dtype=bool))]
                    record[f"n_B_{lookback}"] = _matched(chosen, driver_a, driver_b)
                rows.append(record)
                print(f"  {driver_a}-{driver_b} {label} {typology} A={record['n_A']} Al={record['n_A_lider']}", flush=True)
    result = pd.DataFrame(rows)
    result.to_csv(out / "factibilidad.csv", index=False)
    return result


SHORT_METRES = 5.5


def _min_gap(distance_m, speed, keep) -> float:
    gap = np.full(distance_m.shape[0], np.nan)
    ok = keep & np.isfinite(distance_m) & np.isfinite(speed) & (speed > 0)
    gap[ok] = distance_m[ok] / (speed[ok] / 3.6)
    finite = gap[np.isfinite(gap)]
    if finite.size == 0:
        return float("nan")
    return float(finite.min())


def _traffic_label(gap_s, leader: bool) -> str:
    if leader:
        return "aire_limpio"
    if not np.isfinite(gap_s):
        return "sin_gap"
    if gap_s < TRAFFIC_GAP_S:
        return "trafico"
    return "limpio"


def count_short_samples(cache_dir: Path, out: Path, repo: Optional[Path] = None) -> pd.DataFrame:
    """How many laps or zones would change traffic label if samples under 5.5 m were dropped.

    The 5.5 m cut is not applied. It is only a count.
    """
    logging.getLogger("f1_style_clustering").setLevel(logging.WARNING)
    try:
        import fastf1

        fastf1.set_log_level("WARNING")
    except Exception:
        pass
    repo = repo or Path(__file__).resolve().parents[3]
    laps = pd.read_csv(out / "vueltas.csv")
    laps["lap"] = pd.to_numeric(laps["lap"], errors="coerce").astype(int)
    structural = laps["motivo_estructural"].isna() | (laps["motivo_estructural"].astype(str).str.strip() == "")
    base = laps.loc[structural]
    circuits = load_circuit_config()
    rows = []
    with local_api(repo):
        for label, event, date, rnd, kind in RACES:
            print(f"muestras cortas {label}", flush=True)
            session = load_offline_session(cache_dir, event, date, rnd)
            zones = _zones_for(session, kind, circuits)
            lap_rows = {}
            position = {}
            for _, lap in session.laps.iterlaps():
                key = (str(lap["Driver"]), int(lap["LapNumber"]))
                lap_rows[key] = lap
                position[key] = lap.get("Position")
            n_short = 0
            n_lap_flip = 0
            n_zone = 0
            n_zone_flip = 0
            n_done = 0
            race_laps = base.loc[base["race"].astype(str) == label]
            for _, row in race_laps.iterrows():
                key = (str(row["driver"]), int(row["lap"]))
                stored = lap_rows.get(key)
                leader = position_is_leader(position.get(key))
                n_done += 1
                if n_done % 200 == 0:
                    print(f"  {label} {n_done}", flush=True)
                if stored is None:
                    continue
                try:
                    telemetry = stored.get_telemetry()
                except Exception:
                    continue
                if telemetry is None or "DistanceToDriverAhead" not in getattr(telemetry, "columns", []):
                    continue
                ahead = pd.to_numeric(telemetry["DistanceToDriverAhead"], errors="coerce").to_numpy(dtype=float)
                speed = pd.to_numeric(telemetry["Speed"], errors="coerce").to_numpy(dtype=float)
                short = np.isfinite(ahead) & (ahead < SHORT_METRES)
                if short.any():
                    n_short += 1
                full = _min_gap(ahead, speed, np.ones(ahead.shape[0], dtype=bool))
                trimmed = _min_gap(ahead, speed, ~short)
                if _traffic_label(full, leader) != _traffic_label(trimmed, leader):
                    n_lap_flip += 1
                if "Distance" not in telemetry.columns:
                    continue
                distance = pd.to_numeric(telemetry["Distance"], errors="coerce").to_numpy(dtype=float)
                for zone in zones.values():
                    braking = zone.get("braking")
                    exit_window = zone.get("exit")
                    if not braking or not exit_window:
                        continue
                    mask = np.asarray(
                        in_distance_window(distance, float(braking[0]), float(exit_window[1]), zone.get("track_length")),
                        dtype=bool,
                    ) & np.isfinite(distance)
                    if not mask.any():
                        continue
                    n_zone += 1
                    full_z = _min_gap(ahead, speed, mask)
                    trimmed_z = _min_gap(ahead, speed, mask & ~short)
                    if _traffic_label(full_z, leader) != _traffic_label(trimmed_z, leader):
                        n_zone_flip += 1
            rows.append(
                {
                    "race": label,
                    "vueltas_con_sample_menor_5_5m": n_short,
                    "vueltas_cambian_1_5s": n_lap_flip,
                    "zonas_medidas": n_zone,
                    "zonas_cambian_1_5s": n_zone_flip,
                }
            )
    result = pd.DataFrame(rows)
    result.to_csv(out / "gap_corto_55.csv", index=False)
    return result
