"""Sesión de FastF1 armada sólo con el export TracingInsights-Archive, sin livetiming.

El export guarda ``Lap.get_telemetry()``: las muestras de ``car_data`` intercaladas
con muestras de posición, donde velocidad, rpm y acelerador salen interpolados. El
canal del auto trae enteros en esas tres columnas, así que quedarse con las filas
enteras devuelve el muestreo original (mediana 0,24 s). La sesión que sale de acá
responde a ``Lap.get_car_data().add_distance()``, que es lo que lee el pipeline.

Los límites de vuelta (primera y última muestra) pueden diferir en una muestra de la
carga oficial. Sólo se leen los JSON; las carpetas de caché del export no se tocan.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
from fastf1.core import Laps, Session, Telemetry

from openf1_session import _Circuit, load_archive_laps, load_corners, load_driver_table

TRAFFIC_GAP_S = 1.5


def car_samples(tel: dict) -> pd.DataFrame:
    """Filas de ``car_data`` dentro de un ``tel`` del export."""
    frame = pd.DataFrame({k: pd.to_numeric(pd.Series(tel[k]), errors="coerce")
                          for k in ("time", "rpm", "speed", "gear", "throttle", "brake", "drs")})
    whole = frame[["rpm", "speed", "throttle"]]
    keep = whole.notna().all(axis=1) & ((whole - whole.round()).abs() < 1e-9).all(axis=1)
    return frame[keep & frame["time"].notna()].drop_duplicates("time").sort_values("time")


def traffic_share(tel: dict) -> float:
    """Fracción de muestras a menos de 1,5 s del auto de adelante. Sin auto adelante es 0."""
    gap = pd.to_numeric(pd.Series(tel.get("DistanceToDriverAhead")), errors="coerce")
    speed = pd.to_numeric(pd.Series(tel["speed"]), errors="coerce") / 3.6
    ahead = pd.Series(tel.get("DriverAhead")).astype(str).ne("None")
    if len(gap) != len(speed) or not len(gap):
        return float("nan")
    return float(((gap / speed.where(speed > 0)) < TRAFFIC_GAP_S).where(ahead, False).mean())


def invalid_throttle_share(tel: dict) -> float:
    """Fracción de muestras con acelerador por encima de 100. El 104 es el código de dato inválido."""
    return float((pd.to_numeric(pd.Series(tel["throttle"]), errors="coerce") > 100.5).mean())


def build_archive_session(event_name: str, archive_root: Path, year: int = 2025,
                          session: Optional[Session] = None) -> Session:
    """``Session`` de carrera con vueltas, resultados, curvas y ``car_data`` del export."""
    race_dir = Path(archive_root) / event_name / "Race"
    if not (race_dir / "corners.json").is_file():
        raise FileNotFoundError(race_dir / "corners.json")
    if session is None:
        import fastf1 as ff1

        session = ff1.get_session(year, event_name, "R")
    laps = load_archive_laps(race_dir)
    results = load_driver_table(race_dir)
    t0 = pd.Timestamp(f"{year}-01-01")
    channels, shares = {}, []
    for number, own in laps.groupby("DriverNumber", sort=False):
        parts = []
        for _, lap in own.sort_values("LapNumber").iterrows():
            path = race_dir / lap["Driver"] / f"{int(lap['LapNumber'])}_tel.json"
            if not path.is_file() or pd.isna(lap["LapStartTime"]):
                continue
            tel = json.loads(path.read_text(encoding="utf-8")).get("tel")
            if not isinstance(tel, dict) or not tel.get("time"):
                continue
            shares.append((lap["Driver"], int(lap["LapNumber"]), traffic_share(tel), invalid_throttle_share(tel)))
            part = car_samples(tel)
            part["session_time"] = lap["LapStartTime"] + pd.to_timedelta(part["time"], unit="s")
            parts.append(part)
        if not parts:
            continue
        frame = pd.concat(parts).drop_duplicates("session_time").sort_values("session_time")
        stamp = frame["session_time"].to_numpy()
        channels[str(number)] = Telemetry(
            {
                "Date": t0 + pd.TimedeltaIndex(stamp),
                "SessionTime": stamp,
                "Time": stamp,
                "Speed": frame["speed"].to_numpy(float),
                "RPM": frame["rpm"].to_numpy(float),
                "nGear": frame["gear"].to_numpy(int),
                "Throttle": frame["throttle"].to_numpy(float),
                "Brake": frame["brake"].to_numpy(float) > 0,
                "DRS": frame["drs"].fillna(0).to_numpy(int),
                "Source": np.repeat("car", len(frame)),
            },
            session=session,
            driver=str(number),
        ).reset_index(drop=True)
    session._t0_date = t0
    session._results = results
    session._car_data = channels
    session._laps = Laps(laps, session=session)
    corners = load_corners(race_dir)
    session.get_circuit_info = lambda: _Circuit(corners)
    session.traffic = pd.DataFrame(shares, columns=["Driver", "LapNumber", "traffic_share", "invalid_share"])
    return session
