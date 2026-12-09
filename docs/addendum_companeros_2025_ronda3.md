# Addendum al pre-registro, 2026-12-09, ronda 3

Este texto no mueve los umbrales de `2379a847c7fde45a36362587a5ae76b39ebca120`. No cambia la regla de 1,5 s. No cambia la familia confirmatoria. El mínimo de 8 carreras por dupla se mantiene.

## Piso del sign-flip exacto

La prueba de temporada es un sign-flip bilateral de las medianas por carrera. El patrón opuesto tiene el mismo valor absoluto, así que el p mínimo exacto con n medianas distintas de cero es `2/2^n`. La enumeración del código es exacta hasta 16 carreras. De 17 en adelante el código pasa a Monte Carlo; la tabla sigue siendo el piso exacto, no esa aproximación.

La familia que decide es la de una dupla: 10 celdas. Son las cuatro features primarias por tres tipologías, sin `brake_point_rel` rápida y sin `throttle_attack` rápida. BH de rango 1 pide p ≤ 0,05/10 = 0,005. El BH global de las 10 duplas (m = 100, umbral 0,0005) se reporta y no decide. La familia no se cambia.

| n | p mínimo | ¿alcanza 0,005? | ¿alcanza 0,0005? |
| ---: | --- | --- | --- |
| 4 | 2/16 = 0,125 | no | no |
| 5 | 2/32 = 0,0625 | no | no |
| 6 | 2/64 = 0,03125 | no | no |
| 7 | 2/128 = 0,015625 | no | no |
| 8 | 2/256 = 0,0078125 | no | no |
| 9 | 2/512 = 0,00390625 | sí | no |
| 10 | 2/1024 = 0,001953125 | sí | no |
| 11 | 2/2048 = 0,0009765625 | sí | no |
| 12 | 2/4096 = 0,00048828125 | sí | sí |
| 13 | 2/8192 = 0,000244140625 | sí | sí |
| 14 | 2/16384 = 0,0001220703125 | sí | sí |
| 15 | 2/32768 = 0,00006103515625 | sí | sí |
| 16 | 2/65536 = 0,000030517578125 | sí | sí |
| 17 | 2/131072 = 0,0000152587890625 | sí | sí |
| 18 | 2/262144 = 0,00000762939453125 | sí | sí |
| 19 | 2/524288 = 0,000003814697265625 | sí | sí |
| 20 | 2/1048576 = 0,0000019073486328125 | sí | sí |
| 21 | 2/2097152 = 0,00000095367431640625 | sí | sí |
| 22 | 2/4194304 = 0,000000476837158203125 | sí | sí |
| 23 | 2/8388608 = 0,0000002384185791015625 | sí | sí |
| 24 | 2/16777216 = 0,00000011920928955078125 | sí | sí |

Con n = 8 no se alcanza el umbral de rango 1 de la familia por dupla: 0,0078125 > 0,005. Tampoco el global. Queda marcado. La familia no se toca.

Una dupla con 6 o 7 carreras válidas se reporta como descriptiva. No entra a la decisión. El mínimo de 8 no se baja. Con 6 el piso es 0,03125 y con 7 es 0,015625; los dos están por encima de 0,005.

## Control negativo

El remuestreo sigue siendo el bloque móvil de longitud 3 dentro del stint. El percentil de esas extracciones excluye el cero demasiado seguido cuando el stint tiene pocos bloques. El intervalo del control es el t de esas mismas extracciones: `mediana ± t_{df, 0,975} · se`, con `se` el desvío de las medianas bootstrap y `df` los bloques no solapados menos uno. El p es la probabilidad t bilateral de `|mediana| / se`. El largo de bloque no se cambia. El umbral de 0,10 de la línea 171 no se afloja, y se aplica también a la tasa con la que este intervalo excluye el cero.

La partición primaria es en bloques alternos de 3 vueltas (1–3 contra 4–6, 7–9 contra 10–12). La vuelta queda en la ventana de ±2 del contraste; `d_lap` se guarda y no es un segundo ajuste. Pares contra impares queda como sensibilidad, con el mismo estadístico.

## Líderes y `sin_gap`

Corrección de implementación, no es un cambio de la regla. Si `Position` es 1, o si la telemetría está y ningún sample tiene un auto adelante con identidad válida, el gap es `+inf` y la vuelta es aire limpio. `sin_gap` queda solo cuando el canal no está o el auto de adelante existe y la distancia no se pudo medir. El corte de 1,5 s no se mueve.

## Lo que esta corrida no conecta

El submuestreo de telemetría y la corrida del modelo mixto sin la dupla de menos carreras no se ejecutan. Quedan como están en el pre-registro, sin una tabla. El z robusto con corte 10 tampoco se escribe: no hubo una fila que lo supere en el piloto.

## Ventanas y huecos

En Hungría, `clip_and_merge_zones` dejaba salidas con inicio mayor que fin. `in_distance_window` las leía como una vuelta entera. Esas ventanas se ordenan y, si la salida queda por debajo de 20 m, se marca `salida_no_estimable`. No es un cambio de la regla de tráfico.

`gaps_inside_zones` comparaba la distancia acumulada de la carrera con ventanas de una vuelta. Ahora la distancia se pliega a la longitud de pista. La frase de «90 de 90 huecos dentro de una curva» no se sostiene.

## Líder y Albon

El gap infinito del líder es una corrección de implementación, no es un cambio de la regla. Las 9 vueltas de Albon en Italia con gap vacío no son de líder: iba 13.º, había un auto adelante, y la velocidad de esas muestras es 0, así que el tiempo no se puede armar. Siguen en `sin_gap`.

Hülkenberg no largó en Italia (0 vueltas en Jolpica). La fila de la vuelta 1 en `vueltas.csv` era un resto del cronometraje, marcada `primera_o_ultima`. No es una vuelta de carrera.

## Forking

No se calcularon diferencias, intervalos ni p con las dos reglas de 50 m (otro auto al cierre de la vuelta, o `DistanceToDriverAhead` menor que 50 m en algún punto). Esos números del piloto son conteos de pares.

`zonas_sin_excluir.csv` y `temporada_sin_excluir.csv` sí tienen Δ e IC. Son la misma regla A de 1,5 s, sin forzar p = 1 en las celdas degeneradas. Es una variante explorada, no confirmatoria.

La regla B (gap mínimo dentro de la ventana de la zona, más un tramo previo de 0, 100 o 200 m) entra solo como conteo en `piloto/factibilidad.csv`. Esas ventanas son provisorias. No hay contraste bajo B.
