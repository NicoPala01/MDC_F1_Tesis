# Perfil de las escuderías 2025

En qué se diferencia cada equipo del resto, y si se repite en circuitos nuevos y en sus dos pilotos. 21 carreras secas, 20 pilotos, 16 métricas. Reglas en [`protocolo.md`](protocolo.md), anteriores a la medición. Se reproduce con `scripts/perfiles_escuderias_2025.py` (medio minuto; necesita las matrices de `clustering_corregido_2025.py` y las tablas de `huella_extraer.py`). Las cifras de este informe usan `HUELLA_DIR=docs/zonas_corregidas_2025/huella`.

> **Corregido el 2026-12-25**, después de ver los resultados, al arreglar las [zonas](../zonas_corregidas_2025/README.md). La escudería se sigue reconociendo. Lo que cambia es cuántas tienen un perfil que comparten sus dos pilotos: eran 5 de 10 y son 3. Racing Bulls y Mercedes quedan apenas debajo del corte de 0,8. Este informe decía además que Mercedes frena antes en lentas, y es más tarde.

Es el perfil del auto con su puesta a punto y sus pilotos, no un estilo puro.

## Resultado

**La escudería se reconoce en circuitos no vistos, y también a través del compañero.** La señal es clara en el promedio y desigual por equipo: en 3 de 10 los dos pilotos coinciden.

| prueba | medido | azar | p | antes |
| --- | ---: | ---: | ---: | ---: |
| A. acertar el equipo entre 10, con sus dos pilotos | 50 % | 10 % | 0,001 | 52 % |
| B. acertarlo solo por el compañero | 27 % | 10 % | 0,0006 | 28 % |
| B. rivales más distintos que el compañero | 71 % | 50 % | 0,0003 | 71 % |

A incluye lo propio de cada piloto, que el modelo ya vio en otras carreras. La parte del equipo es B.

| control, sobre B | rivales más distintos | acierto entre 10 | p | ¿se sostiene? |
| --- | ---: | ---: | ---: | --- |
| sin ritmo | 68 % | 22 % | 0,0007 | sí |
| solo pedales | 67 % | 20 % | 0,0013 | sí |
| solo velocidad, sin pedales | 70 % | 27 % | 0,0003 | sí |

No es solo que unos autos sean más rápidos, ni solo la calibración del sensor de pedales. El p es el de la columna de rivales.

## Qué distingue a cada escudería

Diferencias con los otros equipos, de 0,3 IQR o más y del mismo signo en al menos el 70 % de las carreras. «Coast» es rodar sin acelerador ni freno; «trail braking», seguir frenando al entrar en la curva.

| escudería | rasgos de los dos pilotos | rasgos de uno solo, o más débiles en el otro | parecido entre compañeros |
| --- | --- | --- | --- |
| McLaren | la mayor velocidad de ápice; más coast en rápidas y medias | ninguno | 0,87, coinciden |
| Ferrari | muy poco coast; más trail braking; más velocidad de ápice en medias y lentas | más ápice en rápidas (Leclerc) | 0,86, coinciden |
| Kick Sauber | menos velocidad de ápice en medias y lentas; más trail braking en medias | ninguno | 0,83, coinciden |
| Mercedes | frena más tarde en lentas | más ápice en medias, menos trail braking (los dos, cerca del umbral) | 0,797, a medias |
| Racing Bulls | acelerador más suave; más coast en lentas | menos ápice en rápidas (Lawson); más coast en rápidas (Hadjar) | 0,78, a medias |
| Alpine | ninguno | más coast en lentas (Colapinto) | 0,73, a medias |
| Williams | ninguno | poco coast en lentas (Sainz, y casi Albon); menos ápice en rápidas (Sainz) | 0,66, a medias |
| Haas | poco coast en medias y lentas | más trail braking y menos ápice en medias (Ocon); menos ápice en lentas (los dos, cerca del umbral) | 0,65, a medias |
| Aston Martin | menos velocidad de ápice | mucho coast, menos trail braking (Stroll) | 0,52, no coinciden |
| Red Bull | ninguno | mucho ápice (Verstappen); más coast y menos trail braking (Tsunoda) | 0,39, no coinciden |

El parecido es la fracción de rivales más distintos que el compañero; 0,5 es lo que daría un piloto cualquiera.

- **Red Bull no tiene perfil de equipo:** Verstappen y Tsunoda se parecen menos entre sí que a la mayoría de los rivales. Describe a dos pilotos distintos. Descontando el ritmo sube a 0,63, así que una parte es que uno es más rápido.
- **Aston Martin comparte la velocidad de ápice, no el coast:** en rápidas, Stroll se aparta 1,8 IQR y Alonso 0,05. Antes de corregir las zonas, Alonso daba 0,4 y el rasgo contaba como compartido.
- **Alpine queda cerca de la media del campo** en casi todo.
- **El coast de Ferrari no parece del sensor.** Su acelerador en reposo marca 1–5; con el umbral en 15 el rasgo se mantiene (`coast_umbral.csv`, control agregado después de ver los rasgos). En los demás equipos cambia poco, salvo en curvas rápidas: ahí se mide en pocas carreras y Racing Bulls baja de 0,60 a 0,23, Aston Martin de 1,07 a 0,75 y Red Bull sube de 0,09 a 0,47.

## Qué se puede afirmar y qué no

**Sí:**
- En 2025, los compañeros se parecen entre sí más que a los rivales, en circuitos que el modelo no vio y descontado el ritmo.
- Eso coincide con lo que dan los [perfiles de pilotos](../perfiles_pilotos_2025/README.md): los compañeros quedan más cerca que dos pilotos al azar.
- McLaren, Ferrari y Kick Sauber tienen un perfil que comparten sus dos pilotos. Racing Bulls y Mercedes quedan cerca del corte: que entren o no depende de las zonas.

**No:**
- Que sea el auto. Puede ser la puesta a punto, la forma de trabajar del equipo o que contrató a dos pilotos parecidos. Sin cambios de equipo no se separa.
- Que haya tipos de escuderías. Con 10 no alcanza y no se probó.
- Que cada rasgo de la tabla sea firme por separado: son 160 celdas sin prueba individual.
- Que valga para otra temporada.

No contradice la huella entre compañeros: comparten rasgos de equipo y, a la vez, casi todas las parejas se distinguen entre sí.

## Límites

- Sin ritmo es un piso: manejar mejor también hace más rápido, y al descontarlo se saca de más.
- Doohan y las 2 primeras carreras de Tsunoda y Lawson quedan afuera. Alpine es Gasly y Colapinto; Red Bull, Verstappen y Tsunoda.
- Algunas métricas se miden en pocas carreras. Los de coast en curvas rápidas salen de 8 o 9.

## Archivos

`rasgos.csv` (equipo por métrica, con intervalo y cada piloto), `por_equipo.csv`, `coast_umbral.csv` y `resumen.json`.
