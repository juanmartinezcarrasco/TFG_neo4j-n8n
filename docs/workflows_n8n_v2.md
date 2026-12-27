# Los seis flujos de n8n

## Fuente y alcance

Los seis [flujos exportados](../tfg-n8n/workflows/) se contrastaron el 12 de julio de 2026 con la instancia local `TFG-n8n`. La comprobación consistió en listar y exportar los flujos sin ejecutarlos ni acceder a sus credenciales.

Los archivos se importan inactivos y sin credenciales. Envían peticiones a `http://TFG-gnn:8000` dentro de la red de contenedores. El procesamiento de los CSV y del modelo se ejecuta en Python.

## Peticiones y efectos

| Nº | Archivo | Operaciones FastAPI | Efecto real |
|---:|---|---|---|
| 00 | `00 - Preparar Dataset FOX desde CSV Raw.json` | `GET /health`, `POST /dataset/prepare-netflow-fox`, `POST /dataset/validate-netflow-fox` | Prepara y valida los CSV procesados |
| 01 | `01 - Importar ventanas temporales a Neo4j.json` | `GET /health`, `POST /neo4j/import-netflow-windows` | Escribe el grafo temporal con `resetDatabase=false` |
| 02 | `02 - Entrenamiento y puntuacion modelo GNN.json` | `GET /health`, `POST /gnn/train-score-evaluate` | Entrena, puntúa y evalúa `pyg_gnn_v2_netflow` |
| 03 | `03 - Enriquecer Neo4j con scores GNN.json` | `GET /health`, `POST /neo4j/import-netflow-gnn-scores` | Importa explícitamente los scores del modelo principal en Neo4j |
| 04 | `04 - Notificar anomalias GNN en Discord.json` | `GET /health`, `POST /alerts/gnn-discord-summary` | Genera un resumen de alerta sin enviarlo |
| 05 | `05 - Generar reporte y vistas Neo4j.json` | `GET /health`, `POST /reports/generate-final-report` | Genera informes y datos de visualización |

## Secuencia y parámetros relevantes

Los seis flujos se inician por separado. El diagrama muestra las dependencias de datos para reproducir el recorrido completo. La numeración propone un orden de ejecución manual.

```mermaid
flowchart TD
    A["00 · Preparar y validar"] --> B["01 · Cargar el grafo"]
    A --> C["02 · Entrenar desde CSV"]
    B --> D["03 · Incorporar puntuaciones"]
    C --> D
    D --> E["04 · Preparar el aviso"]
    D --> F["05 · Generar el informe"]
```

Cada flujo empieza por `GET /health`. Una respuesta correcta confirma que FastAPI está disponible. Antes del flujo 00, comprueba los tres CSV con `GET /dataset/check-raw-fox`. El flujo 05 se puede ejecutar sin pasar por el 04.

### Parámetros y efectos que conviene revisar

- El flujo 01 usa `resetDatabase=false` y no borra la base por defecto.
- El flujo 02 usa tráfico entre `2022-01-15T00:00:00` y `2022-01-16T23:59:59`, excluye la IP conocida del atacante para limpiar el entrenamiento y usa `safe_audit_only=false`, por lo que lanza entrenamiento real.
- El flujo 03 actualiza las puntuaciones activas a partir de `data/gnn/netflow_fox/gnn_scores.csv`.
- El flujo 04 usa `mode=offline_summary` y `notifyAndMark=false`. Prepara un mensaje con un límite de cinco elementos. La salida indica `discordMessageSent=false`.
- El flujo 05 genera artefactos locales y no necesita credenciales en el navegador.

## Qué cubre la prueba del tercer corte temporal

Los seis flujos usan el modelo principal. La [comparación de Neo4j y CSV](evaluacion_modelo.md) se realizó por separado. Estas tres rutas están disponibles en FastAPI, fuera de los flujos publicados.

| Ruta | Alcance |
|---|---|
| `GET /gnn/neo4j-pyg-status` | Consulta los artefactos disponibles |
| `POST /gnn/train-from-neo4j` | Muestra el plan por defecto. Con `dry_run=false` ejecuta la extracción, el entrenamiento y la evaluación |
| `POST /gnn/infer-from-neo4j` | Comprueba que existe el modelo y prueba la extracción en modo de lectura. Todavía no genera nuevas puntuaciones |

La reproducción del tercer corte desde Neo4j no importó sus resultados como puntuaciones activas.

## Configuración en n8n

1. Importar los seis JSON en `TFG-n8n`.
2. Confirmar que `TFG-n8n`, `TFG-gnn` y `TFG-neo4j` comparten `tfg-net`.
3. Comprobar que las peticiones usan `http://TFG-gnn:8000`.
4. Mantener los workflows inactivos hasta revisar parámetros, rutas y efectos de escritura.
5. Si se desea un envío real a Discord, añadir un nodo oficial después del resumen y asignarle una credencial creada localmente.
6. Volver a exportar y sanear cualquier modificación que deba conservarse en Git.

Los [flujos archivados](../tfg-n8n/workflows_legacy/) son históricos y no pertenecen a esta secuencia.
