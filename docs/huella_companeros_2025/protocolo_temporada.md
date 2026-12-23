# Protocolo: huella entre compañeros en la temporada 2025

Fecha: 2026-12-23. Escrito después de `README.md` (Italia y Baréin) y antes de medir cualquier otra carrera. Los umbrales no se mueven después.

## Carreras

Entra toda carrera sin ninguna vuelta con `INTERMEDIATE` o `WET`. Quedan afuera Australia, Gran Bretaña y Bélgica. Quedan 21. **Italia y Baréin no entran en ninguna decisión**, porque su resultado ya se vio: se predicen al final, como control descriptivo. Deciden las otras 19.

La matriz es la de temporada del pipeline, sin cambios. Una vuelta con más de 2 % de muestras de acelerador inválidas (código 104) se saca.

## Medida

- Mismo modelo que en el protocolo anterior: logística L2, C = 0,1, columnas en IQR del campo de cada carrera, recortadas a ±5. Una columna que una carrera no mide, o con IQR 0, vale 0 en esa carrera.
- Para cada dupla se deja una carrera afuera, se aprende con todas las demás y se mide el AUC en la que quedó afuera. Cada piloto y cada carrera pesan lo mismo al aprender. El valor de la dupla es el promedio de sus carreras.
- Una dupla entra a una carrera con 15 vueltas por piloto, y al análisis con 6 carreras.
- p de cada dupla: 200 intercambios de nombres en carreras enteras. Ese nulo conserva la diferencia dentro de cada carrera y sólo rompe que se repita. Es descriptivo por dupla.

## Regla

1. **Primaria:** AUC medio entre duplas ≥ 0,60 y sign-flip exacto entre duplas, a una cola, p < 0,05.
2. **Solo forma,** sin velocidad de ápice: media > 0,55 y p < 0,05.
3. **Aire limpio,** vueltas con menos de la mitad de las muestras a menos de 1,5 s: media > 0,55 y p < 0,05. Acá alcanzan 10 vueltas por piloto. Con menos de 6 duplas queda «no evaluable» y no cuenta como apoyo.
4. **Control:** la diferencia por dupla entre el principal y el modelo de vuelta, neumático y tráfico es mayor que 0, sign-flip p < 0,05.

Se afirma huella persistente si pasan las cuatro. Si falla alguna, se informa cuál.

## Descriptivo

Un rasgo de una dupla es una columna cuya diferencia mediana entre carreras es de al menos 0,3 IQR y conserva el signo en al menos 70 % de las carreras. No lleva prueba.

## Límite

No separa el estilo de un setup o una especificación estable del auto, ni de la habilidad. Los pilotos son los de 2025; no se generaliza a otras temporadas.
