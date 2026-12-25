# Huella entre compañeros: temporada 2025

> **Agregado el 2026-12-25.** Con las [zonas corregidas](../zonas_corregidas_2025/README.md) el AUC medio da 0,746, también en las 10 duplas y con las cuatro condiciones cumplidas. Este informe queda como estaba: 0,737 es la cifra confirmatoria.

Reglas en [`protocolo_temporada.md`](protocolo_temporada.md), commit `15078d0`, anterior a medir estas carreras. La primera prueba, con Italia y Baréin, está en [`README.md`](README.md).

## Resultado

Se cumplen las cuatro condiciones. A un piloto se lo reconoce frente a su compañero en carreras que el modelo no usó para aprender, con AUC medio **0,737** (0,5 es azar). Pasa en las 10 duplas; el sign-flip da el mínimo posible, p = 1/1024.

| condición | duplas | AUC medio | sobre 0,5 | p | pasa |
| --- | ---: | ---: | ---: | ---: | --- |
| principal | 10 | 0,737 | 10 | 0,001 | sí |
| solo forma, sin velocidad de ápice | 10 | 0,723 | 10 | 0,001 | sí |
| aire limpio | 10 | 0,749 | 10 | 0,001 | sí |
| supera al control de vuelta, neumático y tráfico | 10 | control 0,528 | 6 | 0,001 | sí |

Deciden 19 carreras; Miami no aporta ninguna dupla con 15 vueltas por piloto. Italia y Baréin, que no deciden, dan 0,801 y 0,736.

## Por dupla

El p rompe la repetición entre carreras y conserva la diferencia dentro de cada una. Es descriptivo; 0,005 es el mínimo con 200 intercambios. Con 2000 y corrección de Holm, 9 de 10 duplas quedan por debajo de 0,05 y ANT–RUS no ([`revision.md`](revision.md)). Los rasgos son del primer piloto respecto del segundo, con al menos 0,3 IQR y el mismo signo en al menos 70 % de las carreras.

| dupla | carreras | AUC | p | sobre 0,5 | rasgos que se repiten |
| --- | ---: | ---: | ---: | ---: | --- |
| TSU–VER | 14 | 0,906 | 0,005 | 14 | menos velocidad de ápice, más coast, acelerador más suave en lentas |
| ALO–STR | 15 | 0,878 | 0,005 | 15 | frena más tarde en medias, menos coast, más trail braking, acelera más fuerte |
| BEA–OCO | 18 | 0,869 | 0,005 | 17 | más velocidad de ápice en medias, más coast, menos trail braking |
| HAM–LEC | 17 | 0,750 | 0,005 | 17 | frena antes en lentas, más trail braking, menos ápice en medias |
| ALB–SAI | 15 | 0,733 | 0,005 | 14 | menos trail braking, más coast, menos acelerador a fondo |
| COL–GAS | 13 | 0,701 | 0,005 | 12 | más coast y trail braking en lentas, menos acelerador a fondo |
| BOR–HUL | 15 | 0,685 | 0,005 | 13 | menos coast |
| HAD–LAW | 15 | 0,668 | 0,020 | 12 | más coast en medias |
| NOR–PIA | 16 | 0,611 | 0,030 | 12 | ninguno llega al umbral |
| ANT–RUS | 16 | 0,570 | 0,129 | 11 | ninguno llega al umbral |

A Antonelli y Russell no se los distingue de forma estable. ALB–SAI, que en la primera prueba salía invertida, se sostiene con más carreras: Azerbaiyán es la única de las 15 que da al revés.

## Qué se puede afirmar

Hay una diferencia de manejo entre compañeros que se repite de circuito a circuito en 2025. No se explica solo por velocidad de ápice, tráfico, neumático ni momento de la carrera. El control de este protocolo no incluía ritmo ni posición; [`factores.md`](factores.md) los agrega y la huella se sostiene en 0,732. Es compatible con un estilo **continuo y relativo al compañero**. No contradice que no haya grupos discretos: que dos pilotos se distingan no implica que existan clases.

## Límites

- No separa estilo de un setup o una especificación del auto que se mantenga todo el año, ni de habilidad. En TSU–VER el control también distingue (0,731), así que ahí parte de la señal puede ser posición en carrera.
- El resultado es por dupla. No ordena ni compara pilotos de equipos distintos.
- Una sola temporada y 10 duplas.
- Los rasgos son descriptivos y no llevan prueba.

## Datos

Export público TracingInsights-Archive/2025, commit `f7a5324`, con `scripts/archive_session.py`. El número de vueltas coincide exactamente con `docs/clasificacion_pilotos_zoi_2025/por_gp.csv` en 10 de las 19 carreras. La mayor diferencia es Ciudad de México, 940 contra 1079.

```bash
python scripts/prueba_archivo_2025.py --archive /ruta/2025 --event "Dutch Grand Prix" --replicates 0
python scripts/huella_temporada_2025.py      # sin red: lee los CSV versionados
```
