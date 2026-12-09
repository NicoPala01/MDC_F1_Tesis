# Pre-registro: compañeros de equipo, 2025

Fecha: 2026-12-09. Este texto y `src/f1_style_clustering/analysis/teammate_preregistro.py` quedan commiteados antes de la primera corrida sobre la temporada. El hash es el de ese commit. El informe de resultados lo cita y no reescribe estos umbrales.

La base es `main`. Las features son las de esa rama: las seis de `CORE_STYLE_FEATURES`, relativas a la mediana de la sesión por tipología (`normalize_typology_session_median`). `fast__brake_point_rel` no entra en la familia confirmatoria, igual que en `season.exclude_columns`. `fast__throttle_attack` tampoco: es la columna que `LAP_MATRIX_DROP_COLUMNS` deja afuera. No se usa la residualización dentro del piloto ni la del equipo. Esas dos restan el nivel del piloto o lo parten en mitades. El centrado por la mediana del campo en la misma vuelta tampoco entra: el emparejamiento ya tolera dos vueltas de diferencia y el modelo lleva el número de vuelta como covariable. Dentro de una tipología, la mediana de sesión se cancela en la diferencia pareada, así que la diferencia en metros de `brake_point_rel` es la diferencia física.

Δ es el valor del piloto A menos el del piloto B. A es la abreviatura que va primero en orden lexicográfico. La dupla no se mezcla entre equipos: un piloto que cambia de auto es otra dupla.

## Qué hay en la telemetría guardada

Inspección del checkout de `main` el 2026-12-09, antes de correr.

`cache/` está en `.gitignore` y no está en este árbol. No hay ningún `.ff1pkl` en la máquina. TrackStatus, PitInTime, PitOutTime, Compound, TyreLife, el gap al auto de adelante y el speed trap no se pudieron leer de un archivo. No se inventan.

Lo que el código de `main` sí lee, cuando la sesión existe:

| campo | dónde | uso previsto |
| --- | --- | --- |
| `TrackStatus` | vueltas | verde solo si es exactamente `"1"` |
| `PitInTime`, `PitOutTime` | vueltas | entrada o salida de boxes |
| `Compound`, `TyreLife` | vueltas | emparejamiento |
| `Team` y `results.TeamName` | vueltas y resultados | la dupla, antes de filtrar vueltas |
| `Status` | resultados | DNS, DNF, descalificación |
| `LapNumber`, `LapTime` | vueltas | combustible y la sensibilidad de ritmo |
| `IsAccurate`, borradas | vueltas, si la columna está | el filtro canónico |

Lo que ese código no copia hoy a la matriz, y esta corrida necesita:

| campo | situación |
| --- | --- |
| `Stint` | está en las listas de metadatos y no lo copia `build_long_style_table`. Si la vuelta no lo trae, la carrera queda `sin_stint`. No se inventa un stint único. |
| gap en segundos | `DistanceToDriverAhead` no está en `get_car_data()`. `baseline_predictions` lo arma con `add_driver_ahead()` si hay posiciones. |
| `SpeedST` | ninguna función de `main` lo lee. Si la columna no está, no hay proxy de setup y ninguna carrera se aparta por ese motivo. |
| `Rainfall` | no se lee en el pipeline. El compuesto `INTERMEDIATE` o `WET` sí se puede ver en la vuelta. |
| `DRS` | no se lee. Si el canal no está, la estratificación por DRS queda como limitación. |

Proxies, en este orden, sin fabricar un número:

1. Gap al auto de adelante en segundos: `DistanceToDriverAhead / (Speed / 3.6)` en la telemetría de la vuelta. El mínimo finito de la vuelta es el gap.
2. Si solo hay distancia al auto de adelante y hay velocidad en esa muestra, la misma cuenta.
3. Si solo hay posición, la distancia al auto más cercano al final de la vuelta (la de `traffic_flag`, en metros) dividida por la velocidad mediana de la vuelta. No es el auto de adelante. Se etiqueta `proxy_trafico = nearest_end_speed`.
4. Si no hay nada de eso, la carrera queda `sin_gap`. No se la trata como aire limpio.

