#!/usr/bin/env python
"""Una curva de ejemplo por dupla: qué hace cada piloto metro a metro. Es ilustración, no prueba.

    python scripts/huella_ejemplos_2025.py --archive /ruta/2025

La carrera y la curva no se eligen a ojo: son las que tienen la diferencia más cercana
a la mediana de la dupla en su columna principal, entre las que conservan el signo. Sólo
entran curvas reales (``sensibilidad_zonas.csv``, que arma ``huella_sensibilidad_2025.py``).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MPLBACKEND", "Agg")
_ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(_ROOT / "src"), str(_ROOT / "scripts")]

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from archive_session import build_archive_session
from f1_style_clustering.config import load_circuit_config
from f1_style_clustering.data.filters import filter_canonical_laps
from f1_style_clustering.data.loader import prepare_lap_telemetry
from f1_style_clustering.features.aggregators import assign_missing_typologies, extract_style_features_from_telemetry
from f1_style_clustering.features.zoi import extract_circuit_zones, resolve_selected_corners
from f1_style_clustering.season import event_slug
from huella_temporada_2025 import OUT, load_races

EXAMPLES = {("BEA", "OCO"): "medium__trail_brake_frac", ("ALO", "STR"): "medium__coast_frac",
            ("HAM", "LEC"): "slow__brake_point_rel", ("TSU", "VER"): "medium__apex_speed_rel"}
STEP_M = 2.0
COLOURS = ("#2a78d6", "#eb6834")
INK, MUTED, GRID = "#0b0b0b", "#52514e", "#e1e0d9"


def typical_race(pair, column: str) -> str:
    """La carrera con la diferencia más cercana a la mediana de la dupla, con 15 vueltas por piloto."""
    gaps = {}
    for name, frame in load_races().items():
        sides = [frame.loc[frame["Driver"] == d, column] if column in frame else [] for d in pair]
        if min(map(len, sides)) >= 15:
            gaps[name] = sides[0].median() - sides[1].median()
    gaps = pd.Series(gaps)
    return str((gaps - gaps.median()).abs().idxmin())


def lap_in_zone(telemetry, start: float, length: float, track: float, grid) -> dict:
    """Canales y tiempo de una vuelta sobre metros desde el inicio de la zona."""
    along = (telemetry["Distance"].to_numpy(float) - start) % track
    along = np.where(along > track - 60, along - track, along)
    near = (along > -60) & (along < length + 60)
    order = np.argsort(along[near])
    x = along[near][order]
    if len(x) < 5 or x[0] > 0 or x[-1] < length:
        return {}
    channel = {c: telemetry[c].to_numpy(float)[near][order] for c in ("Speed", "Throttle", "Brake")}
    speed = np.interp(grid, x, channel["Speed"])
    return {"Speed": speed, "Throttle": np.interp(grid, x, channel["Throttle"]),
            "Brake": np.interp(grid, x, channel["Brake"]) > 0.5,
            "seconds": float(np.trapezoid(3.6 / np.maximum(speed, 1.0), grid))}


def collect(job) -> dict:
    pair, column, archive = job
    race = typical_race(pair, column)
    event = next(p.parent.name for p in archive.glob("*/Race") if event_slug(p.parent.name) == race)
    session, circuits = build_archive_session(event, archive), load_circuit_config()
    selected, _ = resolve_selected_corners(session, circuits)
    zones = extract_circuit_zones(session, circuit_config=circuits, selected_corners=selected)
    typology, metric = column.split("__")
    used = pd.read_csv(OUT / f"vueltas_{race}.csv")
    laps, rows = {}, []
    for driver in pair:
        wanted = set(used.loc[used["Driver"] == driver, "LapNumber"].astype(int))
        for _, lap in filter_canonical_laps(session, driver=driver).iterlaps():
            if int(lap["LapNumber"]) not in wanted:
                continue
            telemetry = prepare_lap_telemetry(lap)
            laps.setdefault(driver, []).append(telemetry)
            rows += [{"Driver": driver, **r} for r in extract_style_features_from_telemetry(telemetry, zones)]
    table = assign_missing_typologies(pd.DataFrame(rows), circuit_config=circuits)
    table = table[table["typology"] == typology]
    medians = table.groupby(["corner", "Driver"])[metric].median().unstack()
    gap = (medians[pair[0]] - medians[pair[1]]).dropna()
    whole = used.groupby("Driver")[column].median()
    target = whole[pair[0]] - whole[pair[1]]
    real = pd.read_csv(OUT / "sensibilidad_zonas.csv").query("carrera == @race and curva_real")["corner"]
    gap = gap[(np.sign(gap) == np.sign(target)) & gap.index.isin(real)]
    corner = str((gap - target).abs().idxmin())
    zone = zones[corner]
    track, start = float(zone["track_length"]), float(zone["braking"][0])
    length = (float(zone["exit"][1]) - start) % track
    grid = np.arange(0.0, length + STEP_M, STEP_M)
    traces = {d: [t for t in (lap_in_zone(tel, start, length, track, grid) for tel in laps[d]) if t] for d in pair}
    out = {"dupla": "-".join(pair), "columna": column, "carrera": event, "curva": corner,
           "diferencia_en_la_curva": float(gap[corner]), "diferencia_en_la_carrera": float(target),
           "apice_m": float((zone["apex_distance"] - start) % track), "zona_apice_m": [float((v - start) % track) for v in zone["apex"]],
           "grid": grid.tolist(), "pilotos": {}}
    for driver, own in traces.items():
        speed = np.array([t["Speed"] for t in own])
        out["pilotos"][driver] = {
            "vueltas": len(own), "velocidad": np.median(speed, axis=0).round(2).tolist(),
            "freno": np.mean([t["Brake"] for t in own], axis=0).round(3).tolist(),
            "acelerador": np.median([t["Throttle"] for t in own], axis=0).round(2).tolist(),
            "segundos": float(np.median([t["seconds"] for t in own])), "minima": float(np.median(speed.min(axis=1)))}
    return out


def draw(example: dict, path: Path) -> None:
    grid = np.asarray(example["grid"]) - example["apice_m"]
    fig, axes = plt.subplots(3, 1, figsize=(8, 7.4), sharex=True, height_ratios=[1.5, 1, 1], facecolor="#fcfcfb")
    panels = [("velocidad", "Velocidad mediana (km/h)", 1), ("freno", "Vueltas con freno (%)", 100), ("acelerador", "Acelerador mediano (%)", 1)]
    for ax, (key, title, factor) in zip(axes, panels):
        ax.axvspan(*(np.asarray(example["zona_apice_m"]) - example["apice_m"]), color="#f0efec", lw=0)
        for colour, (driver, own) in zip(COLOURS, example["pilotos"].items()):
            ax.plot(grid, np.asarray(own[key]) * factor, color=colour, lw=2, label=f"{driver} ({own['vueltas']} vueltas)")
        ax.set_title(title, loc="left", fontsize=10, color=MUTED)
        ax.set_facecolor("#fcfcfb")
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color("#c3c2b7")
        ax.tick_params(colors=MUTED, length=0)
    axes[1].set_ylim(-3, 103)
    axes[2].set_ylim(-3, 103)
    axes[2].set_xlabel("Metros desde el ápice oficial (banda gris: zona de ápice)", color=MUTED)
    fig.suptitle(f"{example['dupla'].replace('-', ' y ')}: {example['carrera']}, {example['curva']}", x=0.075, ha="left", color=INK, fontsize=13)
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.065, 0.955), ncols=2, frameon=False, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    archive = parser.parse_args().archive
    with ProcessPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
        examples = list(pool.map(collect, [(pair, column, archive) for pair, column in EXAMPLES.items()]))
    for example in examples:
        draw(example, OUT / f"ejemplo_{example['dupla'].lower().replace('-', '_')}.png")
        print({k: v for k, v in example.items() if k not in ("grid", "pilotos")})
        print({d: {k: round(v, 3) for k, v in own.items() if not isinstance(v, list)} for d, own in example["pilotos"].items()})
    (OUT / "ejemplos.json").write_text(json.dumps(examples, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
