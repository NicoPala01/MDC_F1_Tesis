# ¿Se agrupan los pilotos en perfiles? Temporada 2025

Un perfil por piloto con 16 métricas de 21 carreras secas: 20 pilotos, 2 por equipo. Reglas en [`protocolo.md`](protocolo.md), anteriores a la medición. Se reproduce con `scripts/perfiles_pilotos_2025.py` (unos 25 minutos con 4 núcleos; necesita las matrices de `clustering_corregido_2025.py matrices`).

> **Corregido el 2026-12-25**, después de ver los resultados. Cambiaron las [zonas](../zonas_corregidas_2025/README.md) y tres pasos del cálculo: 5.000 reinicios de K-means en vez de 20, el parecido entre compañeros medido sin usar grupos, y una simulación de potencia que antes exageraba. Las condiciones para afirmar perfiles son las mismas y **la conclusión también**. Cambian el mejor reparto y la potencia, que es mucho menor que la informada.

## Resultado

**No aparecen perfiles de pilotos.** El mejor reparto no es más firme que el azar y cambia al cambiar de carreras. Lo que sí aparece es que los compañeros se parecen.

| pregunta | medido | hacía falta | ¿cumple? | antes |
| --- | --- | --- | --- | --- |
| A. ¿Más firmes que el azar? | silueta 0,244 con 2 grupos | más de 0,160 (permutación), 0,297 (gaussiano) y 0,277 (cópula) | no, supera 1 de 3 | 0,181 con 3 grupos |
| B. ¿Estables entre mitades de la temporada? | ARI mediano 0,19 | 0,5 o más, y más de 0,800 | no | 0,27 |
| C. ¿Se parecen los compañeros? | distancia media 4,42 | por azar, 5,55 | sí, p = 0,0005 | se medía con los grupos |
| D. ¿Hay grupos al sacar el auto? | silueta 0,158 | más de 0,296 | no | 0,135 |

Superar solo la permutación dice que las métricas están relacionadas entre sí, no que haya grupos. Los cinco análisis de sensibilidad (Ward, componentes principales, sin velocidad de ápice, 24 carreras y matriz original) dan lo mismo: superan la permutación y no los otros dos nulos.

**Reinicios.** Con 20, 100 semillas daban 12 repartos distintos. Con 5.000 dan todas el mismo. La estabilidad entre mitades (B) y su referencia también usan 5.000; con 20 dan lo mismo: 0,19 y 0,80.

## El mejor reparto, solo descriptivo

No son perfiles: no pasó ninguna de las dos pruebas.

| grupo | pilotos | qué tiene de distinto |
| --- | --- | --- |
| 1 | los otros 17 | cerca de la media en todo |
| 2 | STR, HAD, LAW | abren el acelerador más despacio, más coast, menos trail braking y menos velocidad de ápice |

Es más un trío que se aparta que dos tipos de piloto. El único equipo partido es Aston Martin, pero con un reparto de 17 y 3 eso no dice nada: por azar quedarían juntos 7,3 de 10 equipos (p = 0,16). Por eso C se mide con la distancia entre perfiles, que no depende de los grupos.

## Cuánto pesa el auto

La correlación entre compañeros es alta en coast en curvas lentas y medias (0,80 y 0,59) y en velocidad de ápice (0,52 a 0,55), y no aparece en el punto de frenada (−0,33 y 0,10). Con corrección de Holm solo el coast en curvas lentas queda por debajo de 0,05 (p = 0,038), así que el detalle por métrica es orientativo. Antes era el coast en rápidas, que con las zonas corregidas baja a 0,18. El detalle está en `peso_del_auto.csv`.

«Auto» quiere decir equipo: incluye también lo que los dos compañeros comparten por setup, instrucciones o ritmo.

## Qué se puede afirmar y qué no

**Sí:** con 2025 no hay evidencia de perfiles de pilotos, y los compañeros se parecen más que dos pilotos al azar.

**No:** que los perfiles no existan. La prueba casi no detecta grupos con 20 pilotos:

| separación entre grupos (en desvíos) | 2 grupos | 3 grupos |
| ---: | ---: | ---: |
| 4 | 0,5 % | 1,0 % |
| 6 | 4,0 % | 0,5 % |
| 8 | 13,0 % | 1,5 % |
| 12 | 59,5 % | 4,0 % |
| 20 | 95,5 % | 19,0 % |

Es el porcentaje de veces que se detectan grupos simulados, sobre 200 temporadas por caso, frente al nulo gaussiano recalculado en cada una. Sin grupos, la prueba se equivoca en el 2 %. La versión anterior comparaba con el umbral de los datos reales y daba hasta 79 %. El nulo copia las correlaciones de los datos, y si hay grupos, su separación pasa a ser parte de esas correlaciones.

## Cómo encaja con la huella entre compañeros

No se contradicen. La huella dice que dos pilotos del mismo auto se distinguen de forma repetida; esto dice que esas diferencias no caen en unos pocos tipos. Es lo que se espera si el estilo es continuo y propio de cada piloto, aunque esta prueba no lo demuestra.

## Límites

- Los pilotos no cambian de auto en la temporada, salvo Tsunoda y Lawson, con 2 carreras que se sacaron. Piloto y equipo no se pueden separar del todo.
- Algunas métricas se miden en pocas carreras: el trail braking en rápidas, en 7 como máximo por piloto, y el acelerador a fondo en rápidas, en 2. Esa última caída es el costo de dejar sin medir las salidas que no tienen lugar. Sin esa métrica el mejor reparto vuelve a tener tres grupos (silueta 0,173) y tampoco supera el nulo gaussiano (0,308); los compañeros se siguen pareciendo. Es un control agregado después de ver los resultados.
- Restar el equipo (D) saca también lo que los dos compañeros tengan en común como pilotos.
- Más pilotos por temporada no hay. Juntar temporadas daría más datos, pero mezcla autos distintos, y el trabajo se limitó a 2025.

## Archivos

`perfiles.csv` (perfil de cada piloto, en unidades del campo; `grupo_descriptivo` 0 y 1 son los grupos 1 y 2), `peso_del_auto.csv`, `potencia.csv` y `resumen.json`.