Hungría, ya publicado en `docs/temporada_2025.md` con la regla de 50 m, no con segundos: Gasly vuelta 59 tiene el auto más cercano a 25,9 m y es tráfico; Colapinto vuelta 38 lo tiene a 73,3 m y no es tráfico. Esos metros no se convierten acá a segundos. El oráculo de la regla nueva se chequea solo si la caché de Hungría está. Hasta entonces no se da por cumplido.

`driver_summary.csv` no sirve para elegir duplas. Deja un solo equipo por piloto después del filtro de clustering. Tsunoda figura solo en Red Bull y Lawson solo en Racing Bulls. Esa tabla borra el cambio de auto.

## Hipótesis

Formuladas para este contraste, sin signo predicho y sin usar el resultado de Monza.

H1. Dentro de una dupla, la media de las medianas por carrera de `trail_brake_frac` o de `coast_frac` no es cero en alguna tipología, después de los controles de abajo.

H2. `brake_point_rel` (solo lenta y media) y `throttle_attack` (solo lenta y media) se llaman estilo solo si, además de pasar la regla confirmatoria, la sensibilidad emparejada por tiempo de vuelta conserva el signo, su intervalo excluye el 0 y el efecto sigue por encima del mínimo relevante.

La hipótesis nula de cada celda (dupla × tipología × feature) es que la media ponderada por información de las medianas por carrera es 0. La prueba es a dos colas.

Exploratorias, porque ya están vistas. No fijan umbrales y no confirman nada.

- Monza, Hamilton contra Leclerc, predicciones (a) y (b) de `docs/temporada_2025.md`.
- Norris contra Piastri, que ese informe ya dejó exploratorio.
- El perfil continuo, donde los compañeros quedan más cerca que el azar en 16 de 24 carreras. Eso no es una diferencia pareada por zona.
- Tsunoda y Lawson antes y después del cambio de auto. Es un control del auto contra el piloto, no una hipótesis confirmatoria.

No hay un signo predicho para ninguna dupla.

## Regla confirmatoria

Familia, por dupla: las diez celdas de `CONFIRMATORY_CELLS`. Son 3 tipologías para las dos features de forma y 2 para el punto de frenada y el ataque del acelerador. Diez hipótesis por dupla. BH es la decisión, con q < 0,05. BY sobre los mismos p es sensibilidad. Un BH global, cruzando duplas, se reporta y no decide. El resto de las features es exploratorio y solo lleva BY.

Una celda se rechaza solo si pasan todas:

1. p del sign-flip por carrera < el corte que BH deja en esa familia, q < 0,05.
2. El valor absoluto del efecto es al menos el mínimo relevante, en unidades físicas y también se reporta dividido por la SD dentro de la dupla.
3. La consistencia de signo, sin ponderar y ponderada por el número de pares de la carrera, es ≥ 0,70. Las dos. Un cero cuenta en el denominador y no suma a ningún signo.
4. La carrera no está en el apartado de brecha de velocidad punta.
5. Para las features que no son de forma, H2.

El p confirmatorio es el sign-flip de la mediana por carrera. El modelo mixto estima con covariables. Si no coinciden, se publican los dos y decide el sign-flip.

## Selección de dupla

Antes de cualquier filtro de vueltas se cuentan las carreras en las que los dos figuran en `session.results` con el mismo `TeamName` y ninguno es DNS. Un DNF cuenta como carrera compartida para elegir la dupla, y después esa carrera queda NA para estimar.

El desempate es la suma de vueltas emparejadas en las carreras que sí entran a la estimación. Si sigue el empate, gana el par lexicográfico menor de abreviaturas. La elección no depende del orden de las filas.

Se publican las duplas descartadas. La segunda dupla de cada equipo que tenga otra se corre aparte, fuera de la familia confirmatoria. No se hardcodean Red Bull, Racing Bulls ni Alpine: salen de los resultados.

## Vueltas

Una vuelta no entra si pasa cualquiera de estas:

