# Protocolo: huella entre compañeros

Fecha: 2026-12-23. Escrito antes de correr el análisis. Los umbrales no se mueven después. Al escribirlo ya se conocían la validación del pipeline sobre las dos carreras y los estudios previos de Monza; ningún AUC entre compañeros.

## Pregunta

Los estilos discretos no superan los nulos (`docs/decision_metodologica_2025.md`). Queda otra pregunta: ¿se puede reconocer a un piloto frente a su compañero, con el mismo auto, en vueltas que el modelo no vio? ¿Y en otro circuito?

## Datos

Italia y Baréin 2025. Italia es la referencia del proyecto. Baréin se eligió por ser seca, tener ventanas ZOI nuevas y no perder vueltas en `dropna`, antes de ver resultados. La entrada es la matriz de temporada del pipeline: 16 columnas, relativas al campo en la misma vuelta y con el efecto de neumático restado.

## Medida

- Regresión logística L2 (C = 0,1), columnas en IQR del campo de cada carrera, recortadas a ±5. No se ajusta ningún hiperparámetro.
- **Transferencia (primaria):** aprende la dupla en una carrera y se mide el AUC en la otra, en los dos sentidos, y se promedia. Entran las duplas iguales en las dos carreras con 15 vueltas por piloto en cada una.
- **Dentro de la carrera (secundaria):** aprende en media carrera y mide en la otra media. El p sale de 200 intercambios de etiquetas en bloques de 5 vueltas.

## Regla

Hay huella que se traslada si el sign-flip exacto sobre las duplas, a una cola, da p < 0,05 y el AUC medio es al menos 0,60. Además tienen que acompañar, con AUC medio mayor que 0,55:

1. **Solo forma:** sin las columnas de velocidad de ápice, que pueden ser ritmo.
2. **Aire limpio:** solo vueltas con menos de la mitad de las muestras a menos de 1,5 s del auto de adelante.

Control: el mismo modelo con vuelta, vida, compuesto y tráfico, sin ninguna columna de manejo. Si traslada igual o más que el principal, no se lee como estilo.

Los pares de equipos distintos se reportan como referencia (piloto y auto juntos) y no deciden.

## Límite

Son dos circuitos y a lo sumo ocho o nueve duplas. Un resultado positivo justifica correr más carreras; no alcanza como conclusión de la tesis. El setup y las órdenes de equipo no se controlan.
