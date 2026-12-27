# Datos y artefactos locales

Esta carpeta se rellena al ejecutar los scripts del proyecto. Los datasets y resultados masivos se excluyen de Git por tamaño, pero se mantiene esta guía para reconstruir la estructura.

## Entradas esperadas

Para FOX, los CSV originales deben situarse en:

```text
data/raw/fox/
├── tcp_complete.csv
├── tcp_nocomplete.csv
└── udp_complete.csv
```

Los paquetes NetFlow de FOX, HARRISON y WHEELER se publican en el registro oficial [AIT Netflow Data Set](https://zenodo.org/records/13168643). Deben respetarse sus condiciones de distribución; este repositorio no incluye una copia de los datasets.

Los escenarios HARRISON y WHEELER siguen la misma estructura bajo `data/raw/harrison/` y `data/raw/wheeler/` cuando se reproducen los experimentos entre escenarios.

## Directorios generados

| Ruta | Contenido |
|---|---|
| `processed/` | Tráfico normalizado y fichero externo de validación |
| `graphids/` | Adaptación histórica para GraphIDS; solo la generan los scripts legacy |
| `gnn/` | Grafos PyG, scores y evaluaciones por experimento |
| `analysis/` | Resúmenes de alcance y topología |
| `neo4j/` | Resúmenes de importación |
| `alerts/` | Resúmenes locales de alertas |
| `reports/` | Informes científicos y operativos |

Los [informes versionados](reports/README.md) resumen las pruebas temporales, la transferencia a otras redes y la comparación entre CSV y Neo4j. Los informes completos se regeneran localmente.

## Separación metodológica

`netflow_fox.csv` contiene tráfico y atributos estructurales. `validacion_fox.csv` contiene ground truth y se utiliza solo para limpieza controlada del entrenamiento, evaluación y reporting. No debe incorporarse a `x`, `edge_attr` ni a las características del modelo.