- `TrackStatus` distinto de `"1"`, o ausente.
- Compuesto `INTERMEDIATE`, `WET`, vacío, o desconocido.
- `PitInTime` o `PitOutTime` presentes.
- Vuelta 1, o la última vuelta de la sesión.
- Borrada, o `IsAccurate` falso, cuando esas columnas existen. Si no existen, se anota y no se imputa.
- Gap al auto de adelante < 1,5 s.
- Gap al compañero < 1,0 s.

Emparejamiento, sin reposición, por asignación de coste mínimo sobre las filas ordenadas por vuelta y edad: mismo compuesto, |Δ vuelta| ≤ 2, |Δ TyreLife| ≤ 3. Nunca se cruzan compuestos. La vuelta es el proxy de combustible y entra como covariable. No se condiciona por tiempo de vuelta en la versión principal: el tiempo es un mediador.

Si no hay pares, se comparan medias por ventanas de 5 vueltas dentro de compuesto y stint, sin forzar el par. Eso se reporta y no entra al modelo confirmatorio.

Una carrera de la dupla exige al menos 10 vueltas emparejadas por piloto. La fracción que sobrevive es las emparejadas sobre las vueltas ya verdes, secas y fuera de boxes, primera y última. Si |f_A − f_B| > 0,20, la carrera queda `fraccion_desigual`. Se reportan la mediana y el rango intercuartil de la vuelta y de la edad del neumático de las que sobreviven.

Una carrera con menos del 50 % de vueltas útiles, sobre todas las vueltas registradas de los dos, queda fuera. Útil quiere decir verde, seca, sin boxes y sin ser la primera ni la última.

Lluvia o mixta: si cualquier vuelta de la sesión trae `INTERMEDIATE` o `WET`, o si `Rainfall` es verdadero, la carrera queda `lluvia_o_mixta`. Si el clima no está y no hay compuestos de lluvia, no se la declara seca por imputación: se marca `clima_no_verificado` y no se la tira solo por eso.

DNS (`Did not start`, `DNS`, `Withdrew`, `Did not qualify`, o sin vueltas): `dns`, y no cuenta como carrera compartida. DNF o retiro no clasificado: `dnf`, NA, sin imputar. `Disqualified` o `Excluded` se conservan: la sanción posterior no borra la vuelta. Menos de 10 pares: `pocas_vueltas`.

La temporada exige al menos 8 carreras válidas. Por debajo de eso la dupla se lista y no entra a la inferencia de temporada.

Sprint: solo la sesión `R`. Una sprint, si aparece en la caché, va a otra salida y no se mezcla.

## Tráfico, zonas, degeneradas

Sensibilidad del umbral de tráfico en 1 s y en 2 s. Si hay canal DRS, se parte por zonas con DRS encendido y apagado. Si no hay canal, queda dicho y no se inventa el mapa.

La zona es la misma para los dos. La clave no es solo el `Number` de FastF1: Hungría repite el 1 y el 12, y el fallback de `main` pisa `Turn_N`. Acá la clave lleva el número y la distancia del ápice. Una zona con menos de 2 muestras en la ventana de cualquiera de los dos no entra. Se reporta el largo efectivo. Los 42,7 m de Canadá son un caso a medir en la caché de `main`, no un umbral copiado de otra fuente.

Consistencia de signo por tipología. No se promedia lenta con rápida.

`flag_degenerada` si el IQR de la feature en la dupla y la carrera es 0, si al menos el 95 % de los valores son idénticos, o si todas las diferencias pareadas son exactamente 0. Se cuenta cuántas diferencias son 0. Esas celdas entran al FDR con p = 1. El intervalo no se publica como [0, 0]. Un NaN o un inf se tira de esa celda y, si no queda nada finito, la celda es `feature_vacia` con p = 1. No se imputa.

El z robusto se reporta con el corte 10 que ya estaba declarado. La corrida principal no recorta. La sensibilidad saca el 1 % de diferencias pareadas con mayor valor absoluto (`floor(0,01 n)`; si da 0, no se aplica). El caso a mirar, si la caché está, es Hadjar vuelta 62 en Canadá.

Features que dependen de la tasa (`coast_frac`, `trail_brake_frac`, `full_throttle_frac`, `throttle_attack`): se vuelve a medir la telemetría quedándose con una de cada dos muestras. Si una fracción espacial cambia de signo, `flag_tasa_muestreo`. La principal no se reemplaza por la submuestra.

