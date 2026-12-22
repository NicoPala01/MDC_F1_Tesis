# Piloto Hungría e Italia

No es inferencia confirmatoria. Hay dos carreras y el pre-registro pide ocho. El único umbral que este modo no aplica es ese mínimo de carreras. El flag es `--piloto`. El pre-registro no se editó. El addendum del 9/12/2026 está en `docs/addendum_companeros_2025_ronda3.md`.

La caché cruda no se versiona. Las respuestas de MultiViewer y de Jolpica, bajadas el 9/12/2026, están en `data/external/`. FastF1 sigue en modo offline.

Ninguna celda de `zonas.csv` se lee como resultado. Esos intervalos son el percentil del bloque de longitud 3, y ese percentil excluye el cero más de lo que corresponde bajo el nulo. El control de abajo usa el intervalo corregido.

## Tráfico

El pre-registro (`2379a84`) dice:

> 1. Gap al auto de adelante en segundos: `DistanceToDriverAhead / (Speed / 3.6)` en la telemetría de la vuelta. El mínimo finito de la vuelta es el gap.

y, en las exclusiones:

> Gap al auto de adelante < 1,5 s.

El addendum `b14c2e6` no cambia esa regla. La implementación sigue siendo ese mínimo sobre toda la vuelta. No se aflojó.

Las tres columnas de abajo son pares que pasan el filtro. Comparten el filtro estructural y el gap al compañero menor que 1 s. Solo cambia la regla de tráfico.

| carrera | pares que pasan el filtro, gap < 1,5 s | pares que pasan el filtro, otro auto < 50 m al cierre | pares que pasan el filtro, DistanceToDriverAhead < 50 m en algún punto |
| --- | ---: | ---: | ---: |
| Italia | 50 | 108 | 66 |
| Hungría | 9 | 125 | 42 |

La de 50 m al cierre no es el auto de adelante. Es una sola muestra, en la línea de meta, de la distancia al auto más cercano en cualquier dirección. La de 50 m en algún punto sí usa `DistanceToDriverAhead`. Las dos son conteos. No hay Δ, ni intervalo, ni p con esas reglas.

Hay muestras de `DistanceToDriverAhead` por debajo de 5,5 m: 122 vueltas en Italia y 235 en Hungría. Si se tiran esas muestras, la categoría de 1,5 s de la vuelta cambia en 0 vueltas de Italia y en 1 de Hungría. A nivel de zona cambian 4 y 11. No se aplicó: queda para votación.

| dupla | carrera | 1,5 s | 50 m al cierre | < 50 m en algún punto | motivo |
| --- | --- | ---: | ---: | ---: | --- |
| COL–GAS | Hungría | 0 | 0 | 0 | sin 10 pares |
| ALO–STR | Hungría | 5 | 55 | 34 | sin 10 pares |
| HAM–LEC | Hungría | 0 | 0 | 0 | sin 10 pares |
| BEA–OCO | Hungría | 0 | 5 | 0 | dnf (Bearman, Retired) |
| BOR–HUL | Hungría | 4 | 19 | 6 | sin 10 pares |
| NOR–PIA | Hungría | 0 | 12 | 0 | sin 10 pares |
| ANT–RUS | Hungría | 0 | 12 | 2 | sin 10 pares |
| HAD–LAW | Hungría | 0 | 6 | 0 | sin 10 pares |
| TSU–VER | Hungría | 0 | 13 | 0 | sin 10 pares |
| ALB–SAI | Hungría | 0 | 3 | 0 | sin 10 pares |
| COL–GAS | Italia | 0 | 0 | 0 | sin 10 pares |
| ALO–STR | Italia | 0 | 0 | 0 | dnf (Alonso, Retired) |
| HAM–LEC | Italia | 12 | 34 | 18 | entra |
| BEA–OCO | Italia | 0 | 0 | 0 | sin 10 pares |
| BOR–HUL | Italia | 0 | 0 | 0 | dns (Hülkenberg, Did not start) |
| NOR–PIA | Italia | 34 | 39 | 36 | entra; el contraste publicado usa 27 |
| ANT–RUS | Italia | 4 | 26 | 12 | sin 10 pares |
| HAD–LAW | Italia | 0 | 0 | 0 | sin 10 pares |
| TSU–VER | Italia | 0 | 9 | 0 | sin 10 pares |
| ALB–SAI | Italia | 0 | 0 | 0 | sin 10 pares |

`Lapped` es una llegada clasificada. El contraste publicado de NOR–PIA usa 27 pares: las vueltas de Norris en la punta tenían el gap vacío y entraron como `sin_gap`. Con el arreglo de abajo esas vueltas son aire limpio y el conteo A con el líder pasa a 34. La regla de 1,5 s no se movió.

## Líderes

Si `Position` es 1, o si la telemetría está y no hay un auto adelante con identidad válida, el gap es infinito y la vuelta es aire limpio. `sin_gap` queda para cuando la medición falta de verdad. Es una corrección de implementación, no un cambio de regla. Está en el addendum de ronda 3.

| piloto | carrera | vueltas que estaban en `sin_gap` | recuperadas |
| --- | --- | ---: | ---: |
| VER | Italia | 38 | 38 |
| NOR | Italia | 8 | 8 |
| LEC | Hungría | 25 | 25 |
| NOR | Hungría | 32 | 32 |
| PIA | Hungría | 4 | 4 |
| ALB | Italia | 9 | 0 |

Albon iba 13.º y tenía auto adelante. Esas 9 siguen sin gap: la velocidad de esa telemetría no deja armar el tiempo.

## Factibilidad, solo conteos

