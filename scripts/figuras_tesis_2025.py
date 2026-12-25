#!/usr/bin/env python
"""Figuras 5.1, 5.2, 5.3, 5.5 y 5.10 de la tesis, dibujadas con las tablas versionadas.

    python scripts/figuras_tesis_2025.py --salida /ruta/figuras

No mide nada. Las 5.6 a 5.9 salen de ``huella_ejemplos_2025.py``. La 5.4 es la huella confirmatoria.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap

DOCS = Path(__file__).resolve().parents[1] / "docs"
HUELLA = Path(os.environ.get("HUELLA_DIR", DOCS / "zonas_corregidas_2025" / "huella"))
PAPER, INK, MUTED, GRID, AXIS = "#fcfcfb", "#0b0b0b", "#52514e", "#e1e0d9", "#c3c2b7"
SCALE = LinearSegmentedColormap.from_list("d", ["#1a5aad", "#86b6ef", "#eeeeec", "#f0a184", "#b9401a"])
MARKS = [("o", "#2a78d6"), ("s", "#eb6834"), ("^", "#1baf7a"), ("D", "#8a5cc2"), ("v", "#b58900"), ("P", "#52514e")]
FAMILIES = [("Rodar sin\npedales", "coast_frac", "LMR"), ("Freno\nsostenido", "trail_brake_frac", "LMR"),
            ("Punto de\nfrenada", "brake_point_rel", "LM"), ("Velocidad\nde ápice", "apex_speed_rel", "LMR"),
            ("Acelerador\na fondo", "full_throttle_frac", "LMR"), ("Rapidez al\nacelerar", "throttle_attack", "LM")]
CORNER = {"L": "slow__", "M": "medium__", "R": "fast__"}
LONG = {"coast_frac": "Rodar sin freno ni acelerador", "trail_brake_frac": "Freno sostenido cerca del ápice", "brake_point_rel": "Punto de frenada",
        "apex_speed_rel": "Velocidad de ápice", "full_throttle_frac": "Acelerador a fondo en la salida", "throttle_attack": "Rapidez al abrir el acelerador"}
NAMES = {"TSU": "Tsunoda", "VER": "Verstappen", "ALO": "Alonso", "STR": "Stroll", "BEA": "Bearman", "OCO": "Ocon", "HAM": "Hamilton", "LEC": "Leclerc",
         "ALB": "Albon", "SAI": "Sainz", "COL": "Colapinto", "GAS": "Gasly", "BOR": "Bortoleto", "HUL": "Hülkenberg", "HAD": "Hadjar", "LAW": "Lawson",
         "NOR": "Norris", "PIA": "Piastri", "ANT": "Antonelli", "RUS": "Russell"}
comma = lambda v, d=2: f"{v:.{d}f}".replace(".", ",")


def short(team: str) -> str:
    return {"Red Bull Racing": "Red Bull", "Haas F1 Team": "Haas"}.get(team, team)


def heatmap(ax, rows, value, limit, dots=None):
    """``rows``: (etiqueta, clave, altura). Devuelve el borde derecho."""
    x, bottom = 0.0, max(y for *_, y in rows)
    for title, metric, corners in FAMILIES:
        left = x
        for corner in corners:
            column = CORNER[corner] + metric
            for _, key, y in rows:
                v = value(key, column)
                if v is None or not np.isfinite(v):
                    ax.text(x + 0.5, y, "s/d", ha="center", va="center", color="#898781", fontsize=8.5)
                    continue
                ax.add_patch(plt.Rectangle((x + 0.02, y - 0.47), 0.96, 0.94, color=SCALE((np.clip(v, -limit, limit) + limit) / (2 * limit)), lw=0))
                if dots and dots(key, column):
                    ax.plot(x + 0.5, y, "o", ms=5.5, color="white" if abs(v) > 0.75 * limit else INK)
            ax.text(x + 0.5, bottom + 0.78, corner, ha="center", va="center")
            x += 1
        ax.text((left + x) / 2, -0.75, title, ha="center", va="bottom")
        x += 0.18
    for label, _, y in rows:
        ax.text(-0.12, y, label, ha="right", va="center")
    return x


def bar(fig, ax, limit, ticks, label):
    colours = fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(-limit, limit), SCALE), ax=ax, orientation="horizontal", fraction=0.03, pad=0.02, aspect=45)
    colours.outline.set_visible(False)
    colours.set_ticks(ticks, labels=[f"{t:g}".replace(".", ",").replace("-", "−") for t in ticks])
    colours.set_label(label, color=MUTED)


def profiles() -> tuple[pd.DataFrame, pd.DataFrame, list]:
    table = pd.read_csv(DOCS / "perfiles_pilotos_2025" / "perfiles.csv").set_index("Driver")
    cols = [c for c in table if "__" in c]
    z = (table[cols] - table[cols].mean()) / table[cols].std(ddof=0)
    groups = [list(g.sort_values("Team", key=lambda s: s.map(short)).index) for _, g in table.groupby("grupo_descriptivo")]
    return table, z, sorted(groups, key=len, reverse=True)


def figure_51(out: Path) -> None:
    table, z, groups = profiles()
    rows, y, middles = [], 0.0, []
    for group in groups:
        middles.append(y + (len(group) - 1) / 2)
        for driver in group:
            rows.append((f"{driver}  {short(table.loc[driver, 'Team'])}", driver, y))
            y += 1
        y += 0.65
    fig, ax = plt.subplots(figsize=(9.6, 8))
    right = heatmap(ax, rows, lambda d, c: z.loc[d, c], 2.5)
    for i, middle in enumerate(middles, 1):
        ax.text(right + 0.2, middle, f"Grupo {i}", rotation=270, va="center", ha="center", color=MUTED)
    last = rows[-1][2]
    ax.set(xlim=(-0.1, right + 0.4), ylim=(last + 1.95, -1.9))
    ax.axis("off")
    ax.text(right / 2, last + 1.6, "Tipo de curva: L lenta, M media, R rápida", ha="center", va="center", color=MUTED)
    bar(fig, ax, 2.5, [-2, -1, 0, 1, 2], "Desvíos respecto de la media de los 20 pilotos")
    fig.savefig(out / "fig51.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def figure_52(out: Path) -> None:
    table, z, groups = profiles()
    u, s, _ = np.linalg.svd(z.to_numpy(), full_matrices=False)
    share = s**2 / (s**2).sum()
    points = pd.DataFrame((u * s)[:, :2], index=z.index)
    if points.loc["STR", 0] > 0:
        points[0] *= -1
    if points.loc["VER", 1] < 0:
        points[1] *= -1
    fig, ax = plt.subplots(figsize=(8.4, 6.4))
    ax.grid(color=GRID)
    ax.set_axisbelow(True)
    for i, (_, mates) in enumerate(table.groupby("Team")):
        ax.plot(*points.loc[mates.index].to_numpy().T, color="#898781", lw=1.8, zorder=2, label=None if i else "Compañeros de equipo")
    for i, group in enumerate(groups):
        ax.scatter(*points.loc[group].to_numpy().T, marker=MARKS[i][0], c=MARKS[i][1], s=75, edgecolor=PAPER, lw=1.2, zorder=3, label=f"Grupo {i + 1}")
    # Cada nombre va del lado con más aire: lejos de su compañero y de los pilotos vecinos.
    values, spots = points.to_numpy(), [(8, 7), (8, -13), (-32, 7), (-32, -13), (9, -4), (-34, -4), (-12, 11), (-12, -18)]
    ax.margins(0.09)
    fig.canvas.draw()
    pixels = ax.transData.transform(values)
    segments = [np.linspace(*ax.transData.transform(points.loc[m.index].to_numpy()), 30) for _, m in table.groupby("Team")]
    busy = np.vstack([pixels, *segments])
    unit = fig.dpi / 72
    placed = np.empty((0, 2))
    for name, pixel in zip(points.index, pixels):
        def room(spot):
            centre = pixel + (np.array(spot) + [12, 4]) * unit
            others = np.vstack([busy, placed])
            gap = np.abs(others - centre) / (np.array([17, 9]) * unit)
            return np.minimum(gap.max(axis=1), 1.6).sum()
        spot = {"BEA": (10, 3), "HUL": (-14, 9)}.get(name) or max(spots, key=room)  # dos vecinos que se confundían
        placed = np.vstack([placed, pixel + (np.array(spot) + [[2, 4], [12, 4], [22, 4]]) * unit])
        ax.annotate(name, points.loc[name], xytext=spot, textcoords="offset points", fontsize=10.5)
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(handles[1:] + handles[:1], labels[1:] + labels[:1], ncol=len(handles), loc="lower left", bbox_to_anchor=(0, 1), frameon=False, handletextpad=0.4)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(AXIS)
    ax.tick_params(colors=MUTED, length=0)
    ax.set_xlabel(f"Componente 1 ({share[0] * 100:.0f} % de la varianza)", color=MUTED)
    ax.set_ylabel(f"Componente 2 ({share[1] * 100:.0f} %)", color=MUTED)
    fig.savefig(out / "fig52.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def figure_53(out: Path) -> None:
    folder = DOCS / "perfiles_escuderias_2025"
    traits = pd.read_csv(folder / "rasgos.csv").set_index(["equipo", "metrica"])
    teams = pd.read_csv(folder / "por_equipo.csv").set_index("equipo")["parecido_companeros"].sort_values(ascending=False)
    known = traits["diferencia"].where(traits["carreras"] >= 8)
    rows = [(short(team), team, float(i)) for i, team in enumerate(teams.index)]
    fig, ax = plt.subplots(figsize=(10.4, 5.6))
    right = heatmap(ax, rows, lambda t, c: known.get((t, c)), 1.0, lambda t, c: bool(traits["compartido"].get((t, c), False)))
    ax.text(right + 1.05, -0.75, "Parecido entre\ncompañeros", ha="center", va="bottom")
    for _, team, y in rows:
        ax.text(right + 1.05, y, comma(teams[team]), ha="center", va="center")
    ax.set(xlim=(-0.1, right + 2.1), ylim=(len(rows) + 0.9, -1.9))
    ax.axis("off")
    ax.text(right / 2 + 0.5, len(rows) + 0.45, "Tipo de curva: L lenta, M media, R rápida.  Punto: rasgo que comparten los dos pilotos.  s/d: pocas carreras medidas",
            ha="center", va="center", color=MUTED)
    bar(fig, ax, 1.0, [-1, -0.5, 0, 0.5, 1], "Diferencia con los otros equipos, en rangos intercuartílicos del campo")
    fig.savefig(out / "fig53.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def figure_55(out: Path) -> None:
    parts = json.loads((HUELLA / "sensibilidad_resumen.json").read_text(encoding="utf-8"))["shapley_corregido"]
    parts = pd.Series({LONG[k]: v * 100 for k, v in parts.items() if k in LONG}).sort_values()
    fig, ax = plt.subplots(figsize=(9.6, 3.7))
    ax.barh(parts.index, parts, color="#2a78d6", height=0.58)
    for i, value in enumerate(parts):
        ax.text(value + 0.5, i, f"{value:.0f} %", va="center")
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.spines["left"].set_color(AXIS)
    ax.tick_params(length=0)
    ax.set_xticks([])
    ax.set_xlabel("Parte del AUC por encima del azar", color=MUTED, loc="left")
    fig.savefig(out / "fig55.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def figure_510(out: Path) -> None:
    table = pd.read_csv(HUELLA / "sensibilidad_duplas.csv").pivot(index="dupla", columns="variante", values="auc")[["velocidad", "principal"]]
    table = table.sort_values("principal")
    fig, ax = plt.subplots(figsize=(9.6, 5.3))
    y = np.arange(len(table))
    ax.grid(axis="x", color=GRID)
    ax.set_axisbelow(True)
    ax.axvline(0.5, color="#898781", lw=1)
    ax.text(0.5, len(table) + 0.15, "azar (0,5)", ha="center", va="bottom", color=MUTED)
    ax.hlines(y, table.min(axis=1), table.max(axis=1), color=AXIS, lw=2.5, zorder=1)
    ax.scatter(table["velocidad"], y, s=85, c="#eb6834", edgecolor=PAPER, lw=1.5, label="Solo velocidad", zorder=2)
    ax.scatter(table["principal"], y, s=85, c="#2a78d6", edgecolor=PAPER, lw=1.5, label="Todas las métricas", zorder=3)
    ax.set_yticks(y, [" y ".join(NAMES[d] for d in pair.split("-")) for pair in table.index])
    ax.set(xlim=(min(0.45, table.min().min() - 0.03), 0.97), ylim=(-0.6, len(table) + 0.1))
    ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9], ["0,5", "0,6", "0,7", "0,8", "0,9"])
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(length=0)
    ax.tick_params(axis="x", colors=MUTED)
    ax.set_xlabel("AUC medio de la dupla", color=MUTED)
    ax.legend(ncol=2, loc="lower left", bbox_to_anchor=(0, 1.05), frameon=False)
    fig.savefig(out / "fig510.png", dpi=150, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--salida", type=Path, required=True)
    out = parser.parse_args().salida
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Inter", "Liberation Sans", "Arial", "DejaVu Sans"], "font.size": 11,
                         "text.color": INK, "figure.facecolor": PAPER, "axes.facecolor": PAPER})
    for draw in (figure_51, figure_52, figure_53, figure_55, figure_510):
        draw(out)
        print(draw.__name__)


if __name__ == "__main__":
    main()
