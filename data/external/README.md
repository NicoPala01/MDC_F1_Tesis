# Respuestas guardadas, 9/12/2026

Copias de las respuestas originales, bajadas ese día, para que el piloto de Hungría e Italia no vuelva a pedir red.

| archivo | pedido |
| --- | --- |
| `multiviewer_circuit39_2025_monza.json` | `GET https://api.multiviewer.app/api/v1/circuits/39/2025` |
| `multiviewer_circuit4_2025_hungaroring.json` | `GET https://api.multiviewer.app/api/v1/circuits/4/2025` |
| `jolpica_2025_r16_results.json` | `GET https://api.jolpi.ca/ergast/f1/2025/16/results.json` (Italia) |
| `jolpica_2025_r14_results.json` | `GET https://api.jolpi.ca/ergast/f1/2025/14/results.json` (Hungría) |

El circuit key sale del `session_info` de la caché FastF1 de esa carrera. Monza tiene 11 curvas. Hungaroring tiene 16, con el número 1 y el 12 repetidos. Jolpica trae el `Status`: en Italia, Alonso figura `Retired` y Hülkenberg `Did not start`.
