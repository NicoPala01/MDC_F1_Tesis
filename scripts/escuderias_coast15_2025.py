#!/usr/bin/env python
"""Coast de cada equipo con umbral de acelerador 5 y 15. Exploratorio, agregado después de ver los rasgos.

Si un acelerador descansa por encima de 5, el coast de ese auto sale bajo por el sensor y no por el manejo.
"""

from __future__ import annotations

import pandas as pd

from perfiles_escuderias_2025 import FINGERPRINT, OUT, SPLIT_TEAM, field_scaled

rows = []
for threshold, folder, prefix in ((5, FINGERPRINT, "vueltas_"), (15, FINGERPRINT / "sensibilidad", "coast15_")):
    for path in sorted(folder.glob(f"{prefix}*.csv")):
        laps = pd.read_csv(path)
        scaled = field_scaled(laps, [c for c in laps if c.endswith("__coast_frac")])
        scaled = scaled[scaled["Driver"].map(SPLIT_TEAM).fillna(scaled["Team"]) == scaled["Team"]]
        medians = scaled.drop(columns=["LapNumber", "Driver"]).groupby("Team").median()
        rows.append(medians.assign(umbral=threshold, race=path.stem.removeprefix(prefix)).reset_index())
table = pd.concat(rows).rename(columns=lambda c: c.removeprefix("z__"))
out = table.drop(columns="race").groupby(["umbral", "Team"]).median().unstack("umbral").round(3)
out.columns = [f"{metric}_{threshold}" for metric, threshold in out.columns]
out.to_csv(OUT / "coast_umbral.csv", index_label="equipo")
print(table.groupby("umbral")["race"].nunique().to_dict())
print(out.to_string())
