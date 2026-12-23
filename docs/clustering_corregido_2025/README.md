# Clustering 2025 con el pipeline corregido

Las 24 carreras, con dos matrices por carrera: la `original` y la `corregida` (curvas reales, centrado por curva y cobertura mínima de cada columna). Las reglas se fijaron antes de correr, en [`decisiones.md`](../huella_companeros_2025/decisiones.md). La telemetría sale del archivo público, así que la columna `original` no coincide exactamente con lo publicado, que usó otra fuente.

## Resultado

**La conclusión no cambia: no hay estilos discretos.** Ninguna carrera supera los tres nulos y además tiene consenso en la grilla.

| | original | corregida |
| --- | ---: | ---: |
| K-means supera los tres nulos | 0 de 24 | 1 de 24 |
| GMM supera sus dos nulos | no se corrió | 6 de 24 |
| consenso en la grilla (al menos la mitad de 9 modelos) | no se corrió | 0 de 24 |
| supera los tres nulos y tiene consenso | — | 0 de 24 |
| compañeros más cerca que el azar en el perfil continuo | 15 de 24 | 18 de 24 |
| vueltas que entran | 20.377 | 22.059 |

- **Abu Dabi es la única que supera los tres nulos**, y le falta un modelo para el consenso (4 de 9). Sus clases son 998 y 46 vueltas, y 39 de las 46 son de Antonelli, que en las salidas lentas usa mucho menos el acelerador a fondo. Al sacarlo, la estructura desaparece (control exploratorio, `sin_piloto.csv`). Es la carrera particular de un piloto, no una familia de estilos.
- **Compañeros:** entran Bélgica, Hungría, Las Vegas y México, y sale Canadá. Con 4 cambios contra 1 no se puede afirmar que la corrección mejore esto; sí que el resultado no dependía de las fallas.
- **GMM:** las seis son Bélgica, Gran Bretaña, Hungría, Japón, Mónaco y Estados Unidos. Ninguna supera los tres nulos con K-means ni suma un solo modelo en la grilla.
- **Arabia Saudita** no elige k con la matriz corregida, y Hungría no lo elegía con la original. Cuentan como «no supera».

## Qué cambió la corrección

De 285 zonas, 190 son curvas reales. Se recuperan vueltas en Miami (213 a 857), Canadá (613 a 1119), Las Vegas (332 a 760) y México (940 a 1102). En Las Vegas pasan de 14 a 18 los pilotos que entran. A cambio, 4 carreras pierden pocas vueltas: São Paulo 30, Bélgica 12, Arabia Saudita 11 y China 5. La causa no se midió; lo esperable es que, con menos curvas, alguna vuelta quede sin medición de un tipo.

## Límites

- Superar el percentil 95 en una carrera de 24 es esperable por azar.
- El GMM y la grilla se corrieron solo con la matriz corregida, como estaba declarado.
- El canal de acelerador trae a veces el valor 104, que es dato inválido y se cuenta como a fondo. Es el 0,09 % de las muestras, pero el 21 % en Russell en Baréin. Sin él, Baréin sigue sin superar los tres nulos.

## Archivos

`por_carrera.csv`, `grilla.csv` (nueve modelos por carrera), `sin_piloto.csv` y `resumen.json`. Se regeneran con `scripts/clustering_corregido_2025.py` (unas tres horas con 4 núcleos) y `scripts/clustering_sin_piloto_2025.py`.
