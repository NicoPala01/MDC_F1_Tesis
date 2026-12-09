# Piloto Hungría e Italia

No es inferencia confirmatoria. Hay dos carreras y el pre-registro pide ocho. El único umbral que este modo no aplica es ese mínimo de carreras. El flag es `--piloto`. El pre-registro no se editó.

La caché cruda no se versiona. Las respuestas de MultiViewer y de Jolpica, bajadas el 9/12/2026, están en `data/external/`. FastF1 sigue en modo offline: esas cuatro URLs se contestan desde el disco y el resto no se pide.

## Tráfico, texto del pre-registro

Commit `2379a847c7fde45a36362587a5ae76b39ebca120`, en `docs/preregistro_companeros_2025.md`:

> 1. Gap al auto de adelante en segundos: `DistanceToDriverAhead / (Speed / 3.6)` en la telemetría de la vuelta. El mínimo finito de la vuelta es el gap.

y, en la lista de exclusiones:

> Gap al auto de adelante < 1,5 s.

El addendum `b14c2e6a6b850b3bea8b48a6addd5d0858df637a` no cambia esa regla. Dice que en los CSV versionados no había gap, que `traffic_by_zone.csv` es solo Monza, y que queda como limitación.

La implementación es ese mínimo finito sobre toda la vuelta, no el sample del cierre. No se cambió para conseguir más pares. Un test fija el caso: si el cierre está a 4 s y una muestra del medio está por debajo de 1,5 s, la vuelta es tráfico.

Las otras dos definiciones se reportan y no deciden:

| carrera | pares con gap < 1,5 s | pares con otro auto a < 50 m al cierre | pares con DistanceToDriverAhead < 50 m en algún punto |
| --- | ---: | ---: | ---: |
| Italia | 50 | 113 | 67 |
| Hungría | 9 | 126 | 42 |

La suma es sobre las diez duplas, después del filtro estructural, con vuelta ±2 y edad ±3. El mínimo de la vuelta entera es sensible a un sample de pocos centímetros: en las vueltas que pasan el filtro estructural, la mediana de ese mínimo queda cerca de 30 m.

## Vueltas pareadas

| dupla | carrera | 1,5 s | 50 m al cierre | ahead < 50 m | motivo |
| --- | --- | ---: | ---: | ---: | --- |
| COL–GAS | Hungría | 0 | 0 | 0 | sin 10 pares |
| ALO–STR | Hungría | 5 | 55 | 34 | sin 10 pares |
| HAM–LEC | Hungría | 0 | 0 | 0 | sin 10 pares |
| BEA–OCO | Hungría | 0 | 5 | 0 | dnf (Bearman, Retired) |
| BOR–HUL | Hungría | 4 | 19 | 6 | sin 10 pares |
| NOR–PIA | Hungría | 0 | 13 | 0 | sin 10 pares |
| ANT–RUS | Hungría | 0 | 12 | 2 | sin 10 pares |
| HAD–LAW | Hungría | 0 | 6 | 0 | sin 10 pares |
| TSU–VER | Hungría | 0 | 13 | 0 | sin 10 pares |
| ALB–SAI | Hungría | 0 | 3 | 0 | sin 10 pares |
| COL–GAS | Italia | 0 | 0 | 0 | sin 10 pares |
| ALO–STR | Italia | 0 | 0 | 0 | dnf (Alonso, Retired) |
| HAM–LEC | Italia | 12 | 34 | 19 | entra |
| BEA–OCO | Italia | 0 | 0 | 0 | sin 10 pares |
| BOR–HUL | Italia | 0 | 0 | 0 | dns (Hülkenberg, Did not start) |
| NOR–PIA | Italia | 34 | 43 | 36 | entra, con un gap medido |
| ANT–RUS | Italia | 4 | 27 | 12 | sin 10 pares |
| HAD–LAW | Italia | 0 | 0 | 0 | sin 10 pares |
| TSU–VER | Italia | 0 | 9 | 0 | sin 10 pares |
| ALB–SAI | Italia | 0 | 0 | 0 | sin 10 pares |

`Lapped` de Jolpica es una llegada clasificada, no un retiro. El contraste de NOR–PIA usa 27 pares, no 34: ocho vueltas de Norris no tienen gap medido, y el pre-registro no las trata como aire limpio. La tabla de arriba cuenta esas 34 en la columna de 1,5 s del emparejamiento que todavía no exige el gap presente.

ALO–STR en Italia no parean. Alonso se retira en la vuelta 24. Stroll llega a 52 y va en duro. BEA–OCO en Hungría: Bearman se retira en la 48. Con la regla de 50 m al cierre hay 5 pares; con 1,5 s hay 0.

## Matriz de Italia

`prepare_style_matrix` con la exclusión de temporada `fast__brake_point_rel` da 867 vueltas y 16 columnas. `dropna` se lleva 2. `docs/season_2025/per_race.csv` publica 842: es otra pasada, no esta matriz. Hungría, por el mismo camino de `main` (números de curva colapsados), da 1275 vueltas.

El contraste de Hungría no colapsa el número repetido. El mapa tiene 16 curvas, con el 1 y el 12 duplicados, y esas cuatro quedan distintas. `clip_and_merge_zones` junta la 6 y la 7 porque las ventanas se solapan: entran 15 zonas, no 14.

