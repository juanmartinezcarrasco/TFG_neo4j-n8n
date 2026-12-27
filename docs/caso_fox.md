[Inicio](../README.md) · [Guías](README.md) · [Evaluación](evaluacion_modelo.md)

# FOX · ¿Hasta dónde llegó la actividad de la VPN?

El 18 de enero de 2022, a las 11:59 UTC, el detector marcó **9.686 comunicaciones en un minuto**. En una red con miles de servicios, ¿por dónde empezaría un analista?

En este ejercicio se usan los datos de FOX, una empresa simulada del conjunto AIT NetFlow. Puedes seguirlo aquí mismo o abrir `docs/fox.html` en una copia local del repositorio. La página funciona sin conexión.

## 1. Acotar el intervalo

Primero se ordenan las ventanas de un minuto por número de comunicaciones anómalas. Dos momentos destacan sobre el resto.

| Hora UTC | Comunicaciones marcadas | Fase que comienza en el escenario |
|---|---:|---|
| 11:59 | 9.686 | Exploración de la red |
| 12:17 | 8.459 | Búsqueda de servicios |

Cada comunicación agrupa los flujos que comparten origen, destino, puerto, protocolo y minuto. Las cifras abarcan **todos los orígenes**. La correspondencia con las fases se comprueba después de puntuar el tráfico. El modelo desconoce el calendario de ataques.

[Consultar las ventanas de la muestra](../tfg-gnn/reports_nvl/public/graphs/top_anomalous_windows.json)

## 2. Identificar los equipos que conviene revisar

Ahora se amplía la consulta al periodo de prueba completo, del 17 al 19 de enero. Entre los pares de origen y destino de la vista de comunicaciones, los cinco con mayor puntuación máxima parten del **servidor VPN** (`172.17.130.196`).

![Cinco destinos destacados del servidor VPN en FOX](figuras/fox.svg)

En la demo, elige **Red interna**. Se muestran tres destinos. El servidor de intranet (`10.35.35.206`) y el de ficheros (`10.35.33.111`) concentran 2.844 comunicaciones anómalas. El cortafuegos interno suma otra. Al cambiar a **DMZ**, la zona que aloja los servicios expuestos al exterior, aparecen cuatro destinos más.

Despliega el servidor de intranet. Su puntuación máxima es **5,95**. El modelo divide el error de reconstrucción entre el umbral aprendido. Un valor de 1 alcanza el umbral y 5,95 indica un error casi seis veces mayor. La puntuación expresa cuánto se aleja el tráfico del patrón aprendido. No es una probabilidad de ataque.

[Inspeccionar las comunicaciones](../tfg-gnn/reports_nvl/public/graphs/communications_full.json) · [Recorrer el grafo con NVL](../tfg-gnn/reports_nvl/README.md)

## 3. Contrastar la hipótesis

Una VPN puede representar a muchos usuarios. Atribuir toda la actividad a una persona a partir de la IP sería un error. El siguiente paso consistiría en cotejar las sesiones de la VPN con los registros de acceso a los dos servidores, empezando por los minutos señalados.

Si corresponden a una tarea de inventario autorizada, el equipo podría documentar la excepción. Si una misma sesión llega a recursos ajenos a su función, dispondría de un intervalo y dos destinos concretos para abrir una investigación.

## Del laboratorio a una empresa

El prototipo trabaja por lotes. La prueba técnica que permite plantear un piloto es la [comparación de la extracción desde Neo4j con los CSV](../tfg-gnn/data/reports/neo4j_to_pyg/02_parity_report.md). Ambas rutas recuperaron las mismas **101.093 relaciones**, sin perder claves ni alterar los atributos numéricos comparados. Así se podría estudiar el mismo grafo que utiliza el analista para investigar una alerta.

Un piloto en dos sedes podría responder a una pregunta concreta. ¿Qué equipos han empezado a contactar con servicios de la otra sede que nunca habían utilizado?

1. **Observar.** Las sondas de cada sede recogerían metadatos de flujo en puntos autorizados. Habría que identificar la sede, sincronizar relojes y evitar contar dos veces el mismo tráfico.
2. **Relacionar.** Cada nueva ventana actualizaría el grafo. Conservar la sede junto a la dirección IP distinguiría equipos de delegaciones que usan el mismo rango privado.
3. **Investigar.** Si un terminal de almacén empieza a contactar con servidores de otra sede, n8n podría agrupar los avisos en una incidencia con los destinos, el intervalo y el historial de comunicaciones. Un analista decidiría si procede actuar.

Para comprobar su utilidad, se compararían investigaciones con y sin la vista de grafo. Importarían el tiempo hasta identificar los equipos implicados, las falsas alarmas por servicio y el retraso entre la observación y el aviso. El piloto requeriría permisos de acceso, seudonimización y plazos de conservación definidos.

**Límite observado.** La exfiltración por DNS pasó inadvertida en los tres escenarios. Una línea de trabajo sería evaluar si añadir metadatos de las consultas DNS mejora la detección y qué coste tiene en privacidad y falsas alarmas.

## Procedencia de la demostración

La [instantánea incluida](../tfg-gnn/reports_nvl/public/graphs/index.json) corresponde al tercer corte temporal de FOX, con 61.789 comunicaciones evaluadas desde Neo4j en PyTorch Geometric. La vista de comunicaciones muestra una selección de pares. Los recuentos por destino cubren todo el periodo de prueba y no se pueden atribuir en bloque a los dos minutos destacados.

El [flujo 02 de n8n](workflows_n8n_v2.md) entrena el modelo principal desde los CSV. La prueba del tercer corte desde Neo4j se ejecutó por separado. Sus resultados están en la [comparación de ambos métodos](../tfg-gnn/data/reports/neo4j_to_pyg/fox_fold3/neo4j_vs_csv_fold3_comparison.csv).
