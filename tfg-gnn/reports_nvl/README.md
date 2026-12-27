[Inicio](../../README.md) · [Caso FOX](../../docs/caso_fox.md) · [Cómo generar otros informes](../../docs/reporte_visualizaciones.md)

# Visor de grafos de FOX con Neo4j NVL

El visor permite recorrer la topología de FOX y examinar las comunicaciones entre equipos. Lee una [instantánea local](public/graphs/index.json) del tercer corte temporal de Neo4j → PyTorch Geometric. Para explorarla basta con Node.js y npm. Si prefieres empezar sin instalar herramientas, abre `docs/fox.html` desde la copia local del repositorio.

## Arranque desde la raíz

Con Node.js 20, la versión configurada en las pruebas del repositorio, ejecuta lo siguiente.

```bash
cd tfg-gnn/reports_nvl
npm ci
npm run dev
```

Abre la dirección local que imprima Vite. Con `Ctrl+C` puedes detener el servidor.

## Recorrido recomendado

1. **Topología.** Localiza la VPN en la DMZ y los servidores de la intranet. Arrastra los nodos o usa la rueda para acercar la vista.
2. **Comunicaciones.** Selecciona la relación entre la VPN (`172.17.130.196`) y el servidor de ficheros (`10.35.33.111`). Consulta la puntuación y los flujos en el panel de detalle.
3. **Ventanas anómalas.** Busca el máximo del 18 de enero a las 11:59 UTC. Esta vista contabiliza tráfico de todos los orígenes, mientras que las conexiones entre pares se resumen para el periodo de prueba completo.

## Compilación y datos

Desde este directorio, `npm run build` genera `dist/`. Puedes revisar esa compilación con `npm run preview`. El script [generate_neo4j_nvl_report.py](../scripts/reporting/generate_neo4j_nvl_report.py) gestiona por separado la exportación y la copia del informe a `data/reports/neo4j_nvl/interactive_report/`.

El navegador usa `public/graphs-data.js` y los JSON de [public/graphs/](public/graphs/). No necesita una contraseña de Neo4j. La muestra original procede de `neo4j_fold3_scores.csv` y no modificó las puntuaciones activas de la base.

**Al regenerar el informe**, el script puede sustituir la muestra versionada por datos de la instalación local. Usa una copia de trabajo separada y revisa los cambios en `public/` antes de publicarlos. Las direcciones, servicios y nombres de una red real pueden ser confidenciales.