## Intervalos y nulos

Tres intervalos del mismo estimador, percentiles 2,5 y 97,5, semilla 42, 2000 réplicas:

- por vuelta, con reposición, ignorando el stint: solo comparación;
- por bloques móviles de 3 vueltas dentro del stint: este es el intervalo que se reporta como `IC95_boot`;
- por carrera, remuestreando las medianas de carrera: el de la temporada.

El nulo de temporada invierte el signo de la diferencia de cada carrera, todas a la vez. Si hay 16 carreras válidas o menos, se enumeran las 2^n inversiones. Si hay más, 5000 al azar con semilla 42. El estadístico es la media ponderada por el número de pares.

Dentro de la carrera el nulo invierte el signo de todo el stint junto. Nunca vuelta a vuelta. El p es (1 + #{|T*| ≥ |T|}) / (1 + n). No da 0.

## Modelo mixto

Por dupla y tipología, solo interceptos aleatorios:

Δ ~ ΔTyreLife + compuesto + vuelta + (1|carrera) + (1|carrera:stint)

`d_tyre_life` y `lap` entran centrados. El compuesto usa codificación de suma a cero. El stint del efecto aleatorio es el del piloto A. La inferencia vale para estas duplas, no para una población de duplas.

Se anota si convergió, si alguna varianza aleatoria queda por debajo de 1e-8, y si el signo del intercepto coincide entre `lbfgs` y `powell` con un arranque perturbado (semilla 42). Si no converge, el p del mixto no se usa.

Sensibilidad: el mismo modelo apilado con dupla × tipología, y otra vez sin la dupla de menos carreras válidas. El empate de esa exclusión se rompe por el par lexicográfico mayor, para que sea determinista.

## Ritmo, setup, órdenes

(a) Sin ajustar por tiempo de vuelta.

(b) El mismo emparejamiento más |Δ LapTime| ≤ 0,5 s. Si no hay `LapTime`, (b) queda `sin_tiempo_de_vuelta` y las features que no son de forma no se llaman estilo.

Speed trap: si `SpeedST` existe, una carrera con |mediana_A − mediana_B| > 3 km/h en las vueltas que ya pasaron el filtro verde sale de la principal y entra a la sensibilidad `brecha_punta`. 3 km/h es cerca del 1 % de una trampa de 300 km/h. Si la columna no está, no se mueve ninguna carrera y queda como limitación.

Órdenes de equipo: no hay, en este pre-registro, una lista citada de decisiones de comisarios. La sensibilidad no se corre. Es una limitación, no un vacío rellenado de memoria.

## Potencia

Antes de armar la tabla de efectos se simula con la estructura real: vueltas por stint y carreras por dupla. La SD es la de las diferencias pareadas después de restar la mediana de su carrera, así el efecto de temporada no entra en el ruido. El efecto mínimo detectable es el |δ| más chico, en la grilla de a 0,05 SD, con potencia ≥ 0,80 para el sign-flip a dos colas y α = 0,05. 200 simulaciones, semilla 42. También se reporta la potencia en el mínimo relevante. Si una carrera tiene una sola diferencia, la SD no se define y el mínimo detectable queda vacío.

## Control negativo y reproducibilidad

Se parte a un mismo piloto en vueltas pares e impares, como dos falsos compañeros, y se corre la misma familia. Si la fracción de celdas con p < 0,05 pasa de 0,10, las claims confirmatorias no se interpretan. El umbral no se afloja después de ver la tasa.

Las 24 carreras de la lista de arriba tienen que estar en la caché local. La fuente es FastF1, la de `main`, sin red: un intento de descarga aborta la corrida. Si falta una, el proceso sale con error y nombra las que faltan. Dos corridas sobre los mismos cuadros y la misma semilla tienen que dar el mismo hash. El commit de `main` del que sale la rama se anota en la salida.

Columnas de IQR 0 y features saturadas no se leen como igualdad. Hungría no se analiza con números de curva repetidos colapsados. Los pares con menos de 10 vueltas no entran.
