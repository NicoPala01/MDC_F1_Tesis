"""Turn a loaded FastF1 session into the frames the contrast reads.

The season script calls this only after every 2025 race is in the local cache.
``install_network_guard`` is already in place. A download raises.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd

from .teammate_contrast import analyze_season, gap_seconds
from .teammate_preregistro import RACES_2025


def ahead_and_teammate_gaps(telemetry: pd.DataFrame, teammate_number) -> Tuple[float, float]:
    """Minimum time gap to the car ahead, and to the teammate when they are that car.

    A teammate who is never the car ahead stays missing. That is not a filled-in gap.
    """
    if telemetry is None or telemetry.empty:
        return float("nan"), float("nan")
    if "DistanceToDriverAhead" not in telemetry.columns or "Speed" not in telemetry.columns:
        return float("nan"), float("nan")
    distance = pd.to_numeric(telemetry["DistanceToDriverAhead"], errors="coerce")
    speed = pd.to_numeric(telemetry["Speed"], errors="coerce")
    gap = pd.Series(
        [gap_seconds(dist, spd) for dist, spd in zip(distance, speed)],
        index=telemetry.index,
        dtype=float,
    )
    finite = gap[np.isfinite(gap)]
    ahead = float(finite.min()) if not finite.empty else float("nan")
    mate = float("nan")
    if teammate_number is not None and "DriverAhead" in telemetry.columns and not finite.empty:
        numbers = telemetry["DriverAhead"].astype(str)
        own = finite.loc[numbers.reindex(finite.index).astype(str) == str(teammate_number)]
        if not own.empty:
            mate = float(own.min())
    return ahead, mate


def analyze_cached_season(cache_dir: Path, out: Path, *, year: int = 2025) -> Dict[str, pd.DataFrame]:
    """Load each cached race offline and write the contrast tables.

    FastF1 is imported here so a missing-cache run does not need to open a session.
    """
    import fastf1 as ff1

    ff1.Cache.enable_cache(str(cache_dir))
    entries = []
    laps = []
    zones = []
    for race in RACES_2025:
        session = ff1.get_session(year, race, "R")
        session.load(telemetry=True, weather=True, messages=False)
        race_entries, race_laps, race_zones = frames_from_session(session, race)
        entries.append(race_entries)
        laps.append(race_laps)
        zones.append(race_zones)
    tables = analyze_season(
        pd.concat(entries, ignore_index=True),
        pd.concat(laps, ignore_index=True),
        pd.concat(zones, ignore_index=True) if any(not frame.empty for frame in zones) else pd.DataFrame(),
        fit_mixed=True,
    )
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in tables.items():
        if name == "hash":
            continue
        frame.to_csv(out / f"{name}.csv", index=False)
    return tables


def frames_from_session(session, race: str) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Entries from ``results``, laps from the lap table, zones from car data.

    Typology medians are the session medians of ``main``. The paired difference
    cancels them. ``fast__brake_point_rel`` is still computed and stays out of
    the confirmatory family.
    """
    from ..data.loader import prepare_lap_telemetry
    from ..features.aggregators import assign_missing_typologies, extract_style_features_from_telemetry
    from ..features.preprocessor import normalize_typology_session_median
    from ..features.zoi import extract_circuit_zones, get_corner_fragments
    from .teammate_cache import zones_keeping_duplicate_numbers

    results = session.results
    entries = []
    for _, row in results.iterrows():
        entries.append(
            {
                "race": race,
                "driver": str(row["Abbreviation"]),
                "team": str(row["TeamName"]),
                "status": row["Status"],
                "n_laps": pd.to_numeric(row["Laps"], errors="coerce") if "Laps" in results.columns else np.nan,
            }
        )
    numbers = {}
    if "DriverNumber" in results.columns:
        numbers = {str(row["Abbreviation"]): row["DriverNumber"] for _, row in results.iterrows()}
    teammate_of = {}
    entry_frame = pd.DataFrame(entries)
    for team, group in entry_frame.groupby("team"):
        drivers = sorted(group["driver"].astype(str).unique())
        if len(drivers) == 2:
            teammate_of[drivers[0]] = numbers.get(drivers[1])
            teammate_of[drivers[1]] = numbers.get(drivers[0])

    circuit = getattr(session, "get_circuit_info", lambda: None)()
    corners = None if circuit is None else getattr(circuit, "corners", None)
    if corners is not None and not corners.empty and int(corners["Number"].duplicated().sum()) > 0:
        length = None
        try:
            length = float(session.get_circuit_info().corners["Distance"].max())
        except Exception:
            length = None
        analysis_zones = zones_keeping_duplicate_numbers(corners, track_length=length)
    else:
        analysis_zones = extract_circuit_zones(session)

    lap_rows = []
    zone_rows = []
    source = session.laps
    for _, lap in source.iterlaps():
        driver = str(lap["Driver"])
        telemetry = prepare_lap_telemetry(lap)
        ahead, mate = (float("nan"), float("nan"))
        if telemetry is not None:
            try:
                enriched = lap.get_car_data().add_distance().add_driver_ahead()
            except Exception:
                enriched = telemetry
            ahead, mate = ahead_and_teammate_gaps(enriched, teammate_of.get(driver))
            for raw in extract_style_features_from_telemetry(
                telemetry, analysis_zones, include_throttle_onset=False
            ):
                raw["race"] = race
                raw["driver"] = driver
                raw["lap"] = int(lap["LapNumber"])
                raw["zone"] = raw.get("corner")
                raw["n_samples"] = _zone_samples(telemetry, analysis_zones.get(raw.get("corner")))
                zone_rows.append(raw)
        pit_in = lap["PitInTime"] if "PitInTime" in lap else pd.NaT
        pit_out = lap["PitOutTime"] if "PitOutTime" in lap else pd.NaT
        lap_rows.append(
            {
                "race": race,
                "driver": driver,
                "lap": int(lap["LapNumber"]),
                "compound": lap["Compound"] if "Compound" in lap else None,
                "tyre_life": pd.to_numeric(lap["TyreLife"], errors="coerce") if "TyreLife" in lap else np.nan,
                "stint": lap["Stint"] if "Stint" in lap else np.nan,
                "lap_time": _lap_seconds(lap),
                "gap_ahead_s": ahead,
                "gap_teammate_s": mate,
                "track_status": None if "TrackStatus" not in lap or pd.isna(lap["TrackStatus"]) else str(lap["TrackStatus"]),
                "pit": bool(pd.notna(pit_in) or pd.notna(pit_out)),
                "deleted": bool(lap["Deleted"]) if "Deleted" in lap and pd.notna(lap["Deleted"]) else False,
                "accurate": bool(lap["IsAccurate"]) if "IsAccurate" in lap and pd.notna(lap["IsAccurate"]) else True,
                "speed_trap": pd.to_numeric(lap["SpeedST"], errors="coerce") if "SpeedST" in lap else np.nan,
            }
        )
    zone_frame = pd.DataFrame(zone_rows)
    if not zone_frame.empty:
        zone_frame = assign_missing_typologies(zone_frame)
        features = [
            column
            for column in (
                "brake_point_rel",
                "trail_brake_frac",
                "apex_speed_rel",
                "throttle_attack",
                "coast_frac",
                "full_throttle_frac",
            )
            if column in zone_frame.columns
        ]
        zone_frame = normalize_typology_session_median(zone_frame, feature_cols=features)
    return entry_frame, pd.DataFrame(lap_rows), zone_frame


def _lap_seconds(lap) -> float:
    if "LapTime" not in lap or pd.isna(lap["LapTime"]):
        return float("nan")
    value = lap["LapTime"]
    if hasattr(value, "total_seconds"):
        return float(value.total_seconds())
    return float(pd.to_timedelta(value).total_seconds())


def _zone_samples(telemetry: pd.DataFrame, zone: dict | None) -> int:
    """Samples inside the braking, apex and exit windows. The whole lap does not count."""
    if telemetry is None or zone is None:
        return 0
    from ..features.zoi import get_corner_fragments

    fragments = get_corner_fragments(telemetry, zone)
    return int(sum(len(fragments[name]) for name in ("braking", "apex", "exit") if fragments.get(name) is not None))
