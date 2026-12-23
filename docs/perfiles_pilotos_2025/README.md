# ¿Se agrupan los pilotos en perfiles? Temporada 2025

Un perfil por piloto con 16 métricas de 21 carreras secas: 20 pilotos, 2 por equipo. Reglas en [`protocolo.md`](protocolo.md), anteriores a la medición. Se reproduce con `scripts/perfiles_pilotos_2025.py` (3 minutos; necesita las matrices de `clustering_corregido_2025.py matrices`).

## Resultado

**No aparecen perfiles de pilotos.** El mejor reparto no es más firme que el azar, cambia al cambiar de carreras y sigue a los equipos.

| pregunta | medido | hacía falta | ¿cumple? |
| --- | --- | --- | --- |
| A. ¿Más firmes que el azar? | silueta 0,181 con 3 grupos | más de 0,153 (permutación), 0,287 (gaussiano) y 0,299 (cópula) | no, supera 1 de 3 |
| B. ¿Estables entre mitades de la temporada? | ARI mediano 0,27 | 0,5 o más, y más de 0,667 | no |
| C. ¿Siguen al equipo? | 9 de 10 equipos quedan juntos | por azar serían 3,4 | sí, p = 0,0001 |
| D. ¿Hay grupos al sacar el auto? | silueta 0,135 | más de 0,305 | no |

Superar solo la permutación dice que las métricas están relacionadas entre sí, no que haya grupos. Los cinco análisis de sensibilidad (Ward, componentes principales, sin velocidad de ápice, 24 carreras y matriz original) dan lo mismo: superan la permutación y no los otros dos nulos.

## El mejor reparto, solo descriptivo

No son perfiles: no pasó ninguna de las dos pruebas.

| grupo | pilotos | qué tiene de distinto |
| --- | --- | --- |
| 1 | COL, GAS, HAM, LEC, BEA, OCO, BOR, HUL, ALB, SAI | menos coast, más trail braking |
| 2 | NOR, PIA, ANT, RUS, VER | más velocidad de ápice, más coast |
| 3 | ALO, STR, HAD, LAW, TSU | menos velocidad de ápice, más coast, menos trail braking |

El único equipo partido es Red Bull. El grupo 2 junta a McLaren, Mercedes y Verstappen, los de mayor velocidad de ápice, que depende mucho del auto.

## Cuánto pesa el auto

La correlación entre compañeros es alta en coast (0,60 a 0,78), velocidad de ápice (0,51 a 0,57) y trail braking (0,37 a 0,52), y nula en el punto de frenada (−0,34 y −0,04). Con corrección de Holm solo el coast en curvas rápidas queda por debajo de 0,05 (p = 0,030), así que el detalle por métrica es orientativo. El detalle está en `peso_del_auto.csv`.

«Auto» quiere decir equipo: incluye también lo que los dos compañeros comparten por setup, instrucciones o ritmo.

## Qué se puede afirmar y qué no

**Sí:** con 2025 no hay evidencia de perfiles de pilotos, y el parecido que se ve entre pilotos es sobre todo el de compartir equipo.

**No:** que los perfiles no existan. La prueba tiene poca potencia con 20 pilotos:

| separación entre grupos (en desvíos) | 2 grupos | 3 grupos |
| ---: | ---: | ---: |
| 4 | 11 % | 34 % |
| 6 | 34 % | 71 % |
| 8 | 64 % | 79 % |

Es el porcentaje de veces que se detectan grupos simulados. Ni con 8 desvíos se llega al 80 %. Solo se detectarían grupos muy separados, y ni siquiera siempre.

## Cómo encaja con la huella entre compañeros

No se contradicen. La huella dice que dos pilotos del mismo auto se distinguen de forma repetida; esto dice que esas diferencias no caen en unos pocos tipos. Es lo que se espera si el estilo es continuo y propio de cada piloto, aunque esta prueba no lo demuestra.

## Límites

- Los pilotos no cambian de auto en la temporada, salvo Tsunoda y Lawson, con 2 carreras que se sacaron. Piloto y equipo no se pueden separar del todo.
- Algunas métricas se miden en pocas carreras; el trail braking en rápidas, en 7.
- Restar el equipo (D) saca también lo que los dos compañeros tengan en común como pilotos.
- Más pilotos por temporada no hay. Juntar temporadas daría más datos, pero mezcla autos distintos, y el trabajo se limitó a 2025.

## Archivos

`perfiles.csv` (perfil de cada piloto, en unidades del campo; `grupo_descriptivo` 0, 1 y 2 son los grupos 1, 2 y 3), `peso_del_auto.csv`, `potencia.csv` y `resumen.json`.
