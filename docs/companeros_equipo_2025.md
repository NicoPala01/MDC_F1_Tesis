# Compañeros de equipo, 2025

Contraste pareado dentro de la dupla. El auto queda en el mismo lado de la resta. Lo que queda es el piloto y el setup que eligió, no un estilo puro. La base es `main`. Las features son las de `CORE_STYLE_FEATURES`, relativas a la mediana de la sesión por tipología. `fast__brake_point_rel` no entra en la familia confirmatoria. Tampoco `fast__throttle_attack`. No se residualiza dentro del piloto ni por equipo: esas dos se llevan el contraste o lo parten al medio.

El pre-registro está en `docs/preregistro_companeros_2025.md`. El commit es `2379a847c7fde45a36362587a5ae76b39ebca120`, anterior a la corrida de esta nota. Los umbrales no se movieron después.

## Campos de la telemetría guardada

`cache/` no está en el checkout: está en `.gitignore` y no hay ningún `.ff1pkl` en la máquina. No se pudo abrir una sesión de 2025. TrackStatus, PitInTime, PitOutTime, Compound, TyreLife, Stint, el gap al auto de adelante, DRS, Rainfall y SpeedST quedan `no_verificado_cache_ausente`. El detalle está en `docs/companeros_equipo_2025/limitacion_cache.json`.

Lo que el código de `main` ya lee, cuando la sesión existe, está en el pre-registro. SpeedST, el stint y el gap en segundos no los copia la matriz de clustering. Esta capa los pide. Si no están, no se inventan: la carrera sale con `sin_gap` o el proxy queda anotado.

Hungría, con la regla de 50 m ya publicada: Gasly 59 es tráfico (25,9 m) y Colapinto 38 no (73,3 m). La regla nueva es 1,5 s al auto de adelante. Esos metros no se pasaron a segundos. El oráculo de la regla nueva no se pudo correr.

`docs/season_2025/driver_summary.csv` no se usa para elegir duplas. Deja un equipo por piloto después del filtro de clustering y borra el cambio de Tsunoda y Lawson.

## Método

Una dupla por equipo: la que más carreras largó junta, contadas en `session.results` con el mismo `TeamName`, antes de filtrar vueltas. Un DNS no cuenta. Un DNF cuenta para elegir y después esa carrera queda NA, sin imputar. Una descalificación posterior se conserva. El desempate es la suma de vueltas emparejadas y, si sigue, el par lexicográfico. No depende del orden de las filas. La segunda dupla de un equipo con cambios se corre aparte y no entra a la familia.

La vuelta comparable: mismo compuesto, |Δ vuelta| ≤ 2, |Δ TyreLife| ≤ 3, verde (`TrackStatus` exactamente `"1"`), seca, sin boxes, sin la primera ni la última, sin tráfico a menos de 1,5 s y sin el compañero a menos de 1,0 s. Nunca se cruzan compuestos. Si no hay pares, hay medias por ventana de 5 vueltas y no entran al modelo. La versión (a) no condiciona por tiempo de vuelta. La (b) agrega |Δ LapTime| ≤ 0,5 s. Solo es estilo una diferencia de forma (`trail_brake_frac`, `coast_frac`) que pasa la regla, o una de las otras dos primarias que además se sostiene en (b).

La familia confirmatoria es por dupla: diez celdas, tipología por tipología, sin la frenada rápida ni el ataque rápido. BH decide. BY y un BH global se reportan y no deciden. El p es el sign-flip de la mediana por carrera. Dentro de la carrera el signo se invierte por stint, no por vuelta. El intervalo que se lee es el bootstrap de bloques de 3 vueltas dentro del stint. El de vueltas sueltas y el de carreras se publican al lado.

El modelo mixto, por dupla y tipología, es

Δ ~ ΔTyreLife + compuesto + vuelta + (1|carrera) + (1|carrera:stint)

con las covariables centradas y el compuesto en codificación de suma a cero. Solo interceptos aleatorios. Si no converge, o si una varianza aleatoria cae bajo 1e-8, queda el aviso y ese p no se usa. Se reajusta con `powell`. La dupla de menos carreras se saca en una sensibilidad del modelo apilado.

Mínimo relevante: 15 m en el punto de frenada, 0,05 en las fracciones, 10 %/s en el ataque. Consistencia de signo: al menos 70 % de las carreras y 70 % del peso (el peso es el número de pares), las dos. Una carrera necesita 10 vueltas emparejadas por piloto. Una dupla necesita 8 carreras válidas. Si las fracciones que sobreviven difieren en más de 0,20, la carrera sale. Si menos del 50 % de las vueltas de los dos es útil, también. Lluvia o compuesto intermedio o de lluvia sacan la carrera. Una brecha de SpeedST mayor que 3 km/h la manda a la sensibilidad de setup. No hay lista citada de órdenes de equipo: esa sensibilidad no se corrió.