## Efectos

Entran dos duplas, las dos con una sola carrera (Italia). El sign-flip de una mediana de carrera tiene p = 1. BH y BY quedan en 1. Ninguna de las 20 celdas confirmatorias sobrevive. El sign-flip por stint, dentro de la carrera, tiene p mínimo 0,5 (dos stints: el mínimo exacto es 0,5) y q de BH = 1 en las 82 zonas. Tampoco sobrevive ninguna.

El intervalo de bloque sí se calcula. Estas celdas lo tienen fuera del cero, y aun así no pasan BH:

| dupla | feature | tipología | efecto | IC 95 de bloque | pasa el MER |
| --- | --- | ---: | --- | --- | --- |
| HAM–LEC | trail_brake_frac | lenta | 0,060 | 0,027 a 0,091 | sí (0,05) |
| NOR–PIA | trail_brake_frac | lenta | 0,040 | 0,029 a 0,057 | no |
| NOR–PIA | coast_frac | media | −0,007 | −0,010 a −0,001 | no |
| NOR–PIA | coast_frac | rápida | −0,002 | −0,009 a −0,0004 | no |
| NOR–PIA | brake_point_rel | lenta | −10,1 m | −18,5 a −6,2 m | no (15 m) |
| NOR–PIA | brake_point_rel | media | −2,9 m | −4,1 a −1,6 m | no |

## MDE

El MDE del pre-registro es el efecto más chico con potencia 0,80 en el sign-flip de medianas de carrera, a alfa 0,05. Con una carrera ese test no puede rechazar: el p mínimo es 1, y la potencia es 0 en cualquier efecto. Hacen falta al menos seis carreras para que el p mínimo baje de 0,05. Acá el MDE no es un número.

Lo que sí está, en metros, es la SD residual de `brake_point_rel` después de restar la mediana de la carrera. El MER es 15 m, el centro de la banda de 14 a 16 m.

| dupla | tipología | SD residual |
| --- | --- | ---: |
| HAM–LEC | lenta | 21,0 m |
| HAM–LEC | media | 11,8 m |
| NOR–PIA | lenta | 16,8 m |
| NOR–PIA | media | 9,1 m |

La lenta queda en la banda o por encima. La media queda por debajo. Sin carreras suficientes eso no se convierte en un MDE.

## Columnas degeneradas

En la matriz ancha, IQR 0 o valor modal en el 95 % o más:

| carrera | columna | fracción modal | IQR |
| --- | --- | ---: | ---: |
| Italia | medium__throttle_attack | 0,950 | 0 |
| Italia | medium__full_throttle_frac | 0,995 | 0 |
| Italia | fast__full_throttle_frac | 0,998 | 0 |
| Hungría | fast__trail_brake_frac | 0,756 | 0 |

En las celdas que entran, la regla de la celda marca dos: `coast_frac` rápida de HAM–LEC y `throttle_attack` media de NOR–PIA. Las dos tienen efecto 0. Con la exclusión el intervalo queda en blanco. Sin la exclusión, HAM–LEC da el intervalo 0;0, que es el que el pre-registro no quiere leer, y NOR–PIA da −1,25;0. El p sigue en 1 en los dos casos, porque hay una sola carrera. BH no cambia. `medium__throttle_attack` de HAM–LEC no sale degenerada en la celda (efecto 1,29): el 95 % es de toda la matriz, no de esa dupla. Hungría no tiene dupla que entre, así que sacar `fast__trail_brake_frac` no mueve ningún q.

## Ventanas de salida

Una ventana con 0, 1, 2 o 3 muestras deja `throttle_attack` y `full_throttle_frac` sin valor. No se imputa. En Hungría la curva 4 (`Turn_4_1800`) tiene mediana 0 y 929 de 1275 vueltas con cero muestras. También quedan no estimables, por la mediana, la segunda curva 1 (mediana 2) y la curva 13 (mediana 3).

## Huecos

Italia: 81 huecos de más de 1 s en el reloj de la sesión, 1 cae dentro de una ventana de las siete curvas de `key_corners`. Hungría: 90 huecos, los 90 caen dentro de alguna ventana. Con el frenado y la salida por defecto, quince zonas cubren la vuelta.

## Control negativo

Pares contra impares sobre las features de zona, la familia confirmatoria, un piloto por celda. 350 celdas. Ninguna tiene p de sign-flip por stint menor que 0,05 (el mínimo es 0,25). Ninguna tiene p de sign-flip por carrera menor que 0,05. La tasa es 0, por debajo de 0,10. No es una alarma.

## Una corrección aparte del 1,5 s

La primera pasada contaba la fracción de vueltas útiles después del corte de tráfico. El pre-registro define útil como verde, seca, sin boxes y sin ser la primera ni la última, y el tráfico es un corte posterior. Con la cuenta vieja, HAM–LEC y NOR–PIA salían por `pocas_vueltas_carrera` o por una fracción armada sobre las vueltas ya filtradas por gap. La cuenta de ahora usa el denominador del texto. La regla de 1,5 s no se tocó.
