# Revisión del código y del análisis

> **Agregado el 2026-12-25.** Esta revisión no vio dos fallas de las zonas: ventanas de salida invertidas en 17 carreras, y Hungría sin ventanas propias. Las cifras de abajo son las de ese momento y no se reescriben. La repetición con las zonas corregidas está en [`zonas_corregidas_2025`](../zonas_corregidas_2025/README.md): el resultado principal pasa de 0,737 a 0,746 y todo corregido, de 0,773 a 0,776. La cifra confirmatoria sigue siendo 0,737.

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

**1. Un tercio de las zonas no son curvas para estas métricas.** En 80 de 239 zonas el auto no tiene un mínimo de velocidad adentro de la ventana o casi no frena: 61 de 87 rápidas, 15 de 67 medias y 4 de 85 lentas. Ahí la «velocidad de ápice» es la del borde de la ventana. Consecuencia: `factores.md` decía que las curvas rápidas aportan el 1 % de la señal, y con zonas válidas aportan el 23 %. *Corregido en ese informe; y en el pipeline (`real_corners_only`).* El clustering se volvió a correr y la conclusión no cambia.

**2. En algunas duplas la diferencia está en los pedales y casi no en la velocidad.** Con velocidad sola, TSU–VER queda en 0,912, BOR–HUL en 0,678 y HAM–LEC en 0,660, pero BEA–OCO baja de 0,869 a 0,546 y COL–GAS de 0,701 a 0,541. Hay dos lecturas: dos técnicas que dan la misma velocidad, o una calibración distinta del sensor en cada auto. Un indicio favorece la primera: Ocon pisa freno y acelerador a la vez en el 13,5 % de sus muestras de frenada contra 4,2 % de Bearman (más en 19 de 21 carreras), pero no aparece acelerando con el freno marcado mucho más que él (3,8 % y 3,4 %), que es lo que haría un canal trabado. No alcanza para descartar la segunda.

**3. No se puede separar piloto de setup.** Un reglaje que el piloto repite todo el año da la misma huella. Con una sola temporada y sin cambios de equipo no tiene arreglo: hay que decir «piloto con su auto», no «estilo puro».

## Media

**4. El pipeline centra por tipo de curva, no por curva.** Si un piloto no frena en una curva, su mediana compara curvas distintas que la de su compañero. Centrar por curva sube el AUC a 0,758. *Corregido en el pipeline (`corner_centering`).*

**5. Una métrica faltante descarta la vuelta entera, y no al azar.** Sainz en México conserva 13 de 58 vueltas, porque en el 78 % no tiene punto de frenada en curvas medias. También pierden muchas Canadá, Miami y Las Vegas (Russell, Norris, Verstappen y Antonelli quedan en 0). No cambia la huella (0,737), pero sí quiénes entran al clustering de esas carreras. *Corregido (`min_column_coverage`): si una métrica falta en más del 5 % de las vueltas, sale la métrica. En las 24 carreras entran 22.059 vueltas en vez de 20.377.*

**6. Descontar el ritmo puede descontar de más.** Frenar mejor hace más rápida la vuelta, así que el ritmo es en parte consecuencia del manejo. En TSU–VER la versión corregida baja de 0,928 a 0,736 al descontarlo. El valor ajustado es un piso, no el valor «limpio».

**7. Son 10 duplas.** El p entre duplas es el mínimo posible (1/1024) y no puede decir más. Los p de cada dupla no estaban corregidos por hacer 10 pruebas. *Corregido con 2000 permutaciones y Holm (`permutaciones_2000.csv`): 9 de 10 duplas quedan por debajo de 0,05. La que no llega es ANT–RUS (p = 0,13).* NOR–PIA (0,045) y HAD–LAW (0,039) pasan con poco margen.

| dupla | AUC | p | p con Holm |
| --- | ---: | ---: | ---: |
| TSU–VER | 0,906 | 0,0005 | 0,005 |
| ALO–STR | 0,878 | 0,0005 | 0,005 |
| BEA–OCO | 0,869 | 0,0005 | 0,005 |
| HAM–LEC | 0,750 | 0,0005 | 0,005 |
| ALB–SAI | 0,733 | 0,0020 | 0,010 |
| COL–GAS | 0,701 | 0,0005 | 0,005 |
| BOR–HUL | 0,685 | 0,0025 | 0,010 |
| HAD–LAW | 0,668 | 0,0130 | 0,039 |
| NOR–PIA | 0,611 | 0,0225 | 0,045 |
| ANT–RUS | 0,570 | 0,1309 | 0,131 |

## Leve

**8. Frenada recortada.** El freno ya estaba pisado al abrir la ventana en el 3 % de las vueltas, y en más del 20 % en 5 zonas. Efecto nulo en el promedio.

**9. Acelerador en reposo.** En los Ferrari, y a veces en otros, el canal suele descansar en 1–5. El umbral de 5 alcanza en general; con 15 el resultado no empeora.

**10. Velocidad del código.** La extracción tardaba 4 minutos por carrera y ahora 1, con salida idéntica en México. El ahorro está en `huella_extraer.py`, no en el pipeline.

**11. Valor 104 en el acelerador.** Es dato inválido y se cuenta como a fondo. Es el 0,09 % de las muestras; el único caso con peso es Russell en Baréin (21 %), que no está entre las 19 carreras que deciden la huella, pero sí en la prueba inicial de Italia y Baréin. *No se corrigió: queda como límite.*

## Qué estaba fijado antes y qué no

| análisis | estado |
| --- | --- |
| huella en la temporada (`temporada.md`) | reglas fijadas antes de medir |
| pruebas 1 a 4 | criterio fijado antes de medir, después del principal |
| pruebas 5 a 7 | agregadas al ver las figuras; criterio fijado antes de medir su efecto |
| factores, ejemplos, freno con acelerador | exploratorio |

## Estado final

Las tres mejoras que había pedido esta revisión están hechas:

1. El pipeline usa curvas reales y centra por curva, y el clustering de 2025 se volvió a correr: [`clustering_corregido_2025`](../clustering_corregido_2025/README.md). Sigue sin haber estilos discretos.
2. Las duplas tienen 2000 permutaciones y corrección por 10 pruebas.
3. Una métrica poco medida ya no descarta la vuelta.

Lo que estos datos no pueden resolver y queda como límite:

- **Piloto o setup** (punto 3).
- **Técnica o calibración del sensor** en BEA–OCO y COL–GAS (punto 2).
- **Una sola temporada y 10 duplas:** describe 2025, no a los pilotos en general.
- **El freno es encendido o apagado**, a unas 4 muestras por segundo: no hay presión de pedal.
