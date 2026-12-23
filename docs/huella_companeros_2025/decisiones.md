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
