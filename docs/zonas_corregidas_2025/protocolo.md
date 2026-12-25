# Corrección de las zonas 2025: reglas

2026-12-25. **Escrito después de ver los resultados**, incluida una medición previa de estos mismos arreglos. No es una prueba confirmatoria: corrige errores de medición y mide cuánto cambian las cifras. La elección es del autor de la tesis.

## Qué estaba mal

1. **Hungría** no tenía ficha. FastF1 repite los números 1 y 12, y el respaldo genérico se quedaba con el segundo punto de cada uno (820 m y 3.641 m), donde el auto ya va a fondo. Las curvas 1 y 12 reales, con el mínimo en 635 m y 3.512 m, no tenían zona propia.
2. **Canadá**: las curvas 5 y 12 se hacen a fondo y contaban como zonas. La 5 le dejaba 25 m de salida a la zona de las curvas 3 y 4, menos de tres muestras.
3. **Ventanas invertidas**, en 17 de las 24 carreras. Cuando dos curvas quedan muy cerca, el recorte dejaba 39 salidas con el final antes del inicio. `in_distance_window` las leía como casi una vuelta entera. En esas zonas, la salida y el tramo sin pedales medían la vuelta y no la curva. El [addendum del 9 de diciembre](../addendum_companeros_2025_ronda3.md) lo había corregido solo para el piloto de compañeros, y la [revisión del 23](../huella_companeros_2025/revision.md) no lo vio.

Los dos primeros eran el pendiente del issue 10, anterior a los resultados. El tercero apareció al revisarlos.

## Qué se cambia

- **Hungría:** ficha con la regla de los demás circuitos (`propose_key_corners`: percentil 95 del inicio de la frenada más 15 m), con el primer punto de los números repetidos. Quedan afuera las curvas 3 y 10, que se hacen a fondo.
- **Canadá:** salen las curvas 5 y 12, y la salida de las curvas 3 y 4 pasa a 190 m.
- **Ventanas:** el corte entre dos zonas no sale del espacio entre sus ápices. Si no hay lugar, la salida queda vacía y sus métricas, sin medir.

La regla para sacar una curva hecha a fondo es la de `real_corners_only`, fijada el 23 de diciembre. Ninguna opción se eligió por el resultado que daba. Las que se midieron y se descartaron están en [`README.md`](README.md).

En la misma corrida entran tres correcciones a los perfiles de pilotos, también posteriores a los resultados:

- 5.000 reinicios de K-means en vez de 20, porque con 20 el reparto cambiaba con la semilla.
- El parecido entre compañeros se prueba sin grupos, con la distancia media contra 100.000 emparejamientos al azar.
- La potencia recalcula el nulo gaussiano en cada temporada simulada (200 simulaciones, 100 réplicas, 100 reinicios). Antes usaba el umbral de los datos reales y exageraba.

## Qué no cambia

- Las condiciones para afirmar perfiles, estilos de vueltas, huella o perfil de escudería, y las semillas y réplicas de cada prueba.
- **La cifra confirmatoria de la huella sigue siendo 0,737**, con las zonas de ese momento. La carpeta `huella_companeros_2025` no se vuelve a escribir; la repetición va en esta carpeta.

Los informes de `clustering_corregido_2025`, `perfiles_pilotos_2025` y `perfiles_escuderias_2025` pasan a las cifras nuevas, con la cifra anterior al lado cuando cambia. Las tablas anteriores quedan en el commit `4466bbf`.