Una feature con IQR 0, saturada al 95 %, o con todas las diferencias en cero, entra al FDR con p = 1 y sin intervalo. No se publica [0, 0]. La zona se identifica por número y distancia del ápice, así Hungría no pisa una curva con la otra. Menos de 2 muestras en la ventana deja la zona afuera. El control negativo parte a un piloto en vueltas pares e impares. Si la tasa de p < 0,05 pasa de 0,10, las claims no se interpretan.

La potencia usa la estructura de stints y la SD residual, con la mediana de la carrera ya restada, y se calcula antes de armar la tabla de efectos. 200 simulaciones, semilla 42, potencia 0,80.

## Addendum y corrida

El addendum es `docs/addendum_companeros_2025.md`, commit `b14c2e6a6b850b3bea8b48a6addd5d0858df637a`, anterior a las tablas de esta sección. `cache/` sigue vacía. La corrida lee `docs/perfil_continuo_2025/companeros.csv` y `perfiles.csv` en `c4f5e1f`. No lee `distance` ni las medianas de los componentes.

`python3 scripts/companeros_equipo_2025.py` termina en 0 por ese camino. Las tablas están en `docs/companeros_equipo_2025/`.

### Duplas

La cuenta sale de `TeamName` por carrera en `companeros.csv`. Coincide con la tabla de la ronda 2. No es el calendario de largadas anterior al filtro: el archivo solo tiene duplas en las que los dos quedaron en la matriz, y esa matriz ya pide 3 vueltas limpias. `n` en `perfiles.csv` empieza en 3. No hay filas de quien no llegó.

| equipo | dupla | carreras en la matriz | segunda dupla |
| --- | --- | ---: | --- |
| Haas | BEA–OCO | 24 | |
| Ferrari | HAM–LEC | 23 | |
| Mercedes | ANT–RUS | 22 | |
| McLaren | NOR–PIA | 21 | |
| Williams | ALB–SAI | 21 | |
| Aston Martin | ALO–STR | 20 | |
| Kick Sauber | BOR–HUL | 20 | |
| Racing Bulls | HAD–LAW | 19 | HAD–TSU, 1 carrera (China) |
| Red Bull | TSU–VER | 18 | LAW–VER, 2 (Australia y China) |
| Alpine | COL–GAS | 17 | DOO–GAS, 3 (China, Japón y Baréin) |

Carreras en las que la dupla principal no está en la matriz: Alpine, Arabia Saudita, Baréin, China, Japón y Miami. Aston Martin, China, España, Las Vegas y Miami. Ferrari, São Paulo. Kick Sauber, Italia, Las Vegas y São Paulo. McLaren, Azerbaiyán, Las Vegas y Miami. Mercedes, Austria y Las Vegas. Racing Bulls, China, Ciudad de México y Miami. Red Bull, Arabia Saudita, Austria, China, Las Vegas y Miami. Williams, Austria y Miami. Haas está en las 24.

### Lluvia

Si el histograma de algún piloto tiene `INTERMEDIATE` o `WET`, la carrera sale. Australia: 511 de 547 vueltas de la matriz (0,934). Gran Bretaña: 292 de 430 (0,679). Bélgica: 132 de 734 (0,180). Las tres quedan `lluvia_o_mixta` para todas las duplas.

### Supervivencia, efecto, potencia, control

`supervivencia.csv` trae `n_matriz` y el histograma de compuesto por piloto y carrera. La fracción no está: no hay denominador de vueltas registradas antes del filtro canónico. `TyreLife`, stint, número de vuelta, gap, TrackStatus y SpeedST no están en el archivo, así que no hay emparejamiento, ni bootstrap por bloques, ni permutación por stint, ni modelo mixto, ni control de pares contra impares.

`temporada.csv` y `mde.csv` van con motivo `sin_matriz_de_vueltas`. Efecto, intervalo, q de BH, q de BY y consistencia de signo quedan vacíos. No se los sustituye por la distancia ya publicada del perfil continuo.

Los tests sintéticos del contraste, con vueltas inventadas, siguen cubriendo el empate, el DNF, el compuesto, el tráfico, la feature degenerada, el nulo por stint y el modelo mixto. `python3 -m pytest -q`: 259 passed, incluido el censo de esta tabla.

## Qué no se pudo hacer

La matriz por vuelta con features de zona no está versionada. `docs/season_2025/runs/` la escribiría y está en `.gitignore`. Sin esa matriz no hay efecto mínimo detectable ni resultados por dupla. No se cambió de fuente. Las órdenes de equipo siguen sin lista citada. El oráculo de Gasly 59 y Colapinto 38 bajo 1,5 s, la vuelta 62 de Hadjar y la ventana de 42,7 m siguen sin la telemetría.
