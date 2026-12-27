[Inicio](../README.md) · [Mapa del proyecto](estructura_repositorio.md)

# Mantenimiento y comprobaciones antes de publicar

El repositorio personal se mantiene en [juanmartinezcarrasco/TFG_neo4j-n8n](https://github.com/juanmartinezcarrasco/TFG_neo4j-n8n). La [procedencia de los dos historiales](../historico/README.md) se documenta por separado.

## Pruebas desde la raíz

Con Python 3.11 se pueden comprobar la sintaxis, los enlaces locales, los CSV de prueba, las rutas de n8n y la correspondencia entre la demo y los resultados publicados. Estas pruebas usan la biblioteca estándar y no necesitan bases de datos ni los CSV originales de AIT.

```bash
python -m compileall -q tfg-gnn/scripts
python -m unittest discover -s tests -v
```

Para validar el visor con Node.js y npm, ejecuta también estas órdenes desde la raíz.

```bash
npm --prefix tfg-gnn/reports_nvl ci
npm --prefix tfg-gnn/reports_nvl run build
```

Abre `docs/fox.html` en el navegador. Comprueba que se muestran cinco minutos, siete destinos de la VPN y tres al seleccionar la red interna. El [flujo de integración continua](../.github/workflows/quality.yml) realiza las comprobaciones automáticas en cada envío de cambios y solicitud de integración.

## Qué revisar en Git

```bash
git remote -v
git status --short
git diff --stat
git diff --cached --stat
git diff --cached --check
```

- Confirma que el destino de publicación es el repositorio personal y revisa los archivos preparados para el commit.
- Deja fuera las credenciales, `.env`, los CSV originales y los volcados de las bases de datos.
- Comprueba que las exportaciones actuales de n8n estén inactivas y sin credenciales. Mantén las pruebas locales fuera de `tfg-n8n/workflows/`.
- Si generaste informes en otra red, revisa los cambios en `tfg-gnn/reports_nvl/public/`. Git ya conoce esos archivos y los cambios aparecen aunque estén dentro de un directorio con resultados generados.
- Para cambiar las cifras del README, conserva la partición, el modelo y la tabla que justifican el cambio. La [evaluación](evaluacion_modelo.md) enlaza las evidencias de referencia.

Consulta la [guía de seguridad](../SECURITY.md) antes de compartir informes, configuraciones o pesos del modelo.
