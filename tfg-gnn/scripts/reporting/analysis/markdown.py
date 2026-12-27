"""Documento técnico en Markdown."""

from __future__ import annotations

from scripts.reporting.analysis.formatting import clean_text, display, rounded
from scripts.reporting.analysis.model_data import model_rows_from_comparison
from scripts.reporting.analysis.sections import (
    build_conclusions,
    markdown_general_figures,
    markdown_table,
    markdown_visual_graph_figures,
)


def build_markdown(data: dict) -> str:
    global_summary = data["globalSummary"]
    network_scope = data.get("networkScope", {})
    anomaly_summary = data["anomalySummary"]
    topology = data["topology"]
    conclusions = build_conclusions(data)

    top_anomaly_columns = [
        ("srcIp", "srcIp"),
        ("srcContextRole", "srcContextRole"),
        ("srcContextNetwork", "srcContextNetwork"),
        ("srcScope", "srcScope"),
        ("srcAssetScope", "srcAssetScope"),
        ("sourceNetworkZone", "sourceNetworkZone"),
        ("serviceId", "serviceId"),
        ("port", "port"),
        ("proto", "proto"),
        ("serviceScope", "serviceScope"),
        ("serviceKind", "serviceKind"),
        ("windowId", "windowId"),
        ("phase", "phase"),
        ("label", "label"),
        ("score", "score"),
        ("flows", "flows"),
        ("bytes", "bytes"),
    ]
    suspicious_columns = [
        ("ip", "ip"),
        ("role", "role"),
        ("network", "network"),
        ("scope", "scope"),
        ("assetScope", "assetScope"),
        ("networkZone", "networkZone"),
        ("anomalyCount", "anomalyCount"),
        ("maxScore", "maxScore"),
        ("uniqueServices", "uniqueServices"),
        ("phases", "phases"),
        ("labels", "labels"),
    ]
    service_columns = [
        ("serviceId", "serviceId"),
        ("serviceIp", "serviceIp"),
        ("port", "port"),
        ("proto", "proto"),
        ("serviceScope", "serviceScope"),
        ("serviceKind", "serviceKind"),
        ("networkZone", "networkZone"),
        ("anomalyCount", "anomalyCount"),
        ("uniqueSources", "uniqueSources"),
        ("maxScore", "maxScore"),
        ("phases", "phases"),
        ("labels", "labels"),
    ]
    timeline_columns = [
        ("windowId", "windowId"),
        ("start", "start"),
        ("end", "end"),
        ("phase", "phase"),
        ("anomalyCount", "anomalyCount"),
        ("maxScore", "maxScore"),
        ("meanScore", "meanScore"),
        ("topSourceIps", "topSourceIps"),
        ("topServices", "topServices"),
        ("topLabels", "topLabels"),
    ]
    case_columns = [
        ("caseId", "caseId"),
        ("title", "title"),
        ("severity", "severity"),
        ("srcIp", "srcIp"),
        ("serviceId", "serviceId"),
        ("windowId", "windowId"),
        ("phase", "phase"),
        ("label", "label"),
        ("anomalyScore", "anomalyScore"),
    ]
    graph_columns = [
        ("graphId", "graphId"),
        ("title", "title"),
        ("description", "description"),
        ("mode", "mode"),
        ("period", "period"),
        ("nodes", "nodes"),
        ("relationships", "relationships"),
        ("query", "query"),
    ]
    internal_map_columns = [
        ("graphId", "graphId"),
        ("title", "title"),
        ("mode", "mode"),
        ("period", "period"),
        ("nodes", "nodes"),
        ("relationships", "relationships"),
        ("deviceCount", "devices"),
        ("serviceCount", "services"),
        ("candidateEdges", "candidateEdges"),
        ("selectedEdges", "selectedEdges"),
    ]

    phase_note = (
        "La secuencia agrupa por fase cuando existe el metadato `dominantAttackPhase`."
        if anomaly_summary["hasPhaseData"]
        else "No se han detectado fases pobladas; la secuencia se agrupa por ventanas temporales anómalas."
    )

    visual_section = markdown_table(
        data["visualGraphs"],
        graph_columns,
        "No hay vistas Viz* disponibles. Ejecute Workflow 08 para generarlas.",
    )
    internal_maps = data.get("internalCommunicationMaps", {})
    scenario_maps = data.get("scenarioCommunicationMaps", {})
    model_comparison = data.get("modelComparison", {})
    model_rows = model_rows_from_comparison(model_comparison)
    for row in model_rows:
        row["model"] = row.pop("label")
    model_columns = [
        ("model", "modelo"),
        ("precision", "precision"),
        ("recall", "recall"),
        ("f1", "f1"),
        ("prAuc", "prAuc"),
        ("anomalyRate", "anomalyRate"),
        ("anomalyRows", "anomalyRows"),
        ("rowsScored", "rowsScored"),
        ("usesPytorchGeometric", "PyG"),
        ("usesMessagePassing", "messagePassing"),
        ("usesEdgeAttrInMessagePassing", "edgeAttrMessagePassing"),
    ]
    scenario_map_columns = [
        ("graphId", "graphId"),
        ("title", "title"),
        ("period", "period"),
        ("nodes", "nodes"),
        ("relationships", "relationships"),
        ("deviceCount", "devices"),
        ("serviceCount", "services"),
        ("attackerIncluded", "attackerIncluded"),
        ("candidateEdges", "candidateEdges"),
        ("selectedEdges", "selectedEdges"),
    ]
    attacker_columns = [
        ("graphId", "graphId"),
        ("attacker", "attacker"),
        ("service", "service"),
        ("serviceNetwork", "serviceNetwork"),
        ("bytes", "bytes"),
        ("flows", "flows"),
        ("phases", "phases"),
        ("anomalies", "anomalies"),
        ("maxScore", "maxScore"),
    ]

    lines = [
        "# Informe automático de análisis de tráfico",
        "",
        "## 1. Resumen ejecutivo",
        "",
        f"- Fecha de generación: `{data['generatedAt']}`",
        f"- IPs observadas en grafo: `{global_summary['observedIps']}`",
        f"- Activos protegidos: `{network_scope.get('protectedEnterpriseAssets', 0)}`",
        f"- Activos conocidos del escenario: `{network_scope.get('knownScenarioAssets', 0)}`",
        f"- Endpoints externos observados: `{network_scope.get('externalObservedEndpoints', network_scope.get('externalEndpoints', 0))}`",
        f"- Endpoints especiales observados: `{network_scope.get('specialEndpoints', 0)}`",
        f"- Endpoints de servicio observados: `{global_summary['observedServiceEndpoints']}`",
        f"- Endpoints de servicio sobre activos empresariales: `{data.get('serviceScope', {}).get('enterpriseServiceEndpointsObserved', 0)}`",
        f"- Servicios candidatos: `{data.get('serviceScope', {}).get('candidateEnterpriseServices', 0)}`",
        f"- Puertos posiblemente escaneados: `{data.get('serviceScope', {}).get('scannedPortEndpoints', 0)}`",
        f"- Ventanas temporales: `{global_summary['timeWindows']}`",
        f"- Relaciones scoreadas: `{global_summary['scoredRelationships']}`",
        f"- Relaciones anómalas: `{global_summary['anomalyRelationships']}`",
        f"- Ventanas anómalas: `{global_summary['anomalyWindows']}`",
        f"- Score máximo: `{display(global_summary['maxAnomalyScore'])}`",
        f"- Score medio: `{display(global_summary['meanAnomalyScore'])}`",
        "",
        "El informe resume actividad anómala observada a partir de scores GNN ya importados en Neo4j. "
        "La lectura temporal es aproximada y no implica causalidad fuerte.",
        "",
        "## Resumen visual",
        "",
        markdown_general_figures(data),
        "",
        "Informe interactivo offline: [abrir `report_interactive.html`](report_interactive.html).",
        "",
        "## Mapa de comunicaciones internas",
        "",
        "Estos mapas son una capa visual agregada, separada del grafo operativo. "
        "Solo muestran relaciones bipartitas `Device interno -> Service interno`, sin nodos `TimeWindow`, "
        "`AttackPhase`, `NetworkZone`, IPs externas ni relaciones por ventana sin agregar.",
        "",
        "- Modo empleados internos: dispositivos con rol `internal_employee_*` consumiendo servicios internos.",
        "- Modo red interna completa: activos internos protegidos o conocidos del escenario consumiendo servicios internos.",
        "- Periodos: antes del ataque, durante el ataque y dataset completo.",
        "- Leyenda: amarillo = Device interno, rojo = Device interno con actividad atacante/anómala, azul = Service interno.",
        "- Cada relación resume bytes, flows, paquetes, ventanas, anomalías y comparación antes/durante.",
        f"- Modelo activo asociado a los scores: `{display(internal_maps.get('activeModelType'), display(global_summary.get('activeModelType'), 'unknown'))}`",
        f"- Empleados internos detectados: `{internal_maps.get('internalEmployeeDeviceCount', 0)}`",
        f"- Devices internos marcados en rojo: `{internal_maps.get('internalAttackerDeviceCount', 0)}`",
        f"- Sin nodos externos en mapas internos: `{display(internal_maps.get('noExternalDevicesInInternalMaps'))}`",
        "",
        markdown_table(
            internal_maps.get("maps", []),
            internal_map_columns,
            "No hay mapas internos disponibles. Ejecute Workflow 08 con `include_internal_communication_maps=true`.",
        ),
        "",
        markdown_visual_graph_figures({
            **data,
            "visualGraphs": [
                graph for graph in data.get("visualGraphs", [])
                if clean_text(graph.get("graphId")).startswith("viz_internal_")
            ],
        }),
        "",
        "## Mapa del escenario completo",
        "",
        "Los mapas internos estrictos no muestran necesariamente al atacante porque filtran IPs externas a la intranet. "
        "En FOX, `192.168.130.77` es `attacker_0` y pertenece a la zona `internet` del escenario de laboratorio.",
        "",
        "Esta sección usa una allowlist explícita de IPs conocidas del escenario, no las miles de IPs destino observadas. "
        "`KnownScenarioAsset` significa IP conocida del laboratorio, no activo interno de empresa. "
        "Las relaciones siguen siendo agregadas `Device -> Service` y no se visualiza el grafo bruto.",
        "",
        f"- IPs conocidas del escenario: `{scenario_maps.get('knownScenarioIpsCount', 0)}`",
        f"- Atacante: `{scenario_maps.get('attackerIp', '192.168.130.77')}`",
        f"- Atacante incluido en mapas scenario: `{display(scenario_maps.get('attackerIncludedInScenarioMaps'))}`",
        f"- Solo IPs de allowlist: `{display(scenario_maps.get('scenarioMapsOnlyKnownScenarioIps'))}`",
        f"- Sin masa de IPs externas: `{display(scenario_maps.get('scenarioMapsNoMassExternalIps'))}`",
        f"- Solo Device -> Service: `{display(scenario_maps.get('scenarioMapsDeviceToServiceOnly'))}`",
        "",
        "Colores: rojo = attacker, amarillo = intranet, morado = DMZ, naranja = firewall, gris azulado = internet conocido. "
        "Las relaciones rojas indican actividad atacante/maliciosa/anómala; las naranjas indican relaciones nuevas durante ataque.",
        "",
        markdown_table(
            scenario_maps.get("maps", []),
            scenario_map_columns,
            "No hay mapas scenario disponibles. Ejecute Workflow 08 con `include_scenario_communication_maps=true`.",
        ),
        "",
        "### Relaciones principales del atacante",
        markdown_table(
            scenario_maps.get("attackerTopRelationships", []),
            attacker_columns,
            "No se observaron relaciones del atacante en los mapas scenario.",
        ),
        "",
        markdown_visual_graph_figures({
            **data,
            "visualGraphs": [
                graph for graph in data.get("visualGraphs", [])
                if clean_text(graph.get("graphId")).startswith("viz_scenario_")
            ],
        }),
        "",
        "## Alcance de red",
        "",
        "NetFlow observa comunicaciones. Una IP externa observada no equivale a activo de la organización, "
        "y un `dstIp:dstPort/proto` observado no equivale automáticamente a servicio real. "
        "La clasificación se basa en `network_scope.yaml` y heurísticas genéricas; no participa en el entrenamiento.",
        "",
        f"- IPs observadas: `{global_summary['observedIps']}`",
        f"- Activos protegidos: `{network_scope.get('protectedEnterpriseAssets', 0)}`",
        f"- Activos conocidos del escenario: `{network_scope.get('knownScenarioAssets', 0)}`",
        f"- Endpoints externos observados: `{network_scope.get('externalObservedEndpoints', network_scope.get('externalEndpoints', 0))}`",
        f"- Endpoints especiales: `{network_scope.get('specialEndpoints', 0)}`",
        f"- Endpoints sin clasificar: `{network_scope.get('unknownObservedEndpoints', 0)}`",
        "",
        "## 2. Topología observada",
        "",
        f"- IPs observadas: `{global_summary['observedIps']}`",
        f"- Activos protegidos: `{network_scope.get('protectedEnterpriseAssets', 0)}`",
        f"- Activos conocidos del escenario: `{network_scope.get('knownScenarioAssets', 0)}`",
        f"- Endpoints externos observados: `{network_scope.get('externalObservedEndpoints', network_scope.get('externalEndpoints', 0))}`",
        f"- Endpoints especiales observados: `{network_scope.get('specialEndpoints', 0)}`",
        f"- Endpoints de servicio observados: `{global_summary['observedServiceEndpoints']}`",
        f"- Endpoints de servicio sobre activos empresariales: `{data.get('serviceScope', {}).get('enterpriseServiceEndpointsObserved', 0)}`",
        f"- Servicios candidatos: `{data.get('serviceScope', {}).get('candidateEnterpriseServices', 0)}`",
        f"- Puertos posiblemente escaneados: `{data.get('serviceScope', {}).get('scannedPortEndpoints', 0)}`",
        f"- Servicios externos observados: `{data.get('serviceScope', {}).get('externalServiceEndpoints', network_scope.get('externalServices', 0))}`",
        f"- Ventanas: `{global_summary['timeWindows']}`",
        "",
        "La clasificación de scope separa el universo observado del inventario analítico de la red. "
        "Las categorías proceden de configuración y metadatos del grafo; no se usan como features del modelo.",
        "",
        "### Segmentos o redes detectadas",
        markdown_table(topology["networks"], [("network", "network"), ("devices", "devices")], "No detectado en este dataset."),
        "",
        "### Roles detectados",
        markdown_table(topology["roles"], [("role", "role"), ("devices", "devices")], "No detectado en este dataset."),
        "",
        "### Activos de la red analizada",
        markdown_table(
            topology["protectedAssets"],
            [("ip", "ip"), ("role", "role"), ("network", "network"), ("assetScope", "assetScope"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
        ),
        "",
        "### Activos conocidos del escenario",
        markdown_table(
            topology["knownScenarioAssets"],
            [("ip", "ip"), ("role", "role"), ("network", "network"), ("assetScope", "assetScope"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
        ),
        "",
        "### Top activos protegidos/conocidos por relaciones observadas",
        markdown_table(
            topology["topDevices"],
            [("ip", "ip"), ("role", "role"), ("network", "network"), ("assetScope", "assetScope"), ("scope", "scope"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
        ),
        "",
        "### Servicios candidatos",
        markdown_table(
            topology["candidateEnterpriseServices"],
            [("serviceId", "serviceId"), ("serviceIp", "serviceIp"), ("port", "port"), ("proto", "proto"), ("serviceScope", "serviceScope"), ("serviceKind", "serviceKind"), ("observedWindows", "observedWindows"), ("uniqueSources", "uniqueSources"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
        ),
        "",
        "### Puertos observados por escaneo",
        markdown_table(
            topology["scannedPorts"],
            [("serviceIp", "serviceIp"), ("scannedPortEndpoints", "scannedPortEndpoints"), ("observedRelationships", "observedRelationships"), ("observedWindows", "observedWindows"), ("flows", "flows"), ("maxScore", "maxScore"), ("samplePorts", "samplePorts"), ("phases", "phases"), ("labels", "labels")],
        ),
        "",
        "### Endpoints externos observados",
        markdown_table(
            topology["externalEndpoints"],
            [("ip", "ip"), ("role", "role"), ("network", "network"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
            "No detectado en este dataset.",
        ),
        "",
        "### Servicios externos observados",
        markdown_table(
            topology["externalServices"],
            [("serviceId", "serviceId"), ("serviceIp", "serviceIp"), ("port", "port"), ("proto", "proto"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
            "No detectado en este dataset.",
        ),
        "",
        "### Entidades especiales observadas",
        markdown_table(
            topology["specialEndpoints"],
            [("ip", "ip"), ("role", "role"), ("network", "network"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships")],
            "No detectado en este dataset.",
        ),
        "",
        "### Servicios especiales observados",
        markdown_table(
            topology["specialServices"],
            [("serviceId", "serviceId"), ("serviceIp", "serviceIp"), ("port", "port"), ("proto", "proto"), ("networkZone", "networkZone"), ("observedRelationships", "observedRelationships")],
            "No detectado en este dataset.",
        ),
        "",
        "### Top puertos/protocolos",
        markdown_table(
            topology["topPortsProtocols"],
            [("port", "port"), ("proto", "proto"), ("observedRelationships", "observedRelationships"), ("anomalyCount", "anomalyCount"), ("maxScore", "maxScore")],
        ),
        "",
        "## 3. Resultados del modelo de anomalías",
        "",
        f"- Relaciones analizadas: `{anomaly_summary['scoredRelationships']}`",
        f"- Relaciones anómalas: `{anomaly_summary['anomalyRelationships']}`",
        f"- Tasa de anomalía: `{rounded(anomaly_summary['anomalyRate'] * 100, 4)}%`",
        f"- Threshold observado: `{display(anomaly_summary['anomalyThreshold'])}`",
        f"- Modelo activo en Neo4j: `{global_summary.get('activeModelType', model_comparison.get('activeModelType', 'unknown'))}`",
        "",
        "El score activo procede del modelo actualmente importado en Neo4j. "
        "El baseline conserva un autoencoder de aristas; `pyg_gnn_v1` introduce GraphSAGE con message passing; "
        "`pyg_gnn_v2` introduce message passing edge-aware con `edge_attr`.",
        "",
        "## Comparativa de modelos",
        "",
        markdown_table(model_rows, model_columns, "Comparativa no disponible."),
        "",
        model_comparison.get("interpretation", ""),
        "",
        "## Evolución de modelos",
        "",
        "- `edge_autoencoder_baseline_v1`: baseline de aristas, no GNN real.",
        "- `pyg_gnn_v1`: GNN real con PyTorch Geometric y GraphSAGE; usa `edge_index`, pero no `edge_attr` dentro de la convolución.",
        "- `pyg_gnn_v2`: GNN edge-aware; usa `edge_attr` durante message passing y message graph limpio de entrenamiento.",
        "",
        "Las etiquetas y fases se usan solo para evaluación y explicación.",
        "",
        "## 4. Anomalías principales",
        "",
        markdown_table(data["topAnomalies"], top_anomaly_columns),
        "",
        "## 5. IPs sospechosas",
        "",
        "Una IP sospechosa se prioriza por número de relaciones anómalas, score máximo y diversidad de servicios afectados. "
        "Si existe un rol explícito de atacante, se muestra solo como metadato explicativo.",
        "",
        markdown_table(data["suspiciousIps"], suspicious_columns),
        "",
        "## 6. Servicios afectados",
        "",
        markdown_table(data["affectedServices"], service_columns),
        "",
        "## 7. Secuencia temporal de actividad anómala",
        "",
        phase_note,
        "",
        "La secuencia representa una reconstrucción temporal aproximada basada en ventanas con anomalías detectadas. "
        "No implica causalidad fuerte.",
        "",
        markdown_table(data["attackTimeline"], timeline_columns),
        "",
        "## 8. Casos de anomalía",
        "",
        "Se listan nodos `AnomalyCase` si existen. Si no existen, se derivan casos directamente de relaciones anómalas.",
        "",
        markdown_table(data["anomalyCases"], case_columns),
        "",
        "## 9. Vistas gráficas disponibles",
        "",
        visual_section,
        "",
        "## Grafos visuales automáticos",
        "",
        markdown_visual_graph_figures(data),
        "",
        "## 10. Conclusiones automáticas",
        "",
    ]
    lines.extend(f"- {conclusion}" for conclusion in conclusions)
    lines.extend(
        [
            "",
            "## 11. Limitaciones",
            "",
            "- El baseline `edge_autoencoder_baseline` usa un autoencoder de aristas/features derivadas del grafo y no es una GNN real.",
            "- `pyg_gnn_v1` introduce una GNN real con PyTorch Geometric y message passing, pero su mejora no está garantizada y debe evaluarse experimentalmente.",
            "- Las etiquetas, fases y roles se usan solo para evaluación y explicación.",
            "- El scope de red separa activos propios, externos y especiales para interpretación; no participa en el entrenamiento.",
            "- La detección depende del umbral de anomalía.",
            "- La reconstrucción temporal es aproximada.",
            "- El informe se basa en los datos ya importados en Neo4j.",
            "",
        ]
    )
    return "\n".join(lines)
