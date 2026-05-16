# TFG_neo4j-n8n

Proyecto para construir una base de datos de relaciones de red a partir de datos NetFlow del dataset AIT-LDS, usando n8n como orquestador y Neo4j como base de datos de grafos.

## Objetivo

Detectar:

- Nuevos activos
- Nuevos servicios
- Nuevas relaciones entre activos y servicios

## Arquitectura

- Neo4j: base de datos de grafos.
- n8n: orquestador de workflows.
- Podman: ejecución de contenedores.
- Dataset NetFlow: fuente de datos.

## Puertos

- Neo4j Browser: http://localhost:7474
- Neo4j Bolt: bolt://localhost:7687
- n8n: http://localhost:5678

## Estructura

- `cypher/`: scripts de Neo4j.
- `workflows/`: exports de workflows de n8n.
- `scripts/`: scripts auxiliares.
- `data/`: dataset y CSVs procesados.
- `volumes/`: datos persistentes de contenedores. No se sube a Git.

## Estado actual

- Neo4j funciona en contenedor `TFG-neo4j`.
- n8n funciona en contenedor `TFG-n8n`.
- Ambos están conectados mediante la red `TFG-net`.
