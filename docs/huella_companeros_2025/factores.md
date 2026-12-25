# De dónde sale la huella entre compañeros

> **Agregado el 2026-12-25.** Con las [zonas corregidas](../zonas_corregidas_2025/README.md) y todas las correcciones, el reparto es: coast 34 %, trail braking 21 %, punto de frenada 20 %, velocidad de ápice 16 %, acelerador a fondo 4 %, ataque de acelerador 4 %. Las dos métricas de acelerador se miden en la salida, el tramo que tenía la falla. Es el reparto vigente.

Exploratorio, escrito después de ver [`temporada.md`](temporada.md). Usa las mismas 10 duplas y 19 carreras. Describe la señal; no la vuelve a confirmar.

> **Corregido después de la [revisión](revision.md).** Un tercio de las zonas no eran curvas reales. Con todas las correcciones el reparto cambia: coast 30 %, punto de frenada 19 %, trail braking 19 %, acelerador a fondo 12 %, velocidad de ápice 12 %, ataque de acelerador 8 %; curvas lentas 46 %, medias 31 %, rápidas 23 %. El coast sigue primero, y el punto de frenada pesa tanto como el trail braking. Las dos tablas que siguen son las originales. Los rasgos por dupla corregidos están en `sensibilidad_rasgos_corregidos.csv`.

## Qué métricas la producen

Reparto de Shapley del AUC por encima del azar (0,737 − 0,5 = 0,237): cuánto aporta cada familia, en promedio, a todas las combinaciones posibles.

| familia | qué mide | parte de la señal | AUC sola |
| --- | --- | ---: | ---: |
| coast | tramo sin freno ni acelerador | 33 % | 0,663 |
| trail braking | tramo con freno cerca del ápice | 23 % | 0,636 |
| velocidad de ápice | velocidad mínima | 17 % | 0,598 |
| punto de frenada | metros antes del ápice | 12 % | 0,574 |
| acelerador a fondo | tramo ≥ 95 % en la salida | 8 % | 0,571 |
| ataque de acelerador | rapidez con que lo abre | 7 % | 0,555 |

Coast y trail braking suman **56 %**. Las dos miran lo mismo: qué hace el piloto entre que empieza a soltar el freno y vuelve a acelerar. Con las correcciones suman 49 %.

| tipo de curva | parte de la señal | AUC sola |
| --- | ---: | ---: |
| lentas | 54 % | 0,698 |
| medias | 45 % | 0,673 |
| rápidas | 1 % | 0,519 |

## Dupla por dupla

Diferencia mediana entre carreras del primer piloto respecto del segundo, con el mismo signo en al menos 80 % de ellas. «pp» son puntos porcentuales del tramo.

| dupla | lo que más pesa | diferencia medida |
| --- | --- | --- |
| BEA–OCO | trail braking y coast | 9,6 pp menos de freno cerca del ápice y 1,9 pp más de coast en medias; ápice 3,2 km/h más rápido |
| ALB–SAI | trail braking | 7,1 pp menos de freno y 1,7 pp más de coast en medias |
| ALO–STR | coast | 4,2 pp menos de coast y 6,8 pp más de freno en medias; frena 8 m más tarde |
| BOR–HUL | coast | 1,1 pp menos en medias y 1,2 pp menos en lentas |
| HAD–LAW | coast | 2,1 pp más en medias |
| HAM–LEC | punto de frenada | frena 8,5 m antes en lentas |
| TSU–VER | velocidad de ápice | 4,9 km/h menos en medias y 3,0 km/h menos en lentas |
| COL–GAS | reparto parejo | frena 3,6 m más tarde en lentas; 7,8 pp menos de acelerador a fondo en medias |
| NOR–PIA | señal débil | frena 3,8 m más tarde en lentas |
| ANT–RUS | señal débil | ninguna se repite tanto |

## Cuánto es ritmo, posición o setup

**Ritmo, tráfico y posición.** El control de `temporada.md` no tenía ritmo ni posición. Con ellos, el contexto solo da AUC 0,639, no 0,528. Al restar de cada métrica lo que se asocia a esos tres factores dentro de cada piloto, la huella casi no cambia: 0,737 pasa a **0,732**, las 10 duplas sobre 0,5.

| dupla | original | ajustada | contexto solo |
| --- | ---: | ---: | ---: |
| TSU–VER | 0,906 | 0,766 | 0,992 |
| ALO–STR | 0,878 | 0,815 | 0,768 |
| HAM–LEC | 0,750 | 0,754 | 0,813 |
| ANT–RUS | 0,570 | 0,627 | 0,748 |

En TSU–VER una parte de la señal es ritmo: Tsunoda es 1,3 % más lento por vuelta. Las otras seis duplas están en `factores_duplas.csv`; su contexto solo no pasa de 0,602.

**Setup.** El único indicio disponible es la velocidad punta. Donde los compañeros difieren en 3 km/h o menos, el AUC es 0,725 (105 casos dupla-carrera); donde difieren más, 0,763 (49). La huella no depende de una punta distinta. Eso no descarta otras diferencias de setup, que no están en los datos.

## Interpretación

Lo medido es compatible con una explicación: los compañeros difieren sobre todo en **cómo encadenan freno, giro y acelerador**. Unos llevan el freno hasta el ápice (Ocon, Sainz, Alonso); otros lo sueltan antes y dejan rodar el auto (Bearman, Albon). En BEA–OCO y COL–GAS esa diferencia casi no se ve en la velocidad, así que no se puede descartar que parte sea calibración del sensor.

Que sea preferencia del piloto, balance del auto elegido por él o habilidad no se puede separar con esta telemetría.

## Límites

- El ajuste usa pendientes dentro de cada piloto. Si el ritmo de una vuelta es ruidoso, descuenta de menos.
- El freno es un canal de sí o no, sin presión, y la telemetría va a unas 4 muestras por segundo. Las diferencias de pocos metros existen como mediana de muchas vueltas, no en una vuelta suelta.
- Las duplas con mayor diferencia de ritmo tienden a distinguirse más (Spearman 0,59, p = 0,07, 10 duplas): es un indicio.

## Reproducir

```bash
python scripts/huella_factores_2025.py                    # sin red
python scripts/huella_contexto_2025.py /ruta/2025         # sólo para regenerar contexto_vueltas.csv
```
