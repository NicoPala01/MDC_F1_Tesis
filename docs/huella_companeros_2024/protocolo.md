# Protocolo: la huella entre compañeros en 2024

Escrito después de los informes de 2025 y antes de extraer ninguna métrica de 2024. De 2024 solo se miraron los neumáticos, las vueltas por piloto y la posición de las curvas. Los umbrales no se mueven después.

Datos: `TracingInsights-Archive/2024`, commit `869496d`. Entran las 21 carreras sin `INTERMEDIATE` ni `WET`; quedan afuera Gran Bretaña, Canadá y São Paulo. Extracción, zonas, columnas, modelo y mínimos: los de [`protocolo_temporada.md`](../huella_companeros_2025/protocolo_temporada.md).

## H1. La huella existe también en 2024

Pasa si se cumplen las cinco:

1. Principal: AUC medio ≥ 0,60 y sign-flip entre duplas p < 0,05.
2. Sin velocidad de ápice: media > 0,55 y p < 0,05.
3. Aire limpio: media > 0,55 y p < 0,05 (con menos de 6 duplas, «no evaluable»).
4. Principal mayor que el contexto de vuelta, neumático y tráfico: p < 0,05.
5. Al descontar ritmo, tráfico y posición (como en `factores.md`): AUC medio ≥ 0,60 y p < 0,05.

## H2. La misma dupla se reconoce de un año al otro

Aprender en una temporada y medir en la otra, en los dos sentidos. Solo NOR–PIA y ALO–STR siguieron juntos; con dos duplas es descriptivo.

## H3. El rasgo va con el piloto y no con el auto

- Perfil: mediana entre carreras de la mediana del piloto, en IQR del campo, por columna. Hacen falta 6 carreras de 15 vueltas en cada año con un mismo equipo.
- Para cada piloto que cambió de equipo: distancia (RMS entre columnas) de su perfil 2025 al de los pilotos que en 2024 ocupaban ese equipo, en promedio, menos la distancia a su propio perfil 2024. Mayor que 0 favorece al piloto; menor que 0, al auto.
- Pasa con sign-flip exacto a una cola p < 0,05. Con menos de 5 pilotos queda «no evaluable».
- Para continuidad de equipo, RB y Racing Bulls son el mismo, y Kick Sauber también.

## H4. El mecanismo es el mismo

Dos predicciones sobre el Shapley medio de 2024: coast y trail braking suman más de la mitad de la señal; las curvas rápidas aportan menos del 10 %.

## Sensibilidad, para los dos años

No decide nada. Mide dos sospechas de la revisión del código:

- **Vueltas incompletas.** El pipeline descarta la vuelta a la que le falta una columna, y eso no golpea igual a todos (Sainz en México 2025: 13 de 58). Se repite conservándolas, con 0 en lo que falta.
- **Acelerador en reposo.** En algunos autos el canal descansa en 1–5 y no en 0. Se repite el coast con umbral 15 en vez de 5.
