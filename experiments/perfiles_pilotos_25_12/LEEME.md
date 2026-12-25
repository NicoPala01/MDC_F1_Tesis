# Pruebas rehechas el 25-12-2026 (secciones 5.1 a 5.3 de la tesis)

> **Registro.** Son los programas con que se rehicieron las secciones 5.1 a 5.3 antes de corregir las zonas, sobre las tablas del commit `4466bbf`. El método quedó incorporado en `scripts/perfiles_pilotos_2025.py` y las figuras, en `scripts/figuras_tesis_2025.py`. Las cifras vigentes son las de [`perfiles_pilotos_2025`](../../docs/perfiles_pilotos_2025/README.md), y los pendientes del final ya están hechos.

Entrada: `docs/perfiles_pilotos_2025/perfiles.csv` del repositorio (commit 4466bbf). Columnas: Driver, Team, grupo_descriptivo, carreras y 16 métricas. Se puede indicar otra ruta con la variable de entorno PERFILES.

Paquetes: numpy, pandas, scipy, scikit-learn, numba y matplotlib. Correr desde esta carpeta, con OMP_NUM_THREADS=1 y OPENBLAS_NUM_THREADS=1 (usa 4 procesos):

    export PERFILES=/ruta/al/repo/docs/perfiles_pilotos_2025/perfiles.csv
    python3 reparto.py     # unos 100 s; escribe reparto.json
    python3 potencia.py    # unos 110 s; escribe potencia_rehecha.csv
    python3 sensib.py      # unos 15 s; componentes principales y sin velocidad de ápice
    python3 figuras.py     # necesita reparto.json; dibuja fig51.png y fig52.png

- `comun.py`: K-means con reinicios, silueta y los tres nulos (permutación, gaussiano, cópula).
- `reparto.py`: 5000 reinicios, 1000 réplicas por nulo, distancia entre compañeros (100.000 sorteos), equipos juntos y repetición sin el equipo.
- `potencia.py`: 200 simulaciones por caso, 100 réplicas del nulo gaussiano rearmado en cada una, 100 reinicios.

## Si cambian los perfiles (zonas nuevas), revisar a mano
- `potencia.py` tiene escrito 0.2883, el percentil 95 gaussiano de estos datos. Solo afecta la columna `umbral_fijo`, que es de comparación; `gaussiano_recalculado` no lo usa.
- `reparto.py` supone 16 métricas (`reshape(-1,2,16)` y `np.zeros(16)`) y dos pilotos por equipo; `potencia.py` y `comun.py`, 20 pilotos y 16 métricas.
- Comprobar que 5000 reinicios siguen dando el mismo reparto en las 100 semillas. Con estos datos, 500 no alcanzaban.
- `figuras.py` supone tres grupos y fija el orden de los grupos y la posición de las etiquetas.

## Sin rehacer
Estabilidad entre mitades (B) y sensibilidad con 24 carreras y con la matriz original: conservan 20 reinicios. Necesitan las matrices por carrera de `clustering_corregido_2025.py matrices`.

## Pendiente en los informes del repositorio
- `perfiles_pilotos_2025/README.md`: silueta 0,181, "9 de 10 equipos", los tres grupos y la tabla de potencia.
- `perfiles_escuderias_2025/README.md`: dice que Mercedes "frena antes en lentas". Es más tarde: la diferencia es -0,429 y la métrica son metros entre el inicio de la frenada y el ápice.
