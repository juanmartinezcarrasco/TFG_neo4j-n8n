[Inicio](../README.md) · [Guía completa de despliegue](../docs/despliegue_reproducible.md)

# Laboratorio local con Podman

El archivo [compose.yaml](compose.yaml) conecta FastAPI, Neo4j y n8n en la red `tfg-net`. Los puertos se publican en `127.0.0.1` para trabajar desde el propio equipo. Si solo quieres ver el resultado del TFG, abre `docs/fox.html` desde la copia local.

## 1. Configuración inicial

Ejecuta estos comandos en PowerShell desde la raíz, con Podman y un proveedor de Compose instalados. En Windows, inicia antes la máquina de Podman.

```powershell
podman info
podman compose version
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edita `.env` y sustituye los marcadores de `NEO4J_PASSWORD` y `N8N_ENCRYPTION_KEY` antes del primer arranque. Conserva la clave de n8n para poder leer las credenciales de la instancia en sesiones posteriores.

## 2. Arranque

```powershell
podman network inspect tfg-net *> $null
if ($LASTEXITCODE -ne 0) { podman network create tfg-net }
podman compose --env-file .env -f deployment/compose.yaml up -d --build
podman ps
```

Cuando la API haya terminado de arrancar, comprueba su estado.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

| Servicio | Dirección local | Finalidad |
|---|---|---|
| FastAPI | http://127.0.0.1:8000/docs | Examinar y probar operaciones |
| Neo4j Browser | http://127.0.0.1:7474/browser | Consultar el grafo |
| n8n | http://127.0.0.1:5678 | Importar y ejecutar los flujos |

La API debe devolver `status=ok` y `service=TFG-gnn`. Revisa la [configuración de Neo4j y n8n](../docs/despliegue_reproducible.md) y las [entradas FOX](../tfg-gnn/data/README.md) antes de procesar datos.

## 3. Parada con conservación de datos

```powershell
podman compose --env-file .env -f deployment/compose.yaml down
```

Los volúmenes conservan la base de datos y el estado de n8n. El directorio `tfg-gnn/data/` conserva los archivos generados en el equipo.
