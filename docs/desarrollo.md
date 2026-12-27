[Inicio](../README.md) · [Guías](README.md) · [Flujos de n8n](workflows_n8n_v2.md)

# Cómo modificar y probar el proyecto

Los comandos de esta página se ejecutan desde la raíz con Python 3.11. El contenedor sigue arrancando `scripts.api.pipeline_api:app` desde `tfg-gnn/`. Cada bloque puede probarse sin desplegar el laboratorio completo.

## Dónde hacer cada cambio

| Tarea | Archivo de partida | Qué se mantiene separado |
|---|---|---|
| Modificar una petición de n8n | [Esquemas](../tfg-gnn/scripts/api/schemas.py) y [rutas](../tfg-gnn/scripts/api/routes/) | Las rutas traducen la petición en argumentos. El [ejecutor](../tfg-gnn/scripts/api/runtime.py) lanza los procesos y comprueba su resultado. |
| Cambiar cómo se agrupan los flujos | [Características](../tfg-gnn/scripts/gnn/features.py) | Las [etiquetas](../tfg-gnn/scripts/gnn/labels.py) se preparan aparte y se unen por identificador. |
| Incorporar otra fuente | [Adaptadores de entrenamiento](../tfg-gnn/scripts/gnn/source.py) | Cada ejecución selecciona su lector, su agregación y sus rutas de salida. El [experimento desde Neo4j](../tfg-gnn/scripts/gnn/train_score_evaluate_from_neo4j.py) muestra cómo hacerlo. |
| Ajustar el modelo o el umbral | [Red y optimización](../tfg-gnn/scripts/gnn/network.py) · [Evaluación](../tfg-gnn/scripts/gnn/evaluation.py) | El umbral solo utiliza los errores del entrenamiento. Puede probarse con NumPy sin cargar los pesos. |
| Cambiar un informe | [Generador](../tfg-gnn/scripts/reporting/generate_analysis_report.py) · [Componentes](../tfg-gnn/scripts/reporting/analysis/) | `queries.py` consulta Neo4j. `dataset.py` reúne los resultados. `executive.py`, `html_report.py` y `markdown.py` les dan formato. `validation.py` comprueba las salidas. |

## Pruebas rápidas

```bash
python -m compileall -q tfg-gnn/scripts
python -m unittest discover -s tests -v
```

Estas pruebas usan solo la biblioteca estándar. Comprueban los archivos CSV, los enlaces de documentación, la demo y las rutas que figuran en las exportaciones de n8n.

## Pruebas de integración

En un entorno virtual con Python 3.11, instala las dependencias de prueba y ejecuta la segunda batería.

```bash
python -m pip install -r integration_tests/requirements.txt
python -m unittest discover -s integration_tests -v
```

La prueba del flujo 00 escribe 39 flujos TCP y UDP en un directorio temporal, pasa por la API y obtiene 26 comunicaciones agregadas. Luego intercambia dos filas de validación y comprueba que la API informa del fallo. Otras pruebas reconstruyen las métricas de FOX y generan informes con una sesión simulada de Neo4j.

Las pruebas de integración no descargan AIT, envían avisos ni entrenan el modelo. Para repetir el experimento completo consulta la [guía del laboratorio](despliegue_reproducible.md).

## Comprobar una operación antes de ejecutarla

- `POST /gnn/train-score-evaluate` con `safe_audit_only=true` devuelve los argumentos previstos con `trainingPerformed=false`. No ejecuta el entrenamiento ni lee el resumen de una ejecución anterior.
- `POST /gnn/train-from-neo4j` devuelve el plan por defecto. Con `dry_run=false` sí ejecuta el experimento.
- `POST /gnn/infer-from-neo4j` admite únicamente la comprobación de extracción. Una petición de inferencia real recibe un error explícito.
- El flujo 05 respeta la selección de HTML, Markdown, tablas y visor interactivo. Las opciones omitidas no se anuncian como resultados nuevos. Los archivos previos de otros formatos pueden seguir en disco. Para conocer las salidas de la última ejecución, consulta `report_summary.json`.
