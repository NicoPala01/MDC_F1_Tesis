# Decisiones del análisis de la huella

## Una sola temporada: 2025

Los autos cambian de un año a otro. Mezclar temporadas agregaría una diferencia de auto a la comparación entre pilotos, así que el análisis se queda con 2025, donde cada dupla comparte equipo y temporada. Es una decisión del autor de la tesis (2026-12-23).

**Camino descartado.** Se había escrito un protocolo para repetir la prueba en 2024 (commit `49d94cf`). Se descartó antes de medir: llegaron a extraerse matrices de 9 carreras, pero no se calculó ninguna huella ni otro resultado con ellas. Los archivos se borraron.

**Qué implica.** La huella vale para las duplas de 2025. No se puede afirmar que un piloto la conserve en otra temporada ni al cambiar de equipo.

## Pruebas de sensibilidad (fijadas antes de medirlas)

Se repite el análisis principal sobre las mismas 19 carreras con tres cambios, uno por vez. La sospecha se descarta si el AUC medio sigue en 0,60 o más, el sign-flip entre duplas da p < 0,05 y el AUC medio no baja más de 0,03 frente al principal. La tercera usa otras columnas, así que ahí solo cuentan las dos primeras condiciones.

1. **Vueltas incompletas.** El pipeline descarta la vuelta a la que le falta una métrica, y eso no golpea igual a todos (Sainz en México: 13 de 58). Se conservan, con 0 en lo que falta.
2. **Acelerador en reposo.** En algunos autos el canal descansa en 1–5 y no en 0. Se mide el coast con umbral 15 en vez de 5.
3. **Solo velocidad.** Si la huella saliera de la calibración de los sensores de pedal de cada auto, no debería verse en la velocidad. Se usan seis columnas por tipo de curva, sin freno ni acelerador: velocidad al entrar, mínima, al salir y media de la zona, posición del mínimo y punto donde empieza a caer más de 5 km/h.
4. **Centrado por curva.** El pipeline resta la mediana del tipo de curva, no la de cada curva. Si un piloto no frena en una curva media, su mediana de frenada compara otras curvas que la de su compañero. Se resta la mediana de cada curva antes de resumir, y se conservan las vueltas incompletas. Cuentan las tres condiciones.

### Segunda tanda, agregada después de ver las cuatro primeras y las figuras de ejemplo

Las figuras mostraron dos fallas de medición. Se fijan estas correcciones antes de medir su efecto, con las mismas tres condiciones:

5. **Curvas reales.** En algunas zonas el auto acelera en toda la ventana (Singapur T4), y la «velocidad de ápice» es la del borde. Una zona se conserva si, en la mediana de todo el campo, el mínimo de velocidad cae entre el 5 % y el 95 % del largo y la caída desde la entrada es de 10 km/h o más.
6. **Frenada completa.** Si el freno ya está pisado al empezar la ventana, el punto de frenada queda recortado. Se busca el inicio real hacia atrás, mientras el freno siga pisado.
7. **Todo corregido.** Las correcciones 1, 2, 4, 5 y 6 juntas. Es la matriz que habría que usar si las fallas importan.

## Corregir el pipeline y volver a correr el clustering (fijado antes de correrlo)

La revisión encontró tres fallas que también entran al clustering. Se corrigen con opciones en `config/pipeline_config.yaml`, y quedan activadas:

- `corner_centering: corner`: se resta la mediana de cada curva, no la del tipo de curva.
- `real_corners_only: true`: una zona cuenta si, en la mediana del campo, el mínimo de velocidad cae entre el 5 % y el 95 % del largo y la caída es de 10 km/h o más.
- `min_column_coverage: 0.95`: si una columna falta en más del 5 % de las vueltas, sale la columna y no las vueltas. Es el mismo 0,95 que el proyecto ya usaba en `zone_brake_min_coverage`.

No se cambia el umbral de coast ni la ventana de frenada: su efecto fue nulo o chico.

**Qué se corre.** Las 24 carreras, con la telemetría del archivo público, y dos matrices por carrera: `original` (las tres opciones apagadas) y `corregida`. Así la comparación no mezcla la corrección con el cambio de fuente respecto de lo publicado.

**Con qué reglas.** Las que ya estaban en `docs/decision_metodologica_2025.md`, sin tocar semillas ni réplicas: K-means con los tres nulos, GMM por BIC con dos nulos, grilla de nueve modelos con consenso de al menos la mitad, y perfil continuo con la distancia entre compañeros. El GMM y la grilla se corren solo en la corregida; su referencia es lo publicado.

**Cómo se lee.**

- La conclusión «no hay estilos discretos» cambia solo si alguna carrera supera los tres nulos **y** tiene consenso en la grilla. Es la regla doble ya declarada.
- «Los compañeros se parecen más que el azar» se cuenta como antes, en número de carreras. En `original` y `corregida` se informa el número; no hay umbral nuevo.
- Los informes publicados no se reescriben. Llevan una nota con el enlace a esta corrida.

## Agrupar pilotos y no vueltas

Los agrupamientos anteriores eran de vueltas, carrera por carrera. Nico pidió probar si los pilotos se agrupan en perfiles con toda la temporada. Reglas y resultado en [`perfiles_pilotos_2025`](../perfiles_pilotos_2025/README.md): no aparecen grupos, con poca potencia por ser 20 pilotos.

## Corregir las zonas (2026-12-25, después de ver los resultados)

El issue 10 había dejado abiertas Hungría y Canadá. Al revisarlas apareció una falla general en las ventanas de salida. Se le mostraron al autor tres opciones, con el efecto medido de cada una: aplicar los tres arreglos, corregir solo Hungría y Canadá, o no tocar nada y contarlo como límite. Eligió los tres. Como los resultados ya se conocían, es una corrección y no una prueba nueva. Reglas y cifras en [`zonas_corregidas_2025`](../zonas_corregidas_2025/README.md).
