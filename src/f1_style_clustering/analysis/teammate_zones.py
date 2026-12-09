"""Zone features for the Hungary and Italy pilot, from the saved API responses.

Traffic stays the pre-registered whole-lap minimum. This module does not
recompute that. It reads the lap table the pilot already wrote and adds the
circuit map, the style features, and the contrast.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional

import numpy as np
import pandas as pd

from ..config import load_circuit_config, load_config
from ..data.filters import filter_canonical_laps
from ..data.loader import prepare_lap_telemetry
from ..features.aggregators import (
    CORE_STYLE_FEATURES,
    assign_missing_typologies,
    extract_style_features_from_telemetry,
)
from ..features.zoi import (
    extract_circuit_zones,
    get_corner_fragments,
    in_distance_window,
    infer_track_length,
)
from ..season import season_exclude_columns
from .external_api import local_api
from .teammate_cache import zones_keeping_duplicate_numbers
from .teammate_contrast import (
    ALPHA,
    CONFIRMATORY_CELLS,
    MER,
    TRAFFIC_GAP_S,
    _eligible_laps,
    _pair_zone_deltas,
    analyze_season,
    classify_status,
    even_odd_deltas,
    match_laps,
    minimum_detectable_effect,
    residual_sigma,
    signflip_pvalue,
    stint_signflip_pvalue,
)
from .teammate_pilot import load_offline_session, unique_session_gaps

EXIT_FEATURES = ("throttle_attack", "full_throttle_frac")
SHORT_EXIT_MAX = 3
RACES = (
    ("Italia", "Italian Grand Prix", "2025-09-07", 16, "key_corners"),
    ("Hungría", "Hungarian Grand Prix", "2025-08-03", 14, "numero_y_distancia"),
)


def mark_short_exits(frame: pd.DataFrame, maximum: int = SHORT_EXIT_MAX) -> pd.DataFrame:
    """Exit features with 0 to ``maximum`` samples stay missing. No fill-in."""
    out = frame.copy()
    if "n_exit" not in out.columns:
        return out
    short = pd.to_numeric(out["n_exit"], errors="coerce").fillna(0) <= int(maximum)
    for column in EXIT_FEATURES:
        if column in out.columns:
            out.loc[short, column] = np.nan
    out["salida_no_estimable"] = short.to_numpy()
    return out


def column_saturation(frame: pd.DataFrame) -> pd.DataFrame:
    """Modal share and IQR of each style column on the wide lap matrix."""
    rows = []
    if frame is None or frame.empty:
        return pd.DataFrame(rows)
    for column in frame.columns:
        if "__" not in str(column):
            continue
        values = pd.to_numeric(frame[column], errors="coerce").dropna()
        if values.empty:
            continue
        share = float(values.value_counts(normalize=True).iloc[0])
        iqr = float(values.quantile(0.75) - values.quantile(0.25))
        rows.append(
            {
                "columna": column,
                "n": int(values.size),
                "fraccion_modal": share,
                "iqr": iqr,
                "degenerada_95": bool(share >= 0.95 or iqr == 0.0),
            }
        )
    return pd.DataFrame(rows)


def _gap_starts(frame: pd.DataFrame, threshold: float) -> np.ndarray:
    if frame is None or frame.empty or "SessionTime" not in frame.columns:
        return np.asarray([])
    seconds = frame["SessionTime"].dt.total_seconds().to_numpy(dtype=float)
    order = np.argsort(seconds)
    seconds = seconds[order]
    ok = np.isfinite(seconds)
    seconds = seconds[ok]
    if seconds.size < 2:
        return np.asarray([])
    delta = np.diff(seconds)
    return np.round(seconds[:-1][delta > float(threshold)], 1)


def gaps_inside_zones(session, zones: Dict[str, dict], threshold: float = 1.0) -> dict:
    """How many session-clock holes longer than ``threshold`` start inside a zone."""
    from fastf1.core import Telemetry

    n_gaps = unique_session_gaps(session.car_data, threshold)
    if not session.car_data:
        return {"n_huecos": n_gaps, "n_en_ventana": 0, "error": "sin_car_data"}
    sample = next(iter(session.car_data.values()))
    telemetry = sample if isinstance(sample, Telemetry) else Telemetry(sample)
    if "Distance" not in telemetry.columns:
        telemetry = telemetry.add_distance()
    seconds = telemetry["SessionTime"].dt.total_seconds().to_numpy(dtype=float)
    distance = pd.to_numeric(telemetry["Distance"], errors="coerce").to_numpy(dtype=float)
    starts = _gap_starts(sample, threshold)
    inside = 0
    for start in starts:
        at = np.where(np.isfinite(seconds) & (seconds <= float(start) + 1e-6))[0]
        if at.size == 0 or not np.isfinite(distance[at[-1]]):
            continue
        place = float(distance[at[-1]])
        # add_distance on the whole session keeps growing. A zone window is
        # one lap, so a coordinate past the first lap is not inside it.
        length = None
        for zone in zones.values():
            if zone.get("track_length"):
                length = float(zone["track_length"])
                break
        if length and length > 0 and place > length:
            continue
        for zone in zones.values():
            length = zone.get("track_length")
            hit = False
            for name in ("braking", "apex", "exit"):
                window = zone.get(name)
                if not window:
                    continue
                if bool(in_distance_window(place, float(window[0]), float(window[1]), length)):
                    hit = True
                    break
            if hit:
                inside += 1
                break
    return {"n_huecos": int(n_gaps), "n_en_ventana": int(inside)}


def _driver_abbr(session, code: str) -> str:
    try:
        info = session.get_driver(code)
        if "Abbreviation" in info and info["Abbreviation"]:
            return str(info["Abbreviation"])
    except Exception:
        pass
    return str(code)


def extract_zone_rows(session, zones: Dict[str, dict], race: str, circuit_config: dict) -> pd.DataFrame:
    """One row per canonical lap and zone. Same feature functions as the season matrix."""
    records: List[dict] = []
    n_done = 0
    for code in list(session.drivers):
        abbr = _driver_abbr(session, code)
        driver_laps = filter_canonical_laps(session, driver=abbr)
        if driver_laps is None or getattr(driver_laps, "empty", True):
            continue
        team = ""
        if "Team" in driver_laps.columns and len(driver_laps):
            team = str(driver_laps["Team"].iloc[0])
        for _, lap in driver_laps.iterlaps():
            telemetry = prepare_lap_telemetry(lap)
            n_done += 1
            if n_done % 200 == 0:
                print(f"  {race}: {n_done} vueltas", file=sys.stderr)
            if telemetry is None or telemetry.empty:
                continue
            rows = extract_style_features_from_telemetry(
                telemetry, zones, include_throttle_onset=False
            )
            lap_number = int(lap["LapNumber"])
            for row in rows:
                name = row["corner"]
                fragments = get_corner_fragments(telemetry, zones[name])
                row["n_exit"] = 0 if zones[name].get("salida_no_estimable") else int(len(fragments["exit"]))
                row["n_samples"] = int(
                    len(fragments["braking"]) + len(fragments["apex"]) + len(fragments["exit"])
                )
                row["race"] = race
                row["driver"] = abbr
                row["team"] = team
                row["lap"] = lap_number
                records.append(row)
    if not records:
        return pd.DataFrame()
    long_df = assign_missing_typologies(pd.DataFrame(records), circuit_config=circuit_config)
    if "corner_number" in long_df.columns:
        long_df["corner_number"] = long_df["corner_number"].map(_plain_number)
    return long_df


def _plain_number(value):
    if isinstance(value, (list, tuple)):
        return value[0] if value else pd.NA
    return value


def _zones_for(session, kind: str, circuit_config: dict) -> Dict[str, dict]:
    if kind == "key_corners":
        return extract_circuit_zones(session, circuit_config=circuit_config)
    info = session.get_circuit_info()
    corners = info.corners.copy()
    length = infer_track_length(session)
    # Repeated FastF1 numbers stay two zones. The pre-registration forbids collapsing them.
    return zones_keeping_duplicate_numbers(corners, track_length=length)


def _lap_frame(session, race: str, saved: pd.DataFrame) -> pd.DataFrame:
    """Every lap, with the already measured whole-lap gaps merged on."""
    saved_race = saved.loc[saved["race"].astype(str) == race].copy()
    saved_race["lap"] = pd.to_numeric(saved_race["lap"], errors="coerce")
    rows = []
    for _, lap in session.laps.iterlaps():
        lap_number = int(lap["LapNumber"])
        abbr = str(lap["Driver"])
        pit = pd.notna(lap.get("PitInTime")) or pd.notna(lap.get("PitOutTime"))
        lap_time = lap.get("LapTime")
        try:
            seconds = float(lap_time.total_seconds()) if pd.notna(lap_time) else float("nan")
        except AttributeError:
            seconds = float("nan")
        speed = lap.get("SpeedST")
        try:
            speed_value = float(speed)
        except (TypeError, ValueError):
            speed_value = float("nan")
        rows.append(
            {
                "race": race,
                "driver": abbr,
                "team": str(lap.get("Team") or ""),
                "lap": lap_number,
                "compound": lap.get("Compound"),
                "tyre_life": lap.get("TyreLife"),
                "stint": lap.get("Stint"),
                "lap_time": seconds,
                "track_status": lap.get("TrackStatus"),
                "pit": bool(pit),
                "deleted": lap.get("Deleted"),
                "accurate": lap.get("IsAccurate"),
                "speed_trap": speed_value,
            }
        )
    frame = pd.DataFrame(rows)
    gaps = saved_race[["driver", "lap", "gap_ahead_s", "gap_teammate_s", "ahead_min_m", "nearest_end_m"]]
    return frame.merge(gaps, on=["driver", "lap"], how="left")


def _entries(session, race: str) -> pd.DataFrame:
    results = session.results
    rows = []
    for _, row in results.iterrows():
        status = row.get("Status")
        laps = row.get("Laps")
        try:
            n_laps = int(laps) if pd.notna(laps) else 0
        except (TypeError, ValueError):
            n_laps = 0
        rows.append(
            {
                "race": race,
                "team": str(row.get("TeamName") or ""),
                "driver": str(row.get("Abbreviation") or ""),
                "status": "" if status is None or (isinstance(status, float) and not np.isfinite(status)) else str(status),
                "n_laps": n_laps,
            }
        )
    return pd.DataFrame(rows)


def _status_motivo(entries: pd.DataFrame, driver_a: str, driver_b: str, race: str) -> str:
    piece = entries.loc[
        (entries["race"] == race) & (entries["driver"].isin([driver_a, driver_b]))
    ]
    kinds = {
        row["driver"]: classify_status(row["status"], row["n_laps"]) for _, row in piece.iterrows()
    }
    if kinds.get(driver_a) == "dns" or kinds.get(driver_b) == "dns":
        return "dns"
    if kinds.get(driver_a) == "dnf" or kinds.get(driver_b) == "dnf":
        return "dnf"
    return ""


def _stint_mde(cell: pd.DataFrame, feature: str) -> dict:
    """MDE of the stint sign-flip. The season sign-flip needs two races."""
    sigma = residual_sigma(cell["delta"], cell["race"]) if not cell.empty else float("nan")
    sizes: List[List[int]] = []
    if not cell.empty:
        for (_, _), group in cell.groupby(["race", "stint"], sort=True):
            sizes.append([int(len(group))])
    measured = minimum_detectable_effect(sizes, sigma, MER[feature])
    return {
        "sigma_m": measured["sigma"],
        "mde_stint_m": measured["mde"],
        "n_stints": int(len(sizes)),
        "mer_m": MER[feature],
    }


def _brake_cells(zones: pd.DataFrame, laps: pd.DataFrame, entries: pd.DataFrame) -> pd.DataFrame:
    """Residual SD and stint MDE for brake point, before the effect table is used."""
    eligible, _ = _eligible_laps(laps, TRAFFIC_GAP_S)
    rows = []
    pairs = entries.groupby(["race", "team"])
    seen = set()
    for (race, team), group in pairs:
        drivers = sorted(group["driver"].astype(str).unique())
        if len(drivers) < 2:
            continue
        driver_a, driver_b = drivers[0], drivers[1]
        key = (str(race), str(team), driver_a, driver_b)
        if key in seen:
            continue
        seen.add(key)
        race_laps = eligible.loc[
            (eligible["race"].astype(str) == race)
            & (eligible["driver"].astype(str).isin([driver_a, driver_b]))
        ]
        matched = match_laps(race_laps)
        deltas = _pair_zone_deltas(matched, zones.loc[zones["race"].astype(str) == race], driver_a, driver_b)
        if deltas.empty:
            continue
        deltas["race"] = race
        for typology in ("slow", "medium"):
            cell = deltas.loc[
                (deltas["feature"] == "brake_point_rel") & (deltas["typology"] == typology)
            ]
            if cell.empty:
                continue
            measured = _stint_mde(cell, "brake_point_rel")
            rows.append(
                {
                    "team": team,
                    "driver_a": driver_a,
                    "driver_b": driver_b,
                    "race": race,
                    "tipologia": typology,
                    **measured,
                }
            )
    return pd.DataFrame(rows)


def _even_odd_table(zones: pd.DataFrame, laps: pd.DataFrame) -> pd.DataFrame:
    eligible, _ = _eligible_laps(laps, TRAFFIC_GAP_S)
    rows = []
    for (race, driver), driver_laps in eligible.groupby(["race", "driver"], sort=True):
        driver_zones = zones.loc[
            (zones["race"].astype(str) == race) & (zones["driver"].astype(str) == driver)
        ]
        if driver_zones.empty:
            continue
        for feature, typology in CONFIRMATORY_CELLS:
            if feature not in driver_zones.columns:
                continue
            piece = driver_zones.loc[driver_zones["typology"].astype(str) == typology, ["lap", feature]]
            if piece.empty:
                continue
            per_lap = piece.groupby("lap", sort=True)[feature].median()
            work = driver_laps.merge(per_lap.rename("value"), left_on="lap", right_index=True, how="inner")
            deltas = even_odd_deltas(work, work["value"])
            if deltas.empty:
                continue
            p_stint = stint_signflip_pvalue(deltas["delta"], deltas["stint"])
            p_race = signflip_pvalue(deltas.groupby("race")["delta"].median().to_numpy())
            rows.append(
                {
                    "race": race,
                    "driver": driver,
                    "feature": feature,
                    "tipologia": typology,
                    "n": int(len(deltas)),
                    "p_stint": p_stint,
                    "p_carrera": p_race,
                    "p_menor_005": bool(np.isfinite(p_stint) and p_stint < ALPHA),
                }
            )
    return pd.DataFrame(rows)


def _wide_count(session, zones, config, circuits) -> dict:
    from ..analysis.round2 import prepare_style_matrix

    prepared = prepare_style_matrix(
        session,
        config,
        circuits,
        exclude_columns=season_exclude_columns(config),
    )
    frame = prepared["frame"]
    return {
        "n": int(len(frame)) if frame is not None else 0,
        "columnas": [] if frame is None else [c for c in frame.columns if "__" in str(c)],
        "frame": frame if frame is not None else pd.DataFrame(),
        "zone_source": prepared.get("zone_source"),
        "dropna": prepared.get("dropna") or {},
    }


def rerun_contrast(cache_dir: Path, out: Path, repo: Optional[Path] = None) -> None:
    """Repeat the contrast from ``features_zona.csv``. Does not re-read telemetry."""
    import logging
    import warnings

    warnings.filterwarnings("ignore")
    logging.getLogger("f1_style_clustering").setLevel(logging.WARNING)
    try:
        import fastf1

        fastf1.set_log_level("WARNING")
    except Exception:
        pass
    repo = repo or Path(__file__).resolve().parents[3]
    zones_df = pd.read_csv(out / "features_zona.csv")
    if "zone" not in zones_df.columns:
        zones_df["zone"] = zones_df["corner"]
    saved = pd.read_csv(out / "vueltas.csv")
    lap_frames = []
    entry_frames = []
    with local_api(repo):
        for label, event, date, rnd, _kind in RACES:
            session = load_offline_session(cache_dir, event, date, rnd)
            lap_frames.append(_lap_frame(session, label, saved))
            entry_frames.append(_entries(session, label))
    laps = pd.concat(lap_frames, ignore_index=True)
    entries = pd.concat(entry_frames, ignore_index=True)
    print("MDE de frenada", file=sys.stderr)
    brake = _brake_cells(zones_df, laps, entries)
    print("contraste", file=sys.stderr)
    primary = analyze_season(entries, laps, zones_df, min_valid_races=1, degenerate_as_null=True, fit_mixed=False)
    print("sin excluir", file=sys.stderr)
    kept = analyze_season(entries, laps, zones_df, min_valid_races=1, degenerate_as_null=False, fit_mixed=False)
    for name in ("carrera", "zonas", "temporada", "mde", "duplas", "supervivencia", "perdidas"):
        primary.get(name, pd.DataFrame()).to_csv(out / f"{name}.csv", index=False)
    kept.get("temporada", pd.DataFrame()).to_csv(out / "temporada_sin_excluir.csv", index=False)
    kept.get("zonas", pd.DataFrame()).to_csv(out / "zonas_sin_excluir.csv", index=False)
    _survivors(primary.get("temporada", pd.DataFrame())).to_csv(out / "sobreviven_bh.csv", index=False)
    brake.to_csv(out / "mde_frenada.csv", index=False)
    _refresh_pair_status(out, entries, saved)


def run_zone_pilot(cache_dir: Path, out: Path, repo: Optional[Path] = None) -> dict:
    """Features, effects and the negative control. Reuses ``vueltas.csv`` for the gaps."""
    import logging
    import warnings

    warnings.filterwarnings("ignore")
    logging.getLogger("f1_style_clustering").setLevel(logging.WARNING)
    try:
        import fastf1

        fastf1.set_log_level("WARNING")
    except Exception:
        pass
    repo = repo or Path(__file__).resolve().parents[3]
    saved_path = out / "vueltas.csv"
    if not saved_path.is_file():
        raise FileNotFoundError(f"Falta {saved_path}. El piloto de vueltas tiene que correr antes.")
    saved = pd.read_csv(saved_path)
    config = load_config()
    circuits = load_circuit_config()
    summary: dict = {
        "umbral_relajado": "solo el minimo de 8 carreras por dupla",
        "confirmatorio": False,
        "trafico_principal": "minimo finito de DistanceToDriverAhead/(Speed/3.6) en toda la vuelta, menor que 1.5 s",
        "mapa": "data/external, respuestas del 9/12/2026",
    }
    zone_frames = []
    lap_frames = []
    entry_frames = []
    exit_rows = []
    gap_rows = []
    matrices = {}
    with local_api(repo):
        for label, event, date, rnd, kind in RACES:
            print(f"cargando {label}", file=sys.stderr)
            session = load_offline_session(cache_dir, event, date, rnd)
            zones = _zones_for(session, kind, circuits)
            print(f"  zonas {label}: {len(zones)} ({kind})", file=sys.stderr)
            long_df = extract_zone_rows(session, zones, label, circuits)
            if not long_df.empty:
                counted = (
                    long_df.groupby(["race", "corner", "corner_number"], dropna=False)["n_exit"]
                    .agg(mediana="median", n="size", ceros=lambda s: int((s == 0).sum()))
                    .reset_index()
                )
                counted["no_estimable_mediana"] = counted["mediana"] <= SHORT_EXIT_MAX
                exit_rows.append(counted)
                long_df = mark_short_exits(long_df)
                zone_frames.append(long_df)
            lap_frames.append(_lap_frame(session, label, saved))
            entry_frames.append(_entries(session, label))
            gap_rows.append({"race": label, **gaps_inside_zones(session, zones)})
            print(f"  matriz ancha {label}", file=sys.stderr)
            matrices[label] = _wide_count(session, zones, config, circuits)
    zones_df = pd.concat(zone_frames, ignore_index=True) if zone_frames else pd.DataFrame()
    if not zones_df.empty:
        zones_df["zone"] = zones_df["corner"]
    laps = pd.concat(lap_frames, ignore_index=True)
    entries = pd.concat(entry_frames, ignore_index=True)
    exits = pd.concat(exit_rows, ignore_index=True) if exit_rows else pd.DataFrame()
    print("MDE de frenada, antes de leer efectos", file=sys.stderr)
    brake = _brake_cells(zones_df, laps, entries)
    print("contraste", file=sys.stderr)
    primary = analyze_season(
        entries,
        laps,
        zones_df,
        min_valid_races=1,
        degenerate_as_null=True,
        fit_mixed=False,
    )
    print("sensibilidad sin anular degeneradas", file=sys.stderr)
    kept = analyze_season(
        entries,
        laps,
        zones_df,
        min_valid_races=1,
        degenerate_as_null=False,
        fit_mixed=False,
    )
    control = _even_odd_table(zones_df, laps)
    out.mkdir(parents=True, exist_ok=True)
    _write(out, zones_df, exits, gap_rows, matrices, brake, primary, kept, control, entries, saved)
    summary["matrices"] = {
        race: {"n": item["n"], "n_columnas": len(item["columnas"]), "zone_source": item["zone_source"]}
        for race, item in matrices.items()
    }
    summary["huecos"] = gap_rows
    n_alarm = int(control["p_menor_005"].sum()) if not control.empty else 0
    summary["control_negativo"] = {
        "n_celdas": int(len(control)),
        "n_p_stint_menor_005": n_alarm,
        "tasa_stint": float(n_alarm / len(control)) if len(control) else None,
    }
    (out / "zonas_resumen.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return summary


def _survivors(temporada: pd.DataFrame) -> pd.DataFrame:
    if temporada is None or temporada.empty or "q_FDR" not in temporada.columns:
        return pd.DataFrame()
    work = temporada.loc[temporada["rol"] == "principal"].copy()
    q = pd.to_numeric(work["q_FDR"], errors="coerce")
    return work.loc[q < ALPHA]


def _write(out, zones_df, exits, gap_rows, matrices, brake, primary, kept, control, entries, saved) -> None:
    exits.to_csv(out / "ventanas_salida.csv", index=False)
    pd.DataFrame(gap_rows).to_csv(out / "huecos_en_curva.csv", index=False)
    brake.to_csv(out / "mde_frenada.csv", index=False)
    control.to_csv(out / "control_negativo_zonas.csv", index=False)
    for name in ("carrera", "zonas", "temporada", "mde", "duplas", "supervivencia", "perdidas"):
        frame = primary.get(name, pd.DataFrame())
        frame.to_csv(out / f"{name}.csv", index=False)
    kept.get("temporada", pd.DataFrame()).to_csv(out / "temporada_sin_excluir.csv", index=False)
    kept.get("zonas", pd.DataFrame()).to_csv(out / "zonas_sin_excluir.csv", index=False)
    _survivors(primary.get("temporada", pd.DataFrame())).to_csv(out / "sobreviven_bh.csv", index=False)
    flags = []
    for race, item in matrices.items():
        piece = column_saturation(item["frame"])
        if not piece.empty:
            piece.insert(0, "race", race)
            flags.append(piece)
        n_dropped = len((item.get("dropna") or {}).get("dropped_laps") or [])
        (out / f"matriz_{race.lower()}.json").write_text(
            json.dumps(
                {"n": item["n"], "n_dropna": n_dropped, "columnas": item["columnas"], "zone_source": item["zone_source"]},
                indent=2,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    saturation = pd.concat(flags, ignore_index=True) if flags else pd.DataFrame()
    saturation.to_csv(out / "columnas_degeneradas.csv", index=False)
    _refresh_pair_status(out, entries, saved)
    # The long zone table is large. Keep the per-lap rows; they are the audit trail.
    keep = [
        "race", "driver", "lap", "corner", "corner_number", "typology", "n_samples", "n_exit",
        "salida_no_estimable", *CORE_STYLE_FEATURES,
    ]
    present = [c for c in keep if c in zones_df.columns]
    zones_df[present].to_csv(out / "features_zona.csv", index=False)


def _refresh_pair_status(out: Path, entries: pd.DataFrame, saved: pd.DataFrame) -> None:
    path = out / "vueltas_pareadas.csv"
    if not path.is_file():
        return
    pairs = pd.read_csv(path)
    motivos = []
    for _, row in pairs.iterrows():
        status = _status_motivo(entries, str(row["driver_a"]), str(row["driver_b"]), str(row["race"]))
        if status:
            motivos.append(status)
        else:
            current = row.get("motivo")
            motivos.append("" if pd.isna(current) or current in {"dnf_proxy"} else current)
    pairs["motivo"] = motivos
    pairs["status_fuente"] = "jolpica_2025_12_09"
    pairs.to_csv(path, index=False)


def corner_numbers(zones: Iterable[dict]) -> List[int]:
    numbers = []
    for zone in zones:
        number = zone.get("corner_number")
        if number is None:
            continue
        try:
            numbers.append(int(number))
        except (TypeError, ValueError):
            continue
    return numbers
