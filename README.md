# Detección de anomalías en el tráfico de red con grafos

**[Juan Martínez Carrasco](https://github.com/juanmartinezcarrasco)** · Trabajo Fin de Grado · Escuela Técnica Superior de Ingeniería, Universidad de Sevilla

[Explorar el caso FOX](docs/caso_fox.md) · [Resultados](docs/evaluacion_modelo.md) · [Despliegue con Podman](docs/despliegue_reproducible.md) · [Documentación](docs/README.md)

¿Qué distingue una sesión de teletrabajo de una exploración de la red interna? Una conexión al servidor de ficheros puede ser rutinaria. Miles de conexiones a servicios distintos en un minuto merecen una segunda mirada.

Este proyecto transforma flujos **NetFlow** en un grafo temporal. Una red neuronal de grafos aprende el comportamiento habitual y asigna una puntuación a cada comunicación. El analista puede seguir esa misma relación en **Neo4j**, identificar el origen y averiguar qué servicios recibieron tráfico fuera de lo habitual.

[![Caso FOX. La VPN concentra comunicaciones anómalas hacia tres destinos de la DMZ y dos servidores internos.](docs/figuras/fox.svg)](docs/caso_fox.md)

En FOX, una red empresarial simulada, el detector señaló **9.686 comunicaciones en un minuto**. Al revisar todo el periodo de prueba, los cinco pares de equipos con las puntuaciones más altas de la muestra tenían un mismo origen, el servidor VPN. Dos de los destinos eran servidores de la red interna. El grafo permite priorizar esos servidores para investigar las sesiones de acceso remoto. Una anomalía por sí sola no confirma una intrusión.

## Probarlo sin entrenar el modelo

Descarga el [ZIP del repositorio](https://github.com/juanmartinezcarrasco/TFG_neo4j-n8n/archive/refs/heads/main.zip) y extráelo completo, o clónalo con Git.

```bash
git clone https://github.com/juanmartinezcarrasco/TFG_neo4j-n8n.git
cd TFG_neo4j-n8n
```

- **Con un navegador.** Abre `docs/fox.html` desde la copia local. Explora las ventanas con más anomalías y filtra los destinos de la VPN por zona. Funciona sin conexión, credenciales ni instalaciones.
- **Con Node.js y npm.** Abre el [visor interactivo Neo4j NVL](tfg-gnn/reports_nvl/README.md) para recorrer la topología completa o inspeccionar las relaciones una a una.

```bash
cd tfg-gnn/reports_nvl
npm ci
npm run dev
```

Abre la dirección local que muestra Vite. Las dos vistas utilizan la [misma muestra de FOX](tfg-gnn/reports_nvl/public/graphs/index.json). Para procesar los CSV originales, entrenar y cargar una base propia, sigue la [guía de reproducción](docs/despliegue_reproducible.md).

## Cómo funciona

1. **Preparar los datos.** Python agrupa los flujos en ventanas de 60 segundos por origen, destino, puerto y protocolo. Las etiquetas se guardan aparte.
2. **Aprender el patrón habitual.** Neo4j conserva el grafo. En paralelo, PyTorch Geometric entrena una GNN con `GINEConv` sobre tráfico normal. El error de reconstrucción se compara con el percentil 99 del entrenamiento.
3. **Investigar.** Las puntuaciones se vinculan a las relaciones originales. Los informes recuperan la secuencia temporal, los equipos y los servicios que conviene revisar.

Los [seis flujos de n8n](docs/workflows_n8n_v2.md) coordinan estas operaciones a través de FastAPI. Se inician manualmente. El flujo 04 prepara un resumen para Discord y **no envía mensajes** en la configuración publicada.

## Qué muestran las pruebas

Cada predicción corresponde a una **comunicación agregada durante un minuto**. Un único incidente puede generar miles de comunicaciones.

| Entrenamiento y prueba | Precisión | Sensibilidad | F1 | Falsas alarmas |
|---|---:|---:|---:|---:|
| FOX, evaluación global | 96,63 % | 87,64 % | 0,9192 | 914 |
| FOX, tercer corte temporal desde CSV | 98,22 % | 99,47 % | 0,9884 | 475 |
| FOX, tercer corte desde Neo4j | 98,23 % | 99,47 % | 0,9884 | 473 |
| FOX → HARRISON | 97,72 % | 83,69 % | 0,9016 | 797 |
| FOX → WHEELER | 97,81 % | 89,81 % | 0,9364 | 981 |

La evaluación global incluye el periodo de entrenamiento. Las pruebas temporales reservan el tráfico posterior. Al cambiar de red sin reentrenar, la precisión se mantuvo por encima del 97 %, pero bajó la sensibilidad. **La exfiltración DNS (`dnsteal`) pasó inadvertida en los tres escenarios.** NetFlow no recoge los nombres consultados.

[Comparar las particiones y los errores](docs/evaluacion_modelo.md) · [Consultar los informes originales](tfg-gnn/data/reports/README.md)

## Aplicación en empresas

El prototipo analiza datos de laboratorio por lotes. La siguiente etapa sería conectar sondas en distintas sedes y actualizar el grafo con los nuevos flujos. Si un terminal de almacén que solo usa la aplicación de inventario empieza a contactar con servidores de otras delegaciones, un flujo de n8n podría abrir una incidencia con las conexiones que explican el aviso.

Un piloto tendría que medir las falsas alarmas por servicio, el retraso entre observación y alerta y el tiempo que necesita un analista para identificar los equipos afectados. [Propuesta de piloto y límites actuales](docs/caso_fox.md#del-laboratorio-a-una-empresa).

## Mapa del proyecto

| Ruta | Contenido |
|---|---|
| [`tfg-gnn/`](tfg-gnn/) | Datos, modelos, API, experimentos e informes |
| [`tfg-n8n/workflows/`](tfg-n8n/workflows/) | Seis flujos vigentes, del 00 al 05 |
| [`tfg-neo4j/`](tfg-neo4j/) | Esquema, restricciones y consultas Cypher |
| [`deployment/`](deployment/) | Contenedores y red de laboratorio |
| [`docs/`](docs/) | Guías y metodología |
| [`tests/`](tests/) | Pruebas de datos, enlaces, resultados y flujos de n8n |
| [`historico/`](historico/README.md) | Primer prototipo de detección de relaciones nuevas |

Las [pruebas locales](docs/publicacion_github.md) se ejecutan desde la raíz con `python -m unittest discover -s tests -v`. Solo requieren la biblioteca estándar de Python. La [guía de desarrollo](docs/desarrollo.md) explica dónde modificar cada etapa y cómo probar la API, las métricas y los informes sin desplegar Neo4j.

## Autoría y fuentes

**Análisis de tráfico de red mediante grafos y redes neuronales para la detección de anomalías**. Grado en Ingeniería de las Tecnologías de Telecomunicación, julio de 2026. Trabajo tutorizado por Agustín Walabonso Lara Romero y Vicente Jesús Mayor Gallego.

[Repositorio universitario](https://github.com/juamarcar8/tfg-grafos-gnn-anomalias) · [AIT Netflow Data Set](https://zenodo.org/records/13168643) · [Cómo citar el software](CITATION.cff) · [Seguridad](SECURITY.md)