`factibilidad.csv` trae pares por dupla, carrera y tipología. A es el 1,5 s de toda la vuelta. A con líder es la misma regla después del arreglo. B es el mínimo de 1,5 s dentro de la ventana de la zona, más un tramo previo de 0, 100 o 200 m. Esas ventanas son provisorias. No hay contraste bajo B.

A no depende de la tipología. Sumando las dos carreras:

| dupla | A | A con líder | B, previa 0 m, lenta / media / rápida |
| --- | ---: | ---: | --- |
| NOR–PIA | 27 | 34 | 37 / 46 / 43 |
| HAM–LEC | 12 | 12 | 13 / 26 / 31 |
| ALO–STR | 5 | 5 | 30 / 48 / 46 |
| ANT–RUS | 4 | 4 | 11 / 30 / 30 |
| BOR–HUL | 4 | 4 | 7 / 13 / 10 |
| HAD–LAW | 0 | 0 | 1 / 2 / 2 |
| TSU–VER | 0 | 0 | 0 / 6 / 4 |
| COL–GAS, BEA–OCO, ALB–SAI | 0 | 0 | 0 / 0 / 0 |

## Ventanas y huecos

Ocho salidas de Hungría quedaban con el inicio después del fin. `in_distance_window` las leía como casi toda la pista, y `full_throttle_frac`, `coast_frac` y `throttle_attack` se copiaban de una zona a otra. Esas ventanas ahora van hacia adelante y no pasan de 600 m. Una salida de menos de 20 m, incluida la curva 4, queda `salida_no_estimable`. Las features de Hungría se volvieron a calcular con eso.

Los huecos de más de 1 s se miden con la distancia de una vuelta, no con la acumulada de la carrera. El «90 de 90» era ese cruce. Con la distancia de una vuelta cae 1 de 81 en Italia y 1 de 90 en Hungría.

## Matriz de Italia

`prepare_style_matrix` sin `fast__brake_point_rel` da 867 vueltas y 16 columnas. `per_race.csv` publica 842, de otra pasada. Hungría por el camino de `main` da 1275. El contraste de Hungría no colapsa el número repetido: 16 curvas, la 6 y la 7 se juntan por solape de ventanas, entran 15 zonas.

## Control negativo

La partición primaria es en bloques de 3 vueltas (1–3 contra 4–6). Pares contra impares es la sensibilidad. La vuelta queda en la ventana de ±2. El estadístico es la mediana de esas diferencias.

El percentil del bloque de 3, dentro del stint, excluye el cero de más: en las celdas con al menos 10 pares, 8 de 83 (9,6 %) en bloques y 14 de 99 (14,1 %) en pares contra impares. En el recuento del analista, pares contra impares daba 74 de 325 (22,8 %). El stint tiene pocos bloques y el percentil queda corto.

El intervalo del control pasa a ser el t de las mismas extracciones: mediana ± t · se, con se el desvío de las medianas bootstrap y grados de libertad los bloques no solapados menos uno. El p es la probabilidad t de |mediana| / se, así que p < 0,05 y la exclusión del cero son el mismo suceso. El largo de bloque sigue en 3. El umbral de 0,10 de la línea 171 del pre-registro no se mueve.

Después del arreglo, en las celdas con al menos 10 pares:

| partición | celdas | IC excluye el cero | p < 0,05 | KS | p del KS |
| --- | ---: | ---: | ---: | ---: | ---: |
| bloques de 3 | 83 | 3 / 83 = 3,6 % | 3,6 % | 0,132 | 0,103 |
| pares contra impares | 99 | 6 / 99 = 6,1 % | 6,1 % | 0,143 | 0,032 |

Las dos quedan por debajo de 0,10 y alrededor del 5 %. Los deciles están en `control_p_deciles.csv`.

## σ de frenada

Hay un solo σ: el de la diferencia por zona y vuelta pareada, dentro de la carrera. `mde.csv` y `mde_frenada.csv` usan ese. El anterior de `mde.csv` promediaba las zonas de la tipología antes de calcular el desvío, y por eso la media daba 11,8 y 9,1 m.

| dupla | lenta | media |
| --- | ---: | ---: |
| HAM–LEC | 21,0 m | 17,3 m |
| NOR–PIA | 16,8 m | 14,3 m |

En lentas el σ va de 17 a 21 m. Con una carrera, `brake_point_rel` no tiene potencia para el MER de 15 m. El MDE del sign-flip de temporada sigue vacío: una carrera no puede rechazar a 0,05.

## Intervalos de `zonas.csv`

La lista sale de `zonas.csv`, no de una tabla armada a mano. Entra una fila si `IC95_boot` queda entero de un lado del cero y la celda no está marcada degenerada. NOR–PIA `trail_brake_frac` lenta (Variante del Rettifilo) entra. NOR–PIA `brake_point_rel` media no entra: las cuatro zonas cruzan el cero. El archivo es `celdas_ic_fuera.csv`. Esos intervalos son el percentil de antes. No se leen como resultado.

## Piso del sign-flip

Con 8 carreras el p mínimo exacto es 2/256 = 0,0078125. El BH de rango 1 de la familia por dupla (10 celdas) pide 0,005. Ocho carreras no alcanzan. La familia no se cambia. El mínimo de 8 se mantiene. Una dupla con 6 o 7 carreras queda descriptiva. La tabla de n = 4 a 24 está en el addendum.

## Forking

No se calcularon Δ, intervalos ni p con las reglas de 50 m ni con la regla B por zona. `zonas_sin_excluir.csv` y `temporada_sin_excluir.csv` sí tienen Δ e IC: es la regla A, sin forzar p = 1 en las degeneradas. Queda declarado en el addendum como variante explorada.
