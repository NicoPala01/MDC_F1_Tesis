# Piloto Hungría e Italia

No es inferencia confirmatoria. Hay dos carreras y el pre-registro pide ocho. El único umbral que este modo no aplica es ese mínimo de carreras. El resto queda como está: mismo compuesto, vuelta ±2, |ΔTyreLife| ≤ 3, y al menos 10 vueltas pareadas por piloto. El flag es `--piloto`. El pre-registro no se editó.

La caché cruda no se versiona. FastF1 corrió en modo offline. Pidió red y no se le dio:

- `api.jolpi.ca` (resultados Ergast y el tiempo de la primera vuelta). El `Status` de cada piloto queda vacío. Un retiro es, en este piloto, terminar por debajo de la mitad de las vueltas del líder.
- `api.multiviewer.app` (el mapa de curvas). Sin eso no hay zonas, no hay matriz de features y no se reconstruyen las 867 vueltas de Italia. Los huecos de más de 1 s no se pueden ubicar dentro de una ventana de curva.

## Tráfico

La definición principal es la del pre-registro: el gap mínimo al auto de adelante, en segundos, sobre la vuelta, menor que 1,5 s. Las otras dos son sensibilidad.

| carrera | pares con gap < 1,5 s | pares con otro auto a < 50 m al cierre | pares con DistanceToDriverAhead < 50 m en algún punto |
| --- | ---: | ---: | ---: |
| Italia | 50 | 113 | 67 |
| Hungría | 9 | 126 | 42 |

La suma es sobre las diez duplas. El mínimo de la vuelta entera es sensible a un sample de unos pocos centímetros: la mediana de ese mínimo, en las vueltas que pasan el filtro estructural, queda cerca de 30 m. Por eso 1,5 s deja menos pares que la regla de 50 m al cierre.

## Vueltas pareadas

Solo dos duplas pasan las 10 vueltas con la regla de 1,5 s, las dos en Italia: NOR–PIA (34) y HAM–LEC (12). En Hungría ninguna llega a 10.

ALO–STR en Italia: Alonso termina en la vuelta 24 y el proxy lo marca como retiro. Stroll llega a 52. No hay pares. Alonso hace 20 de 24 en medio y Stroll 49 de 52 en duro. Las medianas de edad son 9,5 y 24,5.

BEA–OCO en Hungría: 0 pares con la regla de 1,5 s y 5 con la de 50 m al cierre. Bearman llega a la 48 y Ocon a la 69. Las medianas de edad son 12,5 y 21.

## Control negativo

Pares contra impares, sobre la velocidad punta, porque no hay features de zona. En 39 piloto-carreras con suficientes vueltas, ninguno tiene p de sign-flip por stint menor que 0,05. No es una alarma. Tampoco es el control del pre-registro, que usa las features de estilo.

## Huecos

Italia, 81 huecos de más de 1 s en el reloj de la sesión, los mismos en los 20 autos. Hungría, 90. No se contó cuántos caen en una curva.

## Filtro estructural

Italia: 864 vueltas pasan (sin boxes, sin borradas, verde, sin la primera ni la última). El `per_race.csv` publica 842 y la matriz de 16 columnas publica 867. Esas 867 no se reconstruyeron: faltan las zonas. 864 no es 867.

Hungría: 1266 pasan ese filtro. 60 se van por boxes, 28 por primera o última, 14 borradas.

## Bug corregido

`pick_not_deleted` hace `~Deleted`. Si el flag viene vacío, eso revienta. Ahora un vacío no es una vuelta borrada, y un `True` sigue afuera.
