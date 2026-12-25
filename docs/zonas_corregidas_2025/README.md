# Corrección de las zonas 2025: qué cambió

Hungría y Canadá tenían zonas mal puestas (issue 10), y una falla general invertía 39 salidas en 17 carreras. Las reglas y el detalle de cada falla están en [`protocolo.md`](protocolo.md), **escrito después de ver los resultados**. Se recalcularon las 24 carreras.

## Resultado

**Ninguna conclusión de la tesis cambia.** Sigue sin haber perfiles de pilotos ni estilos de vueltas, los compañeros se siguen distinguiendo y las escuderías se siguen reconociendo. Cambian dos resultados que dependían de las zonas:

- **El mejor reparto de pilotos**, que no pasa la prueba en ninguna versión, tenía tres grupos y ahora tiene dos: Stroll, Hadjar y Lawson por un lado, los otros 17 por el otro.
- **Las escuderías cuyos dos pilotos coinciden** eran cinco y son tres. Racing Bulls y Mercedes quedan apenas debajo del corte.

La columna «antes» de los perfiles de pilotos ya tiene los 5.000 reinicios de K-means, para que la diferencia sea solo la de las zonas.

La huella confirmatoria sigue siendo **0,737**, con las zonas de su momento ([`temporada.md`](../huella_companeros_2025/temporada.md)). El 0,746 es una corrección posterior.

| | antes | con las zonas corregidas |
| --- | ---: | ---: |
| zonas en las 24 carreras | 285 | 281 |
| curvas reales | 190 | 179 |
| vueltas, matriz original | 20.377 | 20.855 |
| vueltas, matriz corregida | 22.059 | 22.092 |
| huella: AUC medio, 10 duplas | 0,737 | 0,746 |
| huella con todas las correcciones | 0,773 | 0,776 |
| huella solo con velocidad | 0,629 (10 de 10 sobre 0,5) | 0,621 (9 de 10) |
| perfiles de pilotos: silueta del mejor reparto | 0,190 con 3 grupos | 0,244 con 2 grupos |
| perfiles de pilotos: lo que hacía falta (nulo gaussiano) | 0,288 | 0,297 |
| compañeros: distancia media entre perfiles (azar 5,55) | 4,44 | 4,42 |
| escuderías: acierto solo por el compañero (azar 10 %) | 28 % | 27 % |
| escuderías con un perfil que comparten sus dos pilotos | 5 de 10 | 3 de 10 |
| vueltas: carreras que superan los tres nulos con K-means | 1 de 24 | 2 de 24 |
| vueltas: carreras con consenso | 0 de 24 | 0 de 24 |
| vueltas: compañeros más cerca que el azar | 18 de 24 | 18 de 24 |

## Huella entre compañeros

Se cumplen otra vez las cuatro condiciones: principal 0,746, sin velocidad de ápice 0,728, aire limpio 0,758 y control 0,532, todas con las 10 duplas sobre 0,5 salvo el control (6). Entran 17.353 vueltas en las 19 carreras.

| dupla | antes | ahora | p con Holm |
| --- | ---: | ---: | ---: |
| TSU–VER | 0,906 | 0,894 | 0,005 |
| BEA–OCO | 0,869 | 0,882 | 0,005 |
| ALO–STR | 0,878 | 0,881 | 0,005 |
| HAM–LEC | 0,750 | 0,747 | 0,005 |
| COL–GAS | 0,701 | 0,717 | 0,005 |
| HAD–LAW | 0,668 | 0,712 | 0,015 |
| ALB–SAI | 0,733 | 0,705 | 0,015 |
| BOR–HUL | 0,685 | 0,686 | 0,015 |
| NOR–PIA | 0,611 | 0,646 | 0,015 |
| ANT–RUS | 0,570 | 0,594 | 0,058 |

Igual que antes, 9 de 10 duplas quedan por debajo de 0,05 y ANT–RUS no.

- **COL–GAS** solo con velocidad da 0,495: esa diferencia está toda en los pedales. En BEA–OCO queda en 0,579.
- **De dónde sale**, con todas las correcciones: coast 34 %, trail braking 21 %, punto de frenada 20 %, velocidad de ápice 16 %, acelerador a fondo 4 % y ataque de acelerador 4 %. Las dos de acelerador pesaban 12 % y 8 %: se miden en la salida, el tramo que tenía la falla. Por tipo de curva, lentas 51 %, medias 31 %, rápidas 18 %.
- **Ritmo, tráfico y posición:** al descontarlos, 0,746 pasa a 0,735. TSU–VER baja de 0,894 a 0,706.
- **Ejemplos:** la regla elige ahora [otras dos curvas](huella/ejemplos.md) en lugar de las de Imola.

## Opciones medidas y descartadas

Medidas antes de elegir, con un programa provisorio que recortaba las ventanas con una diferencia de pocos metros. Por eso los tres arreglos daban ahí 0,747 y 178 curvas reales.

| opción | AUC medio | por qué no |
| --- | ---: | --- |
| Hungría: corregir solo los dos puntos y dejar las ventanas genéricas | 0,739 | quedan 3 de 13 zonas que no son curvas |
| Hungría: ficha con las curvas 3 y 10 | 0,738 | las dos se hacen a fondo |
| Canadá: unir las curvas 3, 4 y 5 | 0,740 | se sigue perdiendo una métrica |
| solo Hungría y Canadá | 0,740 | deja 39 salidas mal medidas en las otras carreras |
| solo las ventanas | 0,744 | deja Hungría y Canadá como estaban |

Ninguna se eligió ni se descartó por el AUC.

## Costo

Dejar sin medir las salidas que no tienen lugar reduce la cobertura. El acelerador a fondo en curvas rápidas queda en 2 carreras como máximo por piloto; antes eran 11.

## Archivos

- `huella/`: las tablas de la huella con las zonas nuevas, con los mismos nombres que en `huella_companeros_2025`. Las matrices de `sensibilidad/` no se versionan.
- Los informes de [`clustering_corregido_2025`](../clustering_corregido_2025/README.md), [`perfiles_pilotos_2025`](../perfiles_pilotos_2025/README.md) y [`perfiles_escuderias_2025`](../perfiles_escuderias_2025/README.md) ya usan estas zonas. Las tablas anteriores están en el commit `4466bbf`.

```bash
export HUELLA_DIR=docs/zonas_corregidas_2025/huella
cp docs/huella_companeros_2025/contexto_vueltas.csv $HUELLA_DIR/   # no depende de las zonas ni se versiona dos veces
python scripts/clustering_corregido_2025.py matrices --archive /ruta/2025
python scripts/huella_extraer.py --archive /ruta/2025 --year 2025 --out $HUELLA_DIR
python scripts/huella_temporada_2025.py
python scripts/huella_sensibilidad_2025.py
python scripts/huella_factores_2025.py
python scripts/huella_permutaciones_2025.py
python scripts/huella_ejemplos_2025.py --archive /ruta/2025
python scripts/perfiles_pilotos_2025.py
python scripts/perfiles_escuderias_2025.py
python scripts/clustering_corregido_2025.py analisis && python scripts/clustering_corregido_2025.py tablas
python scripts/figuras_tesis_2025.py --salida /ruta/figuras
```
