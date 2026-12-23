# Perfiles de pilotos 2025: reglas

Escrito antes de medir. Pregunta: ¿se puede agrupar a los pilotos en perfiles de manejo con toda la temporada 2025?

Hasta acá el repo agrupó vueltas, carrera por carrera. La tendencia de temporada (`docs/temporada_2025.md`) es el nombre de clase más repetido de cada piloto, no un agrupamiento de pilotos. Esta prueba tiene un piloto por fila.

## Perfil

1. Matrices corregidas de `docs/clustering_corregido_2025/`, en las 21 carreras secas (las mismas de la huella).
2. En cada carrera, cada métrica queda en unidades del campo: menos la mediana y sobre el IQR de todas las vueltas.
3. Valor del piloto en la carrera: la mediana de sus vueltas, con 5 vueltas como mínimo.
4. Perfil: la mediana de sus carreras, métrica por métrica. Una métrica ausente en una carrera no cuenta en esa carrera.
5. Entran los pilotos con 8 carreras o más, que es el piso del proyecto. Doohan (4) queda afuera. Tsunoda cuenta solo con Red Bull y Lawson solo con Racing Bulls: sus 2 carreras con el otro equipo se sacan, para no mezclar autos.

Deberían quedar 20 pilotos, 2 por equipo, y 16 métricas.

## Agrupamiento

Cada métrica se lleva a media 0 y desvío 1 entre pilotos. K-means, k de 2 a 6, `n_init` 20, y se elige el k con mayor silueta. No vale un grupo de menos de 3 pilotos: uno o dos pilotos raros no son un perfil.

## Cuándo digo que hay grupos

Las dos cosas:

- **A. Más firmes que el azar.** La silueta supera el percentil 95 de los tres nulos del proyecto (permutación por columna, gaussiano, cópula), 1000 réplicas cada uno, semillas 42, 43 y 44. Cada réplica repite la elección de k. Una réplica sin k válido no cuenta, y se informa cuántas hubo.
- **B. Estables al cambiar de carreras.** Se parten las carreras en dos mitades al azar, 200 veces, y se agrupa por separado con el k elegido. El ARI mediano tiene que ser 0,5 o más, y mayor que el percentil 95 de una referencia sin grupos: pilotos simulados de una sola nube gaussiana, con la misma covarianza y el mismo ruido entre carreras (200 simulaciones). La referencia hace falta porque una nube continua también da particiones parecidas.

Si se cumple A y no B, o al revés, no hay grupos.

## ¿Es el piloto o el auto?

- **C. Coincidencia de compañeros.** Fracción de equipos con sus dos pilotos en el mismo grupo, contra 10.000 repartos al azar de los equipos. Si p < 0,05, los grupos siguen en parte al auto.
- **D. Sin el auto.** A cada piloto se le resta la media de su equipo y se repite A. Al restar, los dos compañeros quedan en espejo, así que el nulo también se arma en espejo: diferencias gaussianas de media cero y la misma covarianza, 1000 réplicas. Restar el equipo saca también lo que los dos compañeros comparten como pilotos.
- **E. Peso del auto por métrica.** Correlación intraclase del equipo en cada métrica, con p por permutación de equipos y Holm.

Los grupos son «de pilotos» solo si hay grupos y D se cumple.

## Potencia

Con 20 pilotos un resultado negativo dice poco si la prueba no puede detectar nada. Se simulan 2 y 3 grupos parejos dentro de una nube gaussiana con la covarianza de los perfiles, separados de 1 a 8 desvíos en una dirección al azar, 200 simulaciones por caso. Se informa qué separación se detecta el 80 % de las veces, con la silueta contra el percentil 95 del nulo gaussiano.

## Sensibilidad, sin poder de decisión

Ward en vez de K-means; componentes principales hasta el 80 % de la varianza; sin velocidad de ápice; las 24 carreras; la matriz original.

## Si no hay grupos

Se muestra igual el mejor reparto y el parecido entre pilotos, marcados como descriptivos, y se dice qué separación queda descartada según la potencia.

## Agregado antes de ver resultados

La primera corrida se cortó por un error, sin mostrar ningún número. Algunas métricas se miden en pocas carreras (el trail braking en rápidas, en 7), y al partir la temporada una mitad puede quedar sin ellas. En cada partición de B, una métrica que le falta a algún piloto en una mitad sale de las dos. Así entran siempre los 20 pilotos. La referencia usa la misma regla.
