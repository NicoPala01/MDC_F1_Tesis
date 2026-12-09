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

## Corrida

`python3 scripts/companeros_equipo_2025.py` salió con código 2. Faltan las 24 carreras. No hubo descarga. `livetiming.formula1.com/static` no se tocó.

No hay tabla de duplas elegidas. No hay carreras compartidas de Red Bull, Racing Bulls ni Alpine calculadas desde `TeamName` de cada GP. No hay tabla de supervivencia de vueltas. No hay efecto, intervalo, q-valor ni consistencia de signo de la temporada. No hay efecto mínimo detectable: la simulación pide las vueltas por stint de la telemetría, y esa estructura no está en el repo.

Lo que sí queda fijo, y los tests cubren con datos sintéticos:

- Verstappen no forma dupla con Tsunoda en un Australia donde Lawson es el compañero de Red Bull.
- El empate de duplas no depende del orden de las filas.
- Un DNF deja la carrera en NA y no se imputa. Una descalificación se conserva.
- No se emparejan compuestos distintos. La tolerancia de edad 3, 5 y 8 no cambia el signo cuando los pares extra van para el mismo lado.
- Tráfico a 1,5 s, y las sensibilidades a 1 s y 2 s. El compañero a menos de 1 s sale. Gasly 59 y Colapinto 38 siguen clasificados por la regla publicada de 50 m.
- Una columna de diferencias cero no produce un intervalo [0, 0].
- El nulo de dentro de la carrera no permuta vueltas sueltas.
- Las dos curvas con el mismo Number de Hungría siguen siendo dos zonas. Una ventana con una sola muestra no es válida.
- Bajar la telemetría a la mitad no da vuelta el signo de una fracción espacial.
- El modelo mixto, en un caso con intercepto 2, converge y el signo coincide entre optimizadores.
- Dos corridas del mismo cuadro dan el mismo hash.
- Si falta una carrera, el proceso nombra las 24 y termina.

`python3 -m pytest -q`: 258 passed.

## Qué no se pudo hacer

La telemetría de 2025 no está en `main` ni en esta máquina. Sin ella no se elige la dupla, no se mide la supervivencia, no se estima el efecto y no se simula la potencia con la estructura real. No se cambió de fuente. OpenF1 y TracingInsights, que usan los PR 13 y 14, no entran.

Tampoco hay una fuente citada de órdenes de equipo en este pre-registro, así que esa exclusión no se aplicó. El oráculo de Hungría bajo la regla de 1,5 s, la vuelta 62 de Hadjar en Canadá, la ventana de 42,7 m y el canal DRS quedan para cuando la caché de `main` esté en `cache/` y el mismo comando pueda correr sin red.
