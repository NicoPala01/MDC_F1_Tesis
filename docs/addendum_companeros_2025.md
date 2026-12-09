# Addendum al pre-registro, 2026-12-09

Este texto se escribe antes de leer cualquier diferencia entre compañeros. No mueve los umbrales de `2379a847c7fde45a36362587a5ae76b39ebca120`. Dice qué archivos hay en `main` y qué filtros de aquel pre-registro no se pueden aplicar.

## Proveniencia

Commit de `main`: `c4f5e1f816b9a0d5b5edf551d750a4a8308948e0`. Sin red.

| archivo | qué es |
| --- | --- |
| `docs/perfil_continuo_2025/companeros.csv` | una fila por carrera y dupla que entró al perfil continuo: `carrera`, `TeamName`, `driver_a`, `driver_b`. La columna `distance` es la distancia ya publicada de ese perfil. Esta corrida no la vuelve a leer. |
| `docs/perfil_continuo_2025/perfiles.csv` | una fila por piloto, carrera y componente: `n` vueltas y el histograma `compuestos`. No es una vuelta. |

Esos dos archivos salen de `scripts/continuous_profiles_2025.py`. La matriz que alimenta el perfil es `prepare_style_matrix` (`analysis/round2.py`). Ahí ya corrió `build_lap_style_matrix`: vueltas precisas, sin boxes, no borradas, `TrackStatus` exactamente `"1"`, y al menos 3 vueltas por piloto (`min_valid_laps_per_driver`). Después, `dropna` y la normalización de temporada (mediana por tipología, mediana del campo en la vuelta, pendiente de compuesto y vida dentro del piloto). `fast__brake_point_rel` está fuera. El script no guarda esa matriz. Guarda el perfil del piloto.

`scripts/season_2025_triple_null.py` y `scripts/season_2025_round2.py` sí escriben `{carrera}_matrix.csv`, con `Driver`, `LapNumber` y las features por tipología, en `docs/season_2025/runs/`. Esa carpeta está en `.gitignore` y no está en `c4f5e1f`. No está en esta máquina.

No hay, en `docs/` ni en `data/`, un CSV o parquet de las 24 carreras con una fila por vuelta y las features por zona, ni `TyreLife`, ni `Stint`, ni `TrackStatus`, ni PitIn/PitOut, ni gap, ni SpeedST. Los únicos archivos con `LapNumber` son de Monza y no sirven de temporada: `experiments/telemetry_candidates/line/traffic_by_zone.csv` (solo tráfico) y `experiments/telemetry_candidates/granularity/driver_zone_medians.csv` (una mediana por piloto; el `LapNumber` es esa mediana, no el índice de la vuelta).

## Duplas

La cuenta de carreras compartidas sale de `companeros.csv`, que es `TeamName` de la carrera. Es posterior al filtro de la matriz, no anterior. Un piloto con menos de 3 vueltas limpias, o una vuelta que `dropna` se llevó, no está en el archivo. No hay tabla de resultados cruda para contar largadas antes de ese filtro. La comparación con la tabla de la ronda 2 se hace en la corrida, sin usar `distance` ni las medianas de los componentes.

## Filtros que este archivo no deja repetir

| filtro del pre-registro | qué se hace |
| --- | --- |
| `TrackStatus` distinto de `"1"` | ya está aplicado dentro de `build_lap_style_matrix` → `filter_canonical_laps`. No se puede volver a ver la vuelta. |
| boxes, borradas, no precisas | igual: `pick_wo_box`, `pick_not_deleted`, `pick_accurate`, antes de que exista `n`. |
| primera y última vuelta, ventana de vuelta, edad del neumático | no hay número de vuelta ni `TyreLife` en lo versionado. No se empareja. |
| gap al de adelante y al compañero | no hay gap. `traffic_by_zone.csv` es solo Monza. Queda como limitación. |
| SpeedST | no está. Ninguna carrera se aparta por brecha de punta. Limitación. |
| lluvia o compuesto intermedio o de lluvia | el histograma `compuestos` alcanza. Si un piloto de la carrera tiene `INTERMEDIATE` o `WET`, la carrera es `lluvia_o_mixta`, como en el pre-registro. No se reconstruye la vuelta. |
| stint, bootstrap por bloques, permutación por stint, modelo mixto con `(1\|carrera:stint)` | no hay stint ni vuelta. No se estiman. |
| control pares contra impares | no hay vueltas que partir. No se corre. |
| submuestreo de telemetría, muestras por ventana, curvas repetidas de Hungría | no hay telemetría versionada. Siguen como limitación. |

## Qué no se estima

La familia confirmatoria es una diferencia pareada por tipología y feature, con intervalo de bloques y q de BH. Esa unidad no está en los archivos. No se la reemplaza por la diferencia de medianas de los componentes: el perfil continuo ya midió que esos ejes no se trasladan de una carrera a otra, y la distancia entre compañeros ya está publicada en `distance`. Leerla otra vez no es el contraste de esta rama.

La corrida que sigue a este addendum publica la tabla de duplas, las vueltas que quedaron en la matriz (`n`) y el histograma de compuesto. El efecto, el intervalo, el q, la consistencia de signo, el mínimo detectable y el control negativo quedan vacíos, con el motivo `sin_matriz_de_vueltas`.
