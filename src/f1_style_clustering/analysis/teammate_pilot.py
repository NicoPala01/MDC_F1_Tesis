"""Two-race pilot. The pre-registered thresholds are not edited.

Only the season gate of eight valid races is skipped, and the output says so.
This is not a confirmatory result.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional

import numpy as np
import pandas as pd

from .season_checks import TRAFFIC_METRES, traffic_flag
from .teammate_contrast import _normalize_ahead_gaps, classify_ahead_gap, gap_seconds, is_traffic, match_laps
from .teammate_preregistro import (
    MIN_MATCHED_LAPS,
    MIN_VALID_RACES,
    TEAMMATE_GAP_S,
    TRAFFIC_GAP_S,
)

# The ten pairs selected from the published 2025 matrix. Not re-chosen here.
PILOT_PAIRS = (
    ("Alpine", "COL", "GAS"),
    ("Aston Martin", "ALO", "STR"),
    ("Ferrari", "HAM", "LEC"),
    ("Haas F1 Team", "BEA", "OCO"),
    ("Kick Sauber", "BOR", "HUL"),
    ("McLaren", "NOR", "PIA"),
    ("Mercedes", "ANT", "RUS"),
    ("Racing Bulls", "HAD", "LAW"),
    ("Red Bull Racing", "TSU", "VER"),
    ("Williams", "ALB", "SAI"),
)

OFFLINE_MISSES = (
    "https://api.jolpi.ca/ergast/f1/",
    "https://api.multiviewer.app/api/v1/circuits/",
)


def unique_session_gaps(car_data: Dict[str, pd.DataFrame], threshold: float = 1.0) -> int:
    """Gaps longer than ``threshold`` seconds, counted once per session clock.

    Every car shares these holes. Summing across drivers would multiply them.
    """
    starts: List[np.ndarray] = []
    for frame in car_data.values():
        if frame is None or frame.empty or "SessionTime" not in frame.columns:
            continue
        seconds = frame["SessionTime"].dt.total_seconds().to_numpy(dtype=float)
        seconds = np.sort(seconds[np.isfinite(seconds)])
        if seconds.size < 2:
            continue
        delta = np.diff(seconds)
        starts.append(np.round(seconds[:-1][delta > float(threshold)], 1))
    if not starts:
        return 0
    return int(np.unique(np.concatenate(starts)).size)


def retirement_proxy(max_lap: float, leader_lap: float, fraction: float = 0.5) -> str:
    """Finish or DNF when the results ``Status`` cell is empty.

    Ergast is not in this cache. A driver whose last lap is under half the
    leader's is treated as retired. One lap down is still a finish.
    """
    if not np.isfinite(max_lap) or max_lap <= 0:
        return "dns"
    if not np.isfinite(leader_lap) or leader_lap <= 0:
        return "finish"
    if float(max_lap) < float(fraction) * float(leader_lap):
        return "dnf"
    return "finish"


def load_offline_session(cache_dir: Path, event_name: str, session_date: str, round_number: int):
    """Build the session from the cache directory name. No schedule download."""
    from fastf1.events import Event
    from fastf1.req import Cache

    if hasattr(Cache, "configure"):
        Cache.configure(cache_dir=str(cache_dir))
    else:
        Cache.enable_cache(str(cache_dir))
    Cache.offline_mode(True)
    stamp = pd.Timestamp(session_date)
    data = {
        "RoundNumber": int(round_number),
        "Country": "x",
        "Location": "x",
        "OfficialEventName": event_name,
        "EventDate": stamp,
        "EventName": event_name,
        "EventFormat": "conventional",
        "F1ApiSupport": True,
    }
    for index, name in enumerate(
        ("Practice 1", "Practice 2", "Practice 3", "Qualifying", "Race"), start=1
    ):
        data[f"Session{index}"] = name
        data[f"Session{index}Date"] = stamp
        data[f"Session{index}DateUtc"] = stamp
    session = Event(pd.Series(data), year=int(stamp.year)).get_session("R")
    session.load(telemetry=True, weather=True, messages=True)
    return session


def _structural_reason(row: pd.Series, last_lap: int) -> Optional[str]:
    status = row.get("TrackStatus")
    if status is None or (isinstance(status, float) and not np.isfinite(status)) or str(status) != "1":
        return "track_status"
    compound = str(row.get("Compound") or "").strip().upper()
    if compound not in {"SOFT", "MEDIUM", "HARD"}:
        return "compuesto"
    if pd.notna(row.get("PitInTime")) or pd.notna(row.get("PitOutTime")):
        return "boxes"
    lap = int(row["LapNumber"])
    if lap <= 1 or lap >= int(last_lap):
        return "primera_o_ultima"
    if bool(row.get("Deleted")):
        return "borrada"
    accurate = row.get("IsAccurate")
    if accurate is False or accurate == 0:
        return "no_precisa"
    return None


def _nearest_end_metres(session, lap) -> float:
    from .hungary_laps import _nearest_traffic

    found = _nearest_traffic(session, lap)
    nearest = found.get("nearest_m")
    try:
        return float(nearest)
    except (TypeError, ValueError):
        return float("nan")


def _ahead_metrics(lap, teammate_number) -> tuple[float, float, float]:
    """Minimum gap to the car ahead, in metres and seconds, and to the teammate.

    The teammate gap stays missing when that car is never the one ahead.
    """
    missing = (float("nan"), float("nan"), float("nan"))
    try:
        telemetry = lap.get_telemetry()
    except Exception:
        return missing
    if telemetry is None or telemetry.empty or "DistanceToDriverAhead" not in telemetry.columns:
        return missing
    distance = pd.to_numeric(telemetry["DistanceToDriverAhead"], errors="coerce")
    speed = pd.to_numeric(telemetry["Speed"], errors="coerce") if "Speed" in telemetry.columns else pd.Series(np.nan, index=telemetry.index)
    finite = distance[np.isfinite(distance)]
    min_m = float(finite.min()) if not finite.empty else float("nan")
    ahead_ids = telemetry["DriverAhead"] if "DriverAhead" in telemetry.columns else None
    position = lap["Position"] if "Position" in getattr(lap, "index", []) else None
    min_s = classify_ahead_gap(distance, speed, position=position, driver_ahead=ahead_ids)
    gaps = np.array([gap_seconds(dist, spd) for dist, spd in zip(distance, speed)], dtype=float)
    finite_s = gaps[np.isfinite(gaps)]
    mate_s = float("nan")
    if teammate_number is not None and "DriverAhead" in telemetry.columns and finite_s.size:
        ahead = telemetry["DriverAhead"].astype(str).to_numpy()
        own = gaps[(ahead == str(teammate_number)) & np.isfinite(gaps)]
        if own.size:
            mate_s = float(own.min())
    return min_m, min_s, mate_s


def annotate_session(session, race: str) -> pd.DataFrame:
    laps = session.laps
    last = int(pd.to_numeric(laps["LapNumber"], errors="coerce").max())
    teammate_of = {
        driver_a: _driver_number(session, driver_b)
        for _, driver_a, driver_b in PILOT_PAIRS
    }
    teammate_of.update({driver_b: _driver_number(session, driver_a) for _, driver_a, driver_b in PILOT_PAIRS})
    rows = []
    n_ok = 0
    for _, lap in laps.iterlaps():
        reason = _structural_reason(lap, last)
        ahead_m = ahead_s = mate_s = end_m = float("nan")
        if reason is None:
            n_ok += 1
            if n_ok % 50 == 0:
                print(f"  {race} vueltas con tráfico {n_ok}", flush=True)
            end_m = _nearest_end_metres(session, lap)
            ahead_m, ahead_s, mate_s = _ahead_metrics(lap, teammate_of.get(str(lap["Driver"])))
        rows.append(
            {
                "race": race,
                "driver": str(lap["Driver"]),
                "team": str(lap["Team"]) if "Team" in lap.index else "",
                "lap": int(lap["LapNumber"]),
                "compound": str(lap["Compound"]).upper() if pd.notna(lap.get("Compound")) else "",
                "tyre_life": float(lap["TyreLife"]) if pd.notna(lap.get("TyreLife")) else np.nan,
                "stint": lap["Stint"] if "Stint" in lap.index else np.nan,
                "lap_time": float(lap["LapTime"].total_seconds()) if pd.notna(lap.get("LapTime")) else np.nan,
                "speed_trap": float(lap["SpeedST"]) if pd.notna(lap.get("SpeedST")) else np.nan,
                "motivo_estructural": reason or "",
                "nearest_end_m": end_m,
                "ahead_min_m": ahead_m,
                "gap_ahead_s": ahead_s,
                "gap_teammate_s": mate_s,
            }
        )
    return pd.DataFrame(rows)


def _driver_number(session, abbreviation: str):
    results = session.results
    hit = results.loc[results["Abbreviation"].astype(str) == abbreviation]
    if hit.empty or "DriverNumber" not in hit.columns:
        return None
    return hit["DriverNumber"].iloc[0]


def _shared_keep(row) -> bool:
    """Filters every traffic column shares. The traffic rule itself is separate."""
    return not is_traffic(row.get("gap_teammate_s"), TEAMMATE_GAP_S)


def _pair_frame(annotated: pd.DataFrame, driver_a: str, driver_b: str, keep) -> pd.DataFrame:
    sub = _normalize_ahead_gaps(annotated.loc[annotated["driver"].isin([driver_a, driver_b])].copy())
    structural = sub["motivo_estructural"].isna() | (sub["motivo_estructural"].astype(str).str.strip() == "")
    sub = sub.loc[structural]
    sub = sub.loc[sub.apply(keep, axis=1)]
    renamed = sub.rename(
        columns={"driver": "driver", "lap": "lap", "compound": "compound", "tyre_life": "tyre_life", "stint": "stint", "lap_time": "lap_time"}
    )
    return renamed


def count_matches(annotated: pd.DataFrame, driver_a: str, driver_b: str, keep) -> int:
    frame = _pair_frame(annotated, driver_a, driver_b, keep)
    if frame.empty:
        return 0
    return int(len(match_laps(frame)))


def write_pilot_manifest(out: Path) -> None:
    """The pilot summary the script writes. It is not edited by hand."""
    import json

    payload = {
        "piloto": True,
        "confirmatorio": False,
        "generado_por": "scripts/companeros_equipo_2025.py --piloto",
        "min_carreras_preregistro": MIN_VALID_RACES,
        "umbral_relajado": "solo el minimo de 8 carreras por dupla",
        "trafico_principal": "minimo finito de toda la vuelta, menor que 1.5 s",
        "cierre_50m": "una muestra en la meta, auto mas cercano en cualquier direccion",
        "fastf1": "3.10.0",
    }
    (out / "piloto.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def run_pilot(cache_dir: Path, out: Path) -> dict:
    """Pair the ten pre-registered duos on the cached races. No zone matrix.

    The circuit map is not in the cache. Offline mode blocks MultiViewer, so
    the style features are not computed. Pairing, traffic and gaps are.
    """
    races = (
        ("Italia", "Italian Grand Prix", "2025-09-07", 16),
        ("Hungría", "Hungarian Grand Prix", "2025-08-03", 14),
    )
    annotated = []
    gaps = {}
    circuits = {}
    for label, event, date, rnd in races:
        session = load_offline_session(cache_dir, event, date, rnd)
        frame = annotate_session(session, label)
        annotated.append(frame)
        gaps[label] = unique_session_gaps(session.car_data)
        try:
            info = session.get_circuit_info()
            circuits[label] = {
                "ok": info is not None and getattr(info, "corners", None) is not None and not info.corners.empty,
                "n_corners": 0 if info is None or info.corners is None else int(len(info.corners)),
            }
        except Exception as exc:  # noqa: BLE001 - the offline miss is the result
            circuits[label] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    laps = pd.concat(annotated, ignore_index=True)
    out.mkdir(parents=True, exist_ok=True)
    laps.to_csv(out / "vueltas.csv", index=False)

    def keep_primary(row) -> bool:
        if is_traffic(row["gap_ahead_s"], TRAFFIC_GAP_S):
            return False
        return _shared_keep(row)

    def keep_end_50(row) -> bool:
        flag = traffic_flag(row["nearest_end_m"])
        if flag is True:
            return False
        return _shared_keep(row)

    def keep_ahead_50(row) -> bool:
        value = row["ahead_min_m"]
        if np.isfinite(value) and float(value) < TRAFFIC_METRES:
            return False
        return _shared_keep(row)

    pair_rows = []
    filter_rows = []
    for race, group in laps.groupby("race", sort=True):
        counts = group["motivo_estructural"].replace("", "estructural_ok").value_counts()
        for motivo, n in counts.items():
            filter_rows.append({"race": race, "motivo": motivo, "n": int(n)})
        leader = float(group["lap"].max())
        for team, driver_a, driver_b in PILOT_PAIRS:
            present = set(group["driver"])
            if driver_a not in present or driver_b not in present:
                pair_rows.append(
                    {
                        "team": team,
                        "driver_a": driver_a,
                        "driver_b": driver_b,
                        "race": race,
                        "n_pareadas_1_5s": 0,
                        "n_pareadas_fin_50m": 0,
                        "n_pareadas_ahead_50m": 0,
                        "motivo": "ausente",
                    }
                )
                continue
            max_a = float(group.loc[group["driver"] == driver_a, "lap"].max())
            max_b = float(group.loc[group["driver"] == driver_b, "lap"].max())
            retiro_a = retirement_proxy(max_a, leader)
            retiro_b = retirement_proxy(max_b, leader)
            n_primary = count_matches(group, driver_a, driver_b, keep_primary)
            n_end = count_matches(group, driver_a, driver_b, keep_end_50)
            n_ahead = count_matches(group, driver_a, driver_b, keep_ahead_50)
            motivo = ""
            if retiro_a == "dnf" or retiro_b == "dnf":
                motivo = "dnf_proxy"
            elif n_primary < MIN_MATCHED_LAPS:
                motivo = "pocas_vueltas"
            pair_rows.append(
                {
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "race": race,
                    "n_pareadas_1_5s": n_primary,
                    "n_pareadas_fin_50m": n_end,
                    "n_pareadas_ahead_50m": n_ahead,
                    "max_lap_a": max_a,
                    "max_lap_b": max_b,
                    "motivo": motivo,
                    "supera_10": bool(n_primary >= MIN_MATCHED_LAPS and motivo != "dnf_proxy"),
                }
            )
    pairs = pd.DataFrame(pair_rows)
    filters = pd.DataFrame(filter_rows)
    # Race totals for the two 50 m definitions, across the ten pairs.
    traffic = (
        pairs.groupby("race", sort=True)[["n_pareadas_1_5s", "n_pareadas_fin_50m", "n_pareadas_ahead_50m"]]
        .sum()
        .reset_index()
    )
    traffic["definicion_principal"] = f"gap al auto de adelante < {TRAFFIC_GAP_S} s (preregistro)"
    traffic["fin_50m"] = f"auto más cercano al cierre < {TRAFFIC_METRES} m (repo)"
    traffic["ahead_50m"] = f"DistanceToDriverAhead < {TRAFFIC_METRES} m en algún punto"
    gaps_frame = pd.DataFrame(
        [{"race": race, "huecos_unicos_mas_de_1s": n, "en_ventana_de_curva": None} for race, n in gaps.items()]
    )
    payload = {
        "piloto": True,
        "confirmatorio": False,
        "min_carreras_preregistro": MIN_VALID_RACES,
        "min_carreras_aplicado": None,
        "umbral_relajado": "solo el mínimo de 8 carreras válidas por dupla",
        "trafico_principal": f"gap < {TRAFFIC_GAP_S} s",
        "gap_companero_s": TEAMMATE_GAP_S,
        "gap_companero": "no medido: el canal dice el auto de adelante, no la distancia al compañero salvo que sea ese auto",
        "circuito": circuits,
        "offline_bloqueado": list(OFFLINE_MISSES),
        "huecos_en_ventana": "no medido: sin mapa de curvas en la caché",
        "matriz_867": "no reconstruida: get_circuit_info pide api.multiviewer.app y el modo offline no tiene esa respuesta",
        "efectos_por_zona": None,
        "control_negativo_features": None,
        "mde_metros": None,
    }
    pairs.to_csv(out / "vueltas_pareadas.csv", index=False)
    filters.to_csv(out / "filtros.csv", index=False)
    traffic.to_csv(out / "trafico.csv", index=False)
    gaps_frame.to_csv(out / "huecos.csv", index=False)
    (out / "piloto.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"laps": laps, "pairs": pairs, "filters": filters, "traffic": traffic, "gaps": gaps_frame, "meta": payload}
