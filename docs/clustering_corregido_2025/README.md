# Clustering 2025 con el pipeline corregido

Las 24 carreras, con dos matrices por carrera: la `original` y la `corregida` (curvas reales, centrado por curva y cobertura mínima de cada columna). Las reglas se fijaron antes de correr, en [`decisiones.md`](../huella_companeros_2025/decisiones.md). La telemetría sale del archivo público, así que la columna `original` no coincide exactamente con lo publicado, que usó otra fuente.

> **Corregido el 2026-12-25**, después de ver los resultados, al arreglar las [zonas](../zonas_corregidas_2025/README.md). La conclusión es la misma. China pasa a superar los tres nulos con K-means, pero ningún modelo de la grilla la acompaña. Las tablas anteriores están en el commit `4466bbf`.

## Resultado

**La conclusión no cambia: no hay estilos discretos.** Ninguna carrera supera los tres nulos y además tiene consenso en la grilla.

| | original | corregida | corregida, antes |
| --- | ---: | ---: | ---: |
| K-means supera los tres nulos | 1 de 24 | 2 de 24 | 1 de 24 |
| GMM supera sus dos nulos | no se corrió | 7 de 24 | 6 de 24 |
| consenso en la grilla (al menos la mitad de 9 modelos) | no se corrió | 0 de 24 | 0 de 24 |
| supera los tres nulos y tiene consenso | — | 0 de 24 | 0 de 24 |
| compañeros más cerca que el azar en el perfil continuo | 16 de 24 | 18 de 24 | 18 de 24 |
| congruencia mediana de los ejes entre carreras | 0,302 | 0,334 | no se midió |
| vueltas que entran | 20.855 | 22.092 | 22.059 |

- **Abu Dabi** supera los tres nulos y le falta un modelo para el consenso (4 de 9), igual que antes. Sus clases son 1000 y 44 vueltas, y 37 de las 44 son de Antonelli. Al sacarlo, la estructura desaparece (control exploratorio, `sin_piloto.csv`). Es la carrera particular de un piloto, no una familia de estilos.
- **China** pasa a superarlos, con 7 clases y una silueta de 0,117, y ningún modelo de la grilla la acompaña. Cada clase junta casi todas las vueltas de entre uno y cuatro pilotos: separa pilotos, no estilos que compartan muchos. Antes daba 2 clases y 0,947.
- **Miami** supera los tres con la matriz original, donde solo entran 213 vueltas. Con la corregida son 857 y no.
- **GMM:** las siete son Bélgica, Canadá, Gran Bretaña, Japón, Mónaco, Singapur y Estados Unidos. Ninguna supera los tres nulos con K-means ni suma un solo modelo en la grilla.
- **Compañeros:** al corregir las zonas entran Canadá y Países Bajos, y salen Emilia-Romaña y México.

## Qué cambió la corrección

De 281 zonas, 179 son curvas reales. La matriz corregida recupera vueltas en Miami (213 a 857), Las Vegas (332 a 760), México (940 a 1102) y Canadá (1095 a 1154). A cambio, 4 carreras pierden pocas: São Paulo 30, Bélgica 12, Estados Unidos 9 y China 5. La causa no se midió; lo esperable es que, con menos curvas, alguna vuelta quede sin medición de un tipo.

## Límites

- Superar el percentil 95 en una o dos carreras de 24 es esperable por azar.
- El GMM y la grilla de Austria, Azerbaiyán, Gran Bretaña, Italia y Catar vienen de la corrida anterior, porque sus zonas no cambiaron. Se comprobó que las vueltas, el K-means con sus tres nulos y el perfil continuo dan igual en las cinco. Mónaco, que tampoco cambió, se corrió entero y repite el GMM y la grilla.
- El GMM y la grilla se corrieron solo con la matriz corregida, como estaba declarado.
- El canal de acelerador trae a veces el valor 104, que es dato inválido y se cuenta como a fondo. Es el 0,09 % de las muestras, pero el 21 % en Russell en Baréin. Sin él, Baréin sigue sin superar los tres nulos.

## Archivos

`por_carrera.csv`, `grilla.csv` (nueve modelos por carrera), `sin_piloto.csv` y `resumen.json`. Se regeneran con `scripts/clustering_corregido_2025.py` (unas dos horas con 4 núcleos; `tablas --previas` reusa las carreras sin cambios) y `scripts/clustering_sin_piloto_2025.py`.
