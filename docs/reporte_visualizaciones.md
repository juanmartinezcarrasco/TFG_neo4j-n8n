# Informes y visualización Neo4j NVL

## Informes finales

El workflow 05 llama a `POST /reports/generate-final-report`. El endpoint genera el informe de análisis a partir del grafo y los artefactos disponibles y copia la salida consolidada a:

```text
tfg-gnn/data/reports/final_report/
```

Puede producir:

- `report.md`, `report.html` e `informe.html`;
- `report_interactive.html`;
- `report_summary.json` y `report_data.json`;
- tablas CSV y figuras SVG;
- JSON para grafos interactivos;
- consultas Cypher de respaldo.

Los directorios de salida son regenerables y no se publican en GitHub.

## Neo4j NVL

La visualización NVL se genera mediante:

```text
scripts/reporting/export_neo4j_nvl_graphs.py
scripts/reporting/generate_neo4j_nvl_report.py
tfg-gnn/reports_nvl/
```

El exportador consulta Neo4j desde Python. El generador prepara los JSON, construye `graphs-data.js` y compila el visor con NVL. Consulta el [arranque del visor](../tfg-gnn/reports_nvl/README.md) para explorar la muestra existente sin regenerarla.

Salida principal:

```text
tfg-gnn/data/reports/neo4j_nvl/interactive_report/index.html
```

Las vistas incluyen la topología general, DMZ, intranet, Internet externo, comunicaciones activas y anómalas, IPs relevantes y ventanas temporales destacadas.

El frontend no se conecta directamente a Neo4j. No solicita ni contiene host, usuario, contraseña o token. Toda consulta a la base se realiza previamente desde Python dentro del entorno controlado.

## Estado de las puntuaciones

La [muestra de FOX incluida](../tfg-gnn/reports_nvl/public/graphs/index.json) procede de las puntuaciones del tercer corte temporal extraídas del CSV de resultados. La prueba original no importó esas puntuaciones como activas.

**Al regenerar el informe desde la base**, la visualización refleja las puntuaciones activas en ese momento. El script puede sustituir los archivos versionados en `tfg-gnn/reports_nvl/public/`. Usa otra copia del repositorio y revisa los cambios para evitar publicar datos privados. La [guía de despliegue](despliegue_reproducible.md) explica la importación opcional de puntuaciones y las copias de seguridad.

Neo4j NVL y los informes permiten consultar e interpretar resultados. FastAPI prepara además un resumen que puede conectarse localmente a Discord. Ninguna de estas salidas modifica el modelo ni mejora sus métricas.

## Seguridad

- No incluir credenciales en HTML, JavaScript o JSON.
- No conectar el navegador directamente a Bolt.
- Anonimizar capturas si se utilizan datos ajenos al escenario público de laboratorio.
- Servir los informes únicamente en una interfaz local o en un entorno web protegido.
