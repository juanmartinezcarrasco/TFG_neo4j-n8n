[Volver al proyecto](../README.md)

# Guía del proyecto

## Explorar la demostración

Empieza por el [caso FOX](caso_fox.md). Sigue dos picos de actividad hasta los servidores que conviene investigar. Si tienes una copia local, abre `docs/fox.html` en el navegador para filtrar los destinos. Para recorrer el grafo completo de la demostración, usa el [visor Neo4j NVL](../tfg-gnn/reports_nvl/README.md).

## Elegir una ruta

| Objetivo | Punto de partida | Para profundizar |
|---|---|---|
| Comprobar los resultados | [Evaluación y errores](evaluacion_modelo.md) | [Tablas y métricas originales](../tfg-gnn/data/reports/README.md) |
| Entender cómo aprende el modelo | [De NetFlow a ventanas](metodologia_dataset_netflow.md) | [Arquitectura de la GNN](metodologia_gnn.md) |
| Reproducir el experimento | [Despliegue con Podman](despliegue_reproducible.md) | [Datos necesarios](../tfg-gnn/data/README.md) |
| Automatizar el proceso | [Arquitectura](pipeline_v2.md) | [Seis flujos de n8n y sus efectos](workflows_n8n_v2.md) |
| Investigar una alerta | [Activos y zonas](network_scope.md) | [Consultas Cypher](../tfg-neo4j/cypher/manual_design_fox/README.md) y [visualizaciones](reporte_visualizaciones.md) |
| Cambiar o depurar el código | [Guía de desarrollo](desarrollo.md) | [Pruebas de integración](../integration_tests/) |
| Preparar cambios | [Mapa del repositorio](estructura_repositorio.md) | [Pruebas y publicación](publicacion_github.md) |

## Qué versión estás viendo

La raíz contiene la versión final del trabajo. El [prototipo inicial](../historico/README.md) documenta la evolución desde la detección de conexiones nuevas. Sus flujos y los de `workflows_legacy` se conservan como referencia. Para ejecutar la versión final usa exclusivamente los [seis flujos actuales](../tfg-n8n/workflows/).
