# Arquitectura y flujos del proyecto

## Dos fases complementarias

La fase experimental usa CSV normalizados, Python y PyTorch Geometric para controlar las divisiones temporales, las características del modelo, la limpieza del entrenamiento y la evaluación entre escenarios.

La fase operativa incorpora Neo4j como repositorio del grafo temporal, FastAPI como interfaz de operaciones y n8n como orquestador. Neo4j almacena, consulta y ayuda a explicar el grafo. PyTorch Geometric entrena e infiere fuera de Neo4j.

## Flujo orquestado actual

El [flujo de n8n](workflows_n8n_v2.md) pide a FastAPI que prepare los CSV. A partir de los datos procesados se construyen dos representaciones complementarias.

- **Neo4j** conserva el origen, el servicio de destino y la ventana de cada comunicación para poder consultarlos.
- **PyTorch Geometric** toma los datos procesados y aprende a reconstruir las relaciones. El error relativo al umbral determina la puntuación.

El paso 03 escribe esas puntuaciones junto a las relaciones correspondientes en Neo4j. El [caso FOX](caso_fox.md) ilustra el tipo de investigación que permiten. Los datos de la demostración proceden de una validación independiente.

## Contenedores

| Contenedor | Función | Comunicación principal |
|---|---|---|
| `TFG-n8n` | Orquestación | HTTP a `http://TFG-gnn:8000` |
| `TFG-gnn` | Python, FastAPI, PyG e informes | Bolt a `bolt://TFG-neo4j:7687` |
| `TFG-neo4j` | Persistencia y consulta del grafo | Browser `7474`, Bolt `7687` |

Los tres servicios comparten la red Podman `tfg-net`.

## Operaciones disponibles

Los [seis flujos de n8n](workflows_n8n_v2.md) se inician manualmente y llaman a la [API de Python](../tfg-gnn/README.md). La guía de los flujos recoge cada petición y sus efectos de escritura.

## Extensión validada Neo4j→PyG

Se comprobó de forma independiente que Neo4j puede actuar como fuente del grafo para PyTorch Geometric. La validación FOX Fold 3 obtuvo:

- `101093` relaciones agregadas extraídas;
- `0` claves perdidas;
- `0` diferencias numéricas en los atributos principales;
- precision `0.98227`;
- recall `0.99469`;
- F1 `0.988439`.

Esta extensión se reproduce con `/gnn/train-from-neo4j` y con `extract_neo4j_graph_for_pyg.py`, `validate_neo4j_pyg_parity.py` y `train_score_evaluate_from_neo4j.py`, situados en `tfg-gnn/scripts/gnn/`. No está incluida en los seis workflows actuales. La prueba original no importó sus puntuaciones como activas, no sobrescribió `anomalyScore` ni `isAnomaly`, y no supone que todos los folds o experimentos entre escenarios se hayan repetido desde Neo4j.

## Reglas metodológicas

- `netflow_fox.csv` contiene tráfico y estructura.
- `validacion_fox.csv` solo interviene en la limpieza controlada, evaluación e informes.
- Etiquetas, fases, roles, atacante, contexto y clasificación de red no son variables de entrada.
- El umbral se obtiene del error de entrenamiento limpio, no de las etiquetas.
- Neo4j NVL y las alertas interpretan o comunican resultados; no modifican las métricas.
- El sistema es reproducible por lotes, no una plataforma SIEM completa en tiempo real.
