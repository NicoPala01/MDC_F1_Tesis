# Revisión del código y del análisis

Hecha en rol de revisor de tesis, solo sobre código y datos. Cada sospecha que se podía medir se midió, con los criterios fijados antes en [`decisiones.md`](decisiones.md). Se reproduce con `scripts/huella_extraer.py` y `scripts/huella_sensibilidad_2025.py`.

**Veredicto.** La conclusión principal se sostiene: los compañeros se distinguen con telemetría de otra carrera, y ninguna falla encontrada produce el resultado. Las explicaciones de *por qué* se distinguen eran más firmes de lo que los datos permiten, y una estaba mal.

| prueba | AUC medio | duplas sobre 0,5 | ¿se sostiene? |
| --- | ---: | ---: | --- |
| principal, como se publicó | 0,737 | 10 de 10 | — |
| 1. con las vueltas incompletas | 0,737 | 10 de 10 | sí |
| 2. coast con umbral 15 | 0,748 | 10 de 10 | sí |
| 3. solo velocidad, sin pedales | 0,629 | 10 de 10 | sí |
| 4. centrado por curva | 0,758 | 10 de 10 | sí |
| 5. solo curvas reales | 0,758 | 10 de 10 | sí |
| 6. frenada completa | 0,737 | 10 de 10 | sí |
| 7. todo corregido | 0,773 | 10 de 10 | sí |
| 7, descontando ritmo, tráfico y posición (sin criterio previo) | 0,755 | 10 de 10 | — |

Las correcciones se eligieron después de ver el resultado principal. El 0,773 muestra que la huella no nace de las fallas; **la cifra confirmatoria sigue siendo 0,737**.

## Grave

**1. Un tercio de las zonas no son curvas para estas métricas.** En 80 de 239 zonas el auto no tiene un mínimo de velocidad adentro de la ventana o casi no frena: 61 de 87 rápidas, 15 de 67 medias y 4 de 85 lentas. Ahí la «velocidad de ápice» es la del borde de la ventana. Consecuencia: `factores.md` decía que las curvas rápidas aportan el 1 % de la señal, y con zonas válidas aportan el 23 %. *Corregido en ese informe; falta en el pipeline.* La misma matriz alimenta el clustering, así que conviene filtrar las zonas y volver a correrlo.

**2. En algunas duplas la diferencia está en los pedales y casi no en la velocidad.** Con velocidad sola, TSU–VER queda en 0,912, BOR–HUL en 0,678 y HAM–LEC en 0,660, pero BEA–OCO baja de 0,869 a 0,546 y COL–GAS de 0,701 a 0,541. Hay dos lecturas: dos técnicas que dan la misma velocidad, o una calibración distinta del sensor en cada auto. Un indicio favorece la primera: Ocon pisa freno y acelerador a la vez en el 13,5 % de sus muestras de frenada contra 4,2 % de Bearman (más en 19 de 21 carreras), pero no aparece acelerando con el freno marcado mucho más que él (3,8 % y 3,4 %), que es lo que haría un canal trabado. No alcanza para descartar la segunda.

**3. No se puede separar piloto de setup.** Un reglaje que el piloto repite todo el año da la misma huella. Con una sola temporada y sin cambios de equipo no tiene arreglo: hay que decir «piloto con su auto», no «estilo puro».

## Media

**4. El pipeline centra por tipo de curva, no por curva.** Si un piloto no frena en una curva, su mediana compara curvas distintas que la de su compañero. Centrar por curva sube el AUC a 0,758. *Conviene cambiarlo en el pipeline.*

**5. Una métrica faltante descarta la vuelta entera, y no al azar.** Sainz en México conserva 13 de 58 vueltas, porque en el 78 % no tiene punto de frenada en curvas medias. También pierden muchas Canadá, Miami y Las Vegas (Russell, Norris, Verstappen y Antonelli quedan en 0). No cambia la huella (0,737), pero sí quiénes entran al clustering de esas carreras.

**6. Descontar el ritmo puede descontar de más.** Frenar mejor hace más rápida la vuelta, así que el ritmo es en parte consecuencia del manejo. En TSU–VER la versión corregida baja de 0,928 a 0,736 al descontarlo. El valor ajustado es un piso, no el valor «limpio».

**7. Son 10 duplas.** El p entre duplas es el mínimo posible (1/1024) y no puede decir más. Los p de cada dupla no están corregidos por hacer 10 pruebas y, con 200 permutaciones, no bajan de 0,005: con Holm ninguna queda por debajo de 0,05. *Para afirmar algo de una dupla hacen falta unas 2000 permutaciones.*

## Leve

**8. Frenada recortada.** El freno ya estaba pisado al abrir la ventana en el 3 % de las vueltas, y en más del 20 % en 5 zonas. Efecto nulo en el promedio.

**9. Acelerador en reposo.** En los Ferrari, y a veces en otros, el canal suele descansar en 1–5. El umbral de 5 alcanza en general; con 15 el resultado no empeora.

**10. Velocidad del código.** La extracción tardaba 4 minutos por carrera y ahora 1, con salida idéntica en México. El ahorro está en `huella_extraer.py`, no en el pipeline.

## Qué estaba fijado antes y qué no

| análisis | estado |
| --- | --- |
| huella en la temporada (`temporada.md`) | reglas fijadas antes de medir |
| pruebas 1 a 4 | criterio fijado antes de medir, después del principal |
| pruebas 5 a 7 | agregadas al ver las figuras; criterio fijado antes de medir su efecto |
| factores, ejemplos, freno con acelerador | exploratorio |

## Qué haría ahora, en orden

1. Llevar al pipeline el filtro de curvas reales y el centrado por curva, y volver a correr el clustering de 2025.
2. Subir a 2000 permutaciones por dupla y corregir por 10 pruebas.
3. Conservar las vueltas incompletas o informar cuántas pierde cada piloto.
