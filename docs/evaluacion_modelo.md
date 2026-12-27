[Inicio](../README.md) · [Caso FOX](caso_fox.md) · [Informes originales](../tfg-gnn/data/reports/README.md)

# Evaluación del modelo

## Qué mide una predicción

Una predicción se refiere a **una comunicación en un minuto**. Se agrupan los flujos que comparten `window_id`, `src_ip`, `dst_ip`, `dst_port` y `protocol`. Si algún flujo del grupo tiene etiqueta maliciosa, la comunicación cuenta como positiva en la evaluación.

La GNN intenta reconstruir la comunicación. Se marca una anomalía cuando el error alcanza o supera el percentil 99 del error de entrenamiento limpio. La puntuación normalizada es el cociente entre el error y ese umbral. Las etiquetas se mantienen fuera de las características del modelo y se usan para la limpieza controlada del entrenamiento y la evaluación.

- **Precisión** responde a cuántas de las comunicaciones señaladas eran maliciosas.
- **Sensibilidad** o *recall* mide qué proporción de las comunicaciones maliciosas detectó el modelo.
- **F1** es la media armónica de ambas. Un F1 alto puede coexistir con una detección deficiente en una fase poco frecuente.

## ¿Qué ocurre al reservar el tráfico futuro?

La evaluación global obtuvo F1 **0,9192** sobre las 101.093 relaciones de FOX e incluye el periodo de entrenamiento. Para medir qué ocurre al observar tráfico posterior, se probaron tres cortes temporales. En cada uno, el entrenamiento comienza el 15 de enero de 2022 y la prueba termina el 19 de enero.

| Ejecución | Inicio de la prueba | Precisión | Sensibilidad | F1 | Falsos positivos | Falsos negativos |
|---|---|---:|---:|---:|---:|---:|
| Corte 1 · CSV | 16 ene, 00:00:00 | 0,9693 | 0,9225 | 0,9454 | 829 | 2.201 |
| Corte 2 · CSV | 17 ene, 00:00:00 | 0,9775 | 0,9737 | 0,9756 | 603 | 707 |
| Corte 3 · CSV | 17 ene, 09:04:46 | 0,9822 | 0,9947 | 0,9884 | 475 | 140 |
| Corte 3 · Neo4j | 17 ene, 09:04:46 | 0,9823 | 0,9947 | 0,9884 | 473 | 140 |

Al cambiar de corte también cambia la muestra de prueba. El tercero aprovecha el instante conocido del primer ataque de FOX. Es una referencia experimental favorable que habría que volver a evaluar en una red nueva.

[Particiones, umbrales, PR-AUC y ROC-AUC](../tfg-gnn/data/reports/fold_validation_summary/fold_metrics_comparison.csv)

## ¿Se puede entrenar a partir del grafo almacenado?

Se compararon las 101.093 relaciones extraídas de Neo4j con las obtenidas desde los CSV. Coincidieron las claves y los atributos numéricos comprobados. Después se repitió el tercer corte usando el grafo extraído. Las dos ejecuciones evaluaron 61.789 comunicaciones y produjeron el mismo F1 redondeado a cuatro decimales. Los umbrales y dos falsos positivos de diferencia explican por qué conviene conservar ambas filas.

| Tercer corte desde Neo4j | Marcada como anomalía | Clasificada como normal |
|---|---:|---:|
| Comunicación maliciosa | 26.206 | 140 |
| Comunicación legítima | 473 | 34.970 |

[Paridad de las entradas](../tfg-gnn/data/reports/neo4j_to_pyg/02_parity_report.md) · [Comparación completa del corte 3](../tfg-gnn/data/reports/neo4j_to_pyg/fox_fold3/neo4j_vs_csv_fold3_comparison.csv)

## ¿Se mantiene el rendimiento en otra red?

| Entrenamiento → prueba | Precisión | Sensibilidad | F1 | Falsos positivos | Falsos negativos |
|---|---:|---:|---:|---:|---:|
| FOX → HARRISON | 0,9772 | 0,8369 | 0,9016 | 797 | 6.647 |
| FOX → WHEELER | 0,9781 | 0,8981 | 0,9364 | 981 | 4.971 |
| FOX + HARRISON → WHEELER | 0,8830 | 0,8986 | 0,8908 | 5.809 | 4.948 |

En WHEELER, añadir HARRISON al entrenamiento permitió detectar **23 comunicaciones maliciosas más** a costa de **4.828 falsos positivos adicionales**. Para un equipo que debe revisar las alarmas, esa diferencia puede condicionar la elección del modelo.

[Comparación entre escenarios](../tfg-gnn/data/reports/cross_scenario/wheeler_experiments_comparison.csv) · [Informe de HARRISON](../tfg-gnn/data/reports/cross_scenario/fox_to_harrison/cross_scenario_report.md) · [Informe de WHEELER](../tfg-gnn/data/reports/cross_scenario/fox_to_wheeler/cross_scenario_report.md)

## El límite de NetFlow en estas pruebas

La sensibilidad frente a la exfiltración por DNS (`dnsteal`) fue **cero en los tres escenarios**. Estos datos de flujo carecen de los nombres consultados y del contenido de las consultas. Como diagnóstico, si se excluye esa fase al evaluar FOX → WHEELER, el F1 pasa de 0,9364 a 0,9853. La comparación principal conserva todas las fases.

[Resultados por fase en FOX](../tfg-gnn/data/reports/fold_validation_summary/phase_recall_comparison.csv) · [Análisis de DNS](../tfg-gnn/data/reports/fold_validation_summary/dnsteal_summary.csv) · [Qué medir en un piloto empresarial](caso_fox.md#del-laboratorio-a-una-empresa)
