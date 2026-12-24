# Perfil de las escuderías 2025

En qué se diferencia cada equipo del resto, y si se repite en circuitos nuevos y en sus dos pilotos. 21 carreras secas, 20 pilotos, 16 métricas. Reglas en [`protocolo.md`](protocolo.md), anteriores a la medición. Se reproduce con `scripts/perfiles_escuderias_2025.py` (medio minuto; necesita las matrices de `clustering_corregido_2025.py` y las tablas de `huella_extraer.py`).

Es el perfil del auto con su puesta a punto y sus pilotos, no un estilo puro.

## Resultado

**La escudería se reconoce en circuitos no vistos, y también a través del compañero.** La señal es clara en el promedio y desigual por equipo: en 5 de 10 los dos pilotos coinciden.

| prueba | medido | azar | p |
| --- | ---: | ---: | ---: |
| A. acertar el equipo entre 10, con sus dos pilotos | 52 % | 10 % | 0,001 |
| B. acertarlo solo por el compañero | 28 % | 10 % | 0,0003 |
| B. rivales más distintos que el compañero | 71 % | 50 % | 0,0004 |

A incluye lo propio de cada piloto, que el modelo ya vio en otras carreras. La parte del equipo es B.

| control, sobre B | rivales más distintos | acierto entre 10 | p | ¿se sostiene? |
| --- | ---: | ---: | ---: | --- |
| sin ritmo | 68 % | 23 % | 0,0005 | sí |
| solo pedales | 67 % | 20 % | 0,0011 | sí |
| solo velocidad, sin pedales | 69 % | 24 % | 0,0007 | sí |

No es solo que unos autos sean más rápidos, ni solo la calibración del sensor de pedales. El p es el de la columna de rivales.

## Qué distingue a cada escudería

Diferencias con los otros equipos, de 0,3 IQR o más y del mismo signo en al menos el 70 % de las carreras. «Coast» es rodar sin acelerador ni freno; «trail braking», seguir frenando al entrar en la curva.

| escudería | rasgos de los dos pilotos | rasgos de uno solo, o más débiles en el otro | parecido entre compañeros |
| --- | --- | --- | --- |
| Ferrari | muy poco coast; más trail braking; más velocidad de ápice en medias y lentas | más ápice y más a fondo en rápidas (Leclerc) | 0,85, coinciden |
| McLaren | la mayor velocidad de ápice; más coast en rápidas y medias | acelera más fuerte en medias (Piastri) | 0,86, coinciden |
| Kick Sauber | menos velocidad de ápice; más trail braking en medias | — | 0,85, coinciden |
| Racing Bulls | acelerador más suave; más coast en lentas | menos ápice en rápidas (Lawson); más coast en rápidas (Hadjar) | 0,85, coinciden |
| Mercedes | frena antes en lentas | más ápice en medias, menos trail braking (los dos, cerca del umbral) | 0,82, coinciden |
| Haas | poco coast | más trail braking y menos ápice en medias (Ocon); menos ápice en lentas (Bearman, y casi Ocon) | 0,67, a medias |
| Williams | poco coast en lentas | menos acelerador a fondo (Albon); menos ápice (Sainz) | 0,65, a medias |
| Alpine | ninguno | ninguno | 0,61, a medias |
| Aston Martin | menos velocidad de ápice; más coast en rápidas | mucho coast en medias y lentas, menos trail braking (Stroll) | 0,53, no coinciden |
| Red Bull | ninguno | mucho ápice (Verstappen); más coast y menos trail braking (Tsunoda) | 0,36, no coinciden |

El parecido es la fracción de rivales más distintos que el compañero; 0,5 es lo que daría un piloto cualquiera.

- **Red Bull no tiene perfil de equipo:** Verstappen y Tsunoda se parecen menos entre sí que a la mayoría de los rivales. Describe a dos pilotos distintos. Descontando el ritmo sube a 0,61, así que una parte es que uno es más rápido.
- **Aston Martin comparte la dirección, no la magnitud:** los dos tienen más coast en rápidas, pero Stroll 1,5 y Alonso 0,4.
- **Alpine queda cerca de la media del campo** en todo.
- **El coast de Ferrari no parece del sensor.** Su acelerador en reposo marca 1–5; con el umbral en 15 el rasgo se mantiene (`coast_umbral.csv`, control agregado después de ver los rasgos). Los demás también, salvo el de Racing Bulls en rápidas, que baja de 0,50 a 0,20.

## Qué se puede afirmar y qué no

**Sí:**
- En 2025, los compañeros se parecen entre sí más que a los rivales, en circuitos que el modelo no vio y descontado el ritmo.
- Eso ayuda a entender por qué el mejor reparto de pilotos seguía a los equipos.
- Ferrari, McLaren, Kick Sauber, Racing Bulls y Mercedes tienen un perfil que comparten sus dos pilotos.

**No:**
- Que sea el auto. Puede ser la puesta a punto, la forma de trabajar del equipo o que contrató a dos pilotos parecidos. Sin cambios de equipo no se separa.
- Que haya tipos de escuderías. Con 10 no alcanza y no se probó.
- Que cada rasgo de la tabla sea firme por separado: son 160 celdas sin prueba individual.
- Que valga para otra temporada.

No contradice la huella entre compañeros: comparten rasgos de equipo y, a la vez, casi todas las parejas se distinguen entre sí.

## Límites

- Sin ritmo es un piso: manejar mejor también hace más rápido, y al descontarlo se saca de más.
- Doohan y las 2 primeras carreras de Tsunoda y Lawson quedan afuera. Alpine es Gasly y Colapinto; Red Bull, Verstappen y Tsunoda.
- Algunas métricas se miden en pocas carreras. Los de acelerador a fondo de Williams salen de 9 y 10.

## Archivos

`rasgos.csv` (equipo por métrica, con intervalo y cada piloto), `por_equipo.csv`, `coast_umbral.csv` y `resumen.json`.
