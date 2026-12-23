#!/usr/bin/env python
"""Tiempo de vuelta, posición y velocidad punta por vuelta, desde el export. Escribe ``contexto_vueltas.csv``.

    python scripts/huella_contexto_2025.py /ruta/2025 docs/huella_companeros_2025
"""

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from f1_style_clustering.season import event_slug

OUT = ROOT / "docs" / "huella_companeros_2025"


def main(archive: Path, out: Path = OUT) -> None:
    wanted = {p.stem.removeprefix("vueltas_") for p in out.glob("vueltas_*.csv")}
    parts = []
    for race in sorted(archive.glob("*/Race")):
        slug = event_slug(race.parent.name)
        if slug not in wanted:
            continue
        for path in sorted(race.glob("*/laptimes.json")):
            raw = json.loads(path.read_text(encoding="utf-8"))
            part = pd.DataFrame({"LapNumber": raw["lap"], "lap_time": raw["time"], "position": raw["pos"], "speed_trap": raw["vst"]})
            part.insert(0, "Driver", raw["drv"])
            part.insert(0, "race", slug)
            parts.append(part)
    table = pd.concat(parts, ignore_index=True)
    for col in ("lap_time", "position", "speed_trap"):
        table[col] = pd.to_numeric(table[col], errors="coerce")
    table.to_csv(out / "contexto_vueltas.csv", index=False)
    print(len(table), table.race.nunique(), table.isna().mean().round(3).to_dict())


if __name__ == "__main__":
    main(Path(sys.argv[1]), *(Path(a) for a in sys.argv[2:3]))
