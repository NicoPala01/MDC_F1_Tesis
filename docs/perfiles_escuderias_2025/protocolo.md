# Perfiles de escuderías 2025: reglas

Escrito antes de medir. Dos preguntas: en qué se diferencia cada escudería del resto, y si eso se repite en circuitos nuevos y en sus dos pilotos.

El perfil es del auto con su puesta a punto y sus pilotos, no un estilo puro. Son 10 equipos: se describe cada uno, no se los agrupa en tipos.

Lo que ya se sabía al escribir esto, por `docs/perfiles_pilotos_2025/`: los compañeros se parecen (9 de 10 equipos juntos en el mejor reparto), sobre todo en coast, velocidad de ápice y trail braking. Que el equipo se reconozca es lo esperable; lo nuevo es medirlo en circuitos no vistos, por equipo, y con los controles.

## Datos

Los mismos valores que en los perfiles de pilotos: 21 carreras secas, matriz corregida, mediana de cada piloto en cada carrera en unidades del campo (0 = el campo, 1 = un IQR), 5 vueltas como mínimo. 20 pilotos, 2 por equipo. Doohan queda afuera; Tsunoda cuenta solo con Red Bull y Lawson solo con Racing Bulls. El perfil de Alpine es entonces Gasly y Colapinto.

## 1. Descripción

Valor del equipo en una carrera: la media de sus pilotos, menos la mediana de los otros nueve equipos. Se resume con la mediana de las carreras e intervalo del 95 % por bootstrap de carreras (2000).

Un **rasgo** del equipo cumple: 0,3 o más de tamaño, el mismo signo en al menos el 70 % de las carreras, y 8 carreras medidas o más. Son los umbrales que ya usaba la huella. El rasgo es **compartido** si cada piloto por separado llega a 0,3 con el mismo signo; si no, es de un solo piloto. Son descriptivos: 160 celdas, sin prueba por celda.

## 2. ¿Se reconoce en un circuito nuevo?

Se saca una carrera, se arma el centro de cada piloto con las otras, y se compara al piloto en la carrera sacada con esos centros. La distancia es la euclídea media sobre las métricas medidas, cada una dividida por su desvío en las carreras de entrenamiento. Una métrica con menos de 3 carreras de entrenamiento para algún piloto no se usa.

- **A. Reconocer al equipo.** El centro del equipo usa a sus dos pilotos. Acierto si el equipo propio es el más cercano de 10; por azar, 10 %. Nulo: en cada carrera se barajan los equipos, con los compañeros juntos (1000 veces).
- **B. Reconocerlo por el compañero.** Es la prueba que decide si hay algo del equipo y no solo de cada piloto. Al piloto se lo compara con el centro de su compañero y con el de cada uno de los 18 rivales, un piloto contra otro. Se informa la fracción de rivales más lejos que el compañero (azar, 0,5) y el acierto entre 10 equipos, con un representante al azar por equipo rival (azar, 10 %). Nulo: 10.000 parejas armadas al azar con los 20 pilotos, fijas en toda la temporada.

Digo que **el equipo se reconoce** si A y B dan p < 0,05. Si solo da A, lo que se reconoce son los pilotos.

## 3. ¿En qué equipos coinciden los dos pilotos?

La fracción de B por equipo, promediando los dos sentidos. **Coinciden** si es 0,8 o más; **coinciden a medias**, entre 0,6 y 0,8; **no coinciden**, por debajo de 0,6. Es una escala descriptiva. Al lado va el percentil de esa pareja entre todas las parejas de pilotos de equipos distintos.

## 4. Controles

Se repite B. Cada uno se sostiene si da p < 0,05.

- **Sin ritmo.** En cada carrera se resta a cada métrica lo que predice, entre pilotos, su ritmo (mediana del tiempo de vuelta contra la mediana del campo en la misma vuelta). Saca de más, porque manejar mejor también hace más rápido: es un piso.
- **Solo pedales.** Sin velocidad de ápice.
- **Solo velocidad.** Con las métricas de velocidad que no usan los pedales (`velocidad_*.csv`). Si el equipo se reconoce así, no es solo la calibración del sensor de pedales.

Si el control sin ritmo no se sostiene, se dice que el perfil puede ser solo lo rápido que es el auto.

## Lo que no puede contestar

Cuánto es del auto, de la puesta a punto o de los dos pilotos: casi nadie cambia de equipo en la temporada.
