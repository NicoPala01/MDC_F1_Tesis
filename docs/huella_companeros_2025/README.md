# Huella entre compañeros: Italia y Baréin 2025

Reglas en [`protocolo.md`](protocolo.md), commit `edcc87a`, anterior a la corrida. Es una prueba con dos circuitos: justifica seguir, no concluye.

## Resultado

Un modelo que aprende a distinguir a dos compañeros en un circuito los reconoce en el otro con AUC medio **0,741** (0,5 es azar). Pasa en 7 de 8 duplas, sign-flip exacto p = 0,012. Se cumple la regla declarada.

| variante | duplas | AUC de transferencia | sobre 0,5 | p |
| --- | ---: | ---: | ---: | ---: |
| principal, 16 columnas | 8 | 0,741 | 7 | 0,012 |
| solo forma, sin velocidad de ápice | 8 | 0,689 | 7 | 0,027 |
| aire limpio | 3 | 0,754 | 3 | 0,125 |
| control: vuelta, neumático y tráfico | 8 | 0,505 | 4 | 0,465 |

| dupla | dentro de Italia | dentro de Baréin | transferencia |
| --- | ---: | ---: | ---: |
| ALO–STR | pocas vueltas | 0,956 | 0,973 |
| HAD–LAW | 0,781 | 0,899 | 0,842 |
| BEA–OCO | 0,960 | 0,983 | 0,839 |
| TSU–VER | 1,000 | 0,966 | 0,831 |
| HAM–LEC | 0,892 | 0,913 | 0,764 |
| NOR–PIA | 0,779 | 0,834 | 0,751 |
| ANT–RUS | 0,917 | 0,951 | 0,606 |
| ALB–SAI | 0,665 | 0,997 | 0,318 |

Dentro de cada carrera, el p por bloques es menor que 0,05 en 14 de las 15 celdas medidas. La excepción es ALB–SAI en Italia (p = 0,085). Los 145 pares de equipos distintos dan 0,812 de media.

## Chequeos posteriores, exploratorios

Escritos después de ver el resultado (`robustez_exploratoria.csv`). No deciden.

- Al sacar de a una familia de métricas, la media queda entre 0,685 y 0,748. Al sacar de a una dupla, no baja de 0,707.
- La familia que más traslada por sí sola es el coast (0,721). El acelerador solo casi no traslada (0,552).

## Límites

- **Aire limpio quedó en 3 duplas.** Acompaña en el valor medio, que es lo que pedía el protocolo, pero con 3 duplas el p mínimo posible es 0,125.
- **ALB–SAI se invierte:** se distinguen casi siempre en Baréin, pero al revés que en Italia. No hay explicación medida.
- Un auto con especificación o setup distinto y estable entre carreras daría la misma señal. Tampoco se separa habilidad de estilo.
- Son 8 duplas y 2 circuitos. ALO tiene 20 vueltas en Italia.

## Validación de la carga

`livetiming.formula1.com` no es accesible desde el entorno de la prueba. `scripts/archive_session.py` recupera las muestras de `car_data` del export público TracingInsights-Archive/2025 (commit `f7a5324`) y corre el pipeline sin cambios.

| Italia, corrida suelta | publicado | esta corrida |
| --- | ---: | ---: |
| vueltas / pilotos | 842 / 19 | 842 / 19 |
| k | 3 | 3 |
| silueta | 0,1330 | 0,1337 |
| Davies-Bouldin | 1,9864 | 1,9865 |
| tamaños | 349, 266, 227 | 353, 276, 213 |

Estilos discretos, matriz de temporada, 50 réplicas:

| carrera | vueltas | k | silueta | permutación | gaussiano | cópula | supera los tres |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Italia | 867 | 3 | 0,140 | 100 | 100 | 90 | no |
| Baréin | 924 | 2 | 0,170 | 100 | 100 | 85 | no |

`docs/temporada_2025.md` publica Italia con la misma silueta y percentil 96 contra la cópula, «sí». Con una carga casi idéntica queda en 90, «no»: esa conclusión no es estable.

La corrida suelta de Baréin conserva 45 de 924 vueltas y 2 pilotos, porque `fast__brake_point_rel` falta en casi todas. La de temporada saca esa columna. `--circuit` no sirve hoy para Baréin.

## Reproducir

```bash
python scripts/prueba_archivo_2025.py --archive /ruta/2025 --event "Italian Grand Prix"
python scripts/huella_companeros_2025.py      # sin red: lee los CSV versionados
python scripts/huella_robustez_2025.py
```
