#!/usr/bin/env python
"""Solapamiento de freno y acelerador por piloto y carrera, en una de cada cuatro vueltas.

    python scripts/huella_freno_y_gas_2025.py /ruta/2025

``gas_con_freno``: muestras con freno donde el acelerador supera 5.
``acelera_con_freno``: muestras con freno donde el auto no pierde velocidad. Si el canal de
freno quedara marcado después de soltarlo, subiría esta segunda cuenta.
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from archive_session import car_samples
from f1_style_clustering.season import event_slug

OUT = ROOT / "docs" / "huella_companeros_2025"


def measure(folder: Path) -> dict:
    braking = gas = rising = 0
    for path in sorted(folder.glob("*_tel.json"))[4::4]:
        frame = car_samples(json.loads(path.read_text(encoding="utf-8"))["tel"])
        step, on = frame["time"].diff(), frame["brake"] > 0
        use = on & on.shift(fill_value=False) & step.between(0.05, 0.6)
        braking += int(use.sum())
        gas += int((frame.loc[use, "throttle"] > 5).sum())
        rising += int((frame["speed"].diff()[use] >= 0).sum())
    enough = braking > 200
    return {"carrera": event_slug(folder.parents[1].name), "piloto": folder.name, "muestras": braking,
            "gas_con_freno": gas / braking if enough else None, "acelera_con_freno": rising / braking if enough else None}


def main(archive: Path) -> None:
    races = {p.stem.removeprefix("vueltas_") for p in OUT.glob("vueltas_*.csv")}
    folders = [p.parent for p in sorted(archive.glob("*/Race/*/laptimes.json")) if event_slug(p.parents[2].name) in races]
    with ProcessPoolExecutor() as pool:
        table = pd.DataFrame(pool.map(measure, folders, chunksize=8))
    table.round(4).to_csv(OUT / "freno_y_gas.csv", index=False)
    print(table.groupby("piloto")[["gas_con_freno", "acelera_con_freno"]].median().round(3).to_string())
    wide = table.pivot(index="carrera", columns="piloto", values="gas_con_freno")[["BEA", "OCO"]].dropna()
    print("OCO > BEA:", int((wide["OCO"] > wide["BEA"]).sum()), "de", len(wide))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
