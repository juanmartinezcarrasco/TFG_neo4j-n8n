# Del prototipo al trabajo final

El [primer prototipo](prototipo-inicial/) usaba Neo4j y n8n para detectar relaciones nuevas y preparar avisos. Identificar una conexión nueva era útil, pero dejaba una pregunta abierta. ¿Qué ocurre si dos equipos se comunican habitualmente y de pronto cambian el volumen, la frecuencia o los servicios utilizados?

La [versión final](../README.md) agrupa los flujos por minuto, aprende el comportamiento habitual y conserva las relaciones en el grafo para poder investigarlas. El [caso FOX](../docs/caso_fox.md) muestra cómo se usa esa información.

## Procedencia

- [Último estado del prototipo personal](https://github.com/juanmartinezcarrasco/TFG_neo4j-n8n/tree/543acc267df15bad6fe7cc68d5143997ea57779d). Sus archivos se conservan aquí tal como estaban en la raíz.
- [Versión académica de partida](https://github.com/juamarcar8/tfg-grafos-gnn-anomalias/tree/83d9bb206cfaaa1e84b75804589504ca38162b6b). Aporta los modelos, la evaluación y la orquestación del TFG.

Para una instalación nueva sigue la [guía de despliegue actual](../docs/despliegue_reproducible.md). Las rutas, los nombres de red y las instrucciones de la carpeta histórica corresponden al entorno antiguo.
