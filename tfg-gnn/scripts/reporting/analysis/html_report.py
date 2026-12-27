"""Documento técnico en HTML."""

from __future__ import annotations

import html

from scripts.reporting.analysis.formatting import clean_text, display, rounded
from scripts.reporting.analysis.model_data import model_rows_from_comparison
from scripts.reporting.analysis.sections import (
    build_conclusions,
    html_general_figures,
    html_table,
    html_visual_graph_figures,
)


def build_html(data: dict) -> str:
    global_summary = data["globalSummary"]
    network_scope = data.get("networkScope", {})
    anomaly_summary = data["anomalySummary"]
    style = """
    body { font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 32px; color: #17202a; }
    h1, h2 { color: #102a43; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 18px 0; }
    .card { border: 1px solid #d9e2ec; border-radius: 8px; padding: 14px; background: #f8fbff; }
    .card strong { display: block; font-size: 0.82rem; color: #52606d; }
    .card span { font-size: 1.35rem; font-weight: 700; }
    .figure-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 18px; margin: 18px 0 28px; }
    .figure-card { border: 1px solid #d9e2ec; border-radius: 8px; padding: 14px; background: #ffffff; }
    .figure-card img { max-width: 100%; height: auto; border: 1px solid #edf2f7; border-radius: 6px; background: #fff; }
    table { border-collapse: collapse; width: 100%; margin: 14px 0 24px; font-size: 0.9rem; }
    th, td { border: 1px solid #d9e2ec; padding: 7px 9px; text-align: left; vertical-align: top; }
    th { background: #edf2f7; }
    .muted { color: #65758b; }
    pre { background: #102a43; color: #f0f4f8; padding: 12px; border-radius: 6px; overflow-x: auto; }
    nav a { margin-right: 12px; }
    """
    sections = [
        ("visual", "Resumen visual"),
        ("mapa-interno", "Mapa interno"),
        ("mapa-scenario", "Mapa scenario"),
        ("topologia", "Topología"),
        ("modelo", "Modelo"),
        ("anomalias", "Anomalías"),
        ("ips", "IPs sospechosas"),
        ("servicios", "Servicios"),
        ("timeline", "Timeline"),
        ("casos", "Casos"),
        ("vistas", "Vistas"),
        ("grafos-visual", "Grafos visuales"),
        ("limitaciones", "Limitaciones"),
    ]
    cards = [
        ("IPs observadas", global_summary["observedIps"]),
        ("Activos protegidos", network_scope.get("protectedEnterpriseAssets", 0)),
        ("Activos conocidos", network_scope.get("knownScenarioAssets", 0)),
        ("Endpoints externos", network_scope.get("externalObservedEndpoints", network_scope.get("externalEndpoints", 0))),
        ("Endpoints especiales", network_scope.get("specialEndpoints", 0)),
        ("Servicios observados", global_summary["observedServiceEndpoints"]),
        ("Servicios candidatos", data.get("serviceScope", {}).get("candidateEnterpriseServices", 0)),
        ("Puertos escaneados", data.get("serviceScope", {}).get("scannedPortEndpoints", 0)),
        ("Ventanas", global_summary["timeWindows"]),
        ("Relaciones scoreadas", global_summary["scoredRelationships"]),
        ("Relaciones anómalas", global_summary["anomalyRelationships"]),
        ("Ventanas anómalas", global_summary["anomalyWindows"]),
        ("Score máximo", display(global_summary["maxAnomalyScore"])),
        ("Score medio", display(global_summary["meanAnomalyScore"])),
    ]
    card_html = "".join(f"<div class=\"card\"><strong>{html.escape(k)}</strong><span>{html.escape(str(v))}</span></div>" for k, v in cards)
    nav = " ".join(f"<a href=\"#{anchor}\">{html.escape(title)}</a>" for anchor, title in sections)
    visual_queries = "\n\n".join(graph.get("query", "") for graph in data["visualGraphs"] if graph.get("query"))
    if not visual_queries:
        visual_queries = "No hay vistas Viz* disponibles. Ejecute Workflow 08 para generarlas."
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
    internal_maps = data.get("internalCommunicationMaps", {})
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
    internal_visual_graphs = [
        graph for graph in data.get("visualGraphs", [])
        if clean_text(graph.get("graphId")).startswith("viz_internal_")
    ]
    scenario_maps = data.get("scenarioCommunicationMaps", {})
    scenario_visual_graphs = [
        graph for graph in data.get("visualGraphs", [])
        if clean_text(graph.get("graphId")).startswith("viz_scenario_")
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

    return f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Informe automático de análisis de tráfico</title>
  <style>{style}</style>
</head>
<body>
  <h1>Informe automático de análisis de tráfico</h1>
  <p class="muted">Generado en {html.escape(data['generatedAt'])}. Este informe resume actividad anómala observada; no afirma causalidad fuerte.</p>
  <nav>{nav}</nav>
  <div class="grid">{card_html}</div>

  <h2 id="visual">Resumen visual</h2>
  <p class="muted">Figuras generadas automáticamente a partir de los datos agregados del grafo.</p>
  <p><a href="report_interactive.html">Abrir informe interactivo de grafos visuales</a></p>
  <div class="figure-grid">{html_general_figures(data)}</div>

  <h2 id="mapa-interno">Mapa de comunicaciones internas</h2>
  <p>Estos mapas son una capa visual agregada y separada del grafo operativo. Solo muestran relaciones bipartitas <code>Device interno -&gt; Service interno</code>, sin <code>TimeWindow</code>, <code>AttackPhase</code>, <code>NetworkZone</code>, IPs externas ni relaciones por ventana sin agregar.</p>
  <ul>
    <li>Modo empleados internos: roles <code>internal_employee_*</code>.</li>
    <li>Modo red interna completa: activos internos protegidos o conocidos del escenario.</li>
    <li>Periodos: antes del ataque, durante el ataque y dataset completo.</li>
    <li>Leyenda: amarillo = Device interno, rojo = Device interno con actividad atacante/anómala, azul = Service interno.</li>
    <li>Cada relación resume bytes, flows, paquetes, ventanas, anomalías y comparación antes/durante.</li>
  </ul>
  <p class="muted">Modelo activo: <strong>{html.escape(display(internal_maps.get('activeModelType'), display(global_summary.get('activeModelType'), 'unknown')))}</strong>. Empleados internos detectados: <strong>{html.escape(str(internal_maps.get('internalEmployeeDeviceCount', 0)))}</strong>. Devices internos rojos: <strong>{html.escape(str(internal_maps.get('internalAttackerDeviceCount', 0)))}</strong>. Sin externos: <strong>{html.escape(display(internal_maps.get('noExternalDevicesInInternalMaps')))}</strong>.</p>
  {html_table(internal_maps.get('maps', []), internal_map_columns)}
  <div class="figure-grid">{html_visual_graph_figures({**data, 'visualGraphs': internal_visual_graphs})}</div>

  <h2 id="mapa-scenario">Mapa del escenario completo</h2>
  <p>Los mapas internos estrictos no muestran necesariamente al atacante porque filtran IPs externas a la intranet. En FOX, <code>192.168.130.77</code> es <code>attacker_0</code> y pertenece a la zona internet del escenario de laboratorio.</p>
  <p>Estos mapas usan una allowlist explícita de IPs conocidas del escenario, no las miles de IPs destino observadas. <code>KnownScenarioAsset</code> significa IP conocida del laboratorio, no necesariamente activo interno empresarial.</p>
  <ul>
    <li>IPs conocidas del escenario: <strong>{html.escape(str(scenario_maps.get('knownScenarioIpsCount', 0)))}</strong>.</li>
    <li>Atacante: <strong>{html.escape(display(scenario_maps.get('attackerIp'), '192.168.130.77'))}</strong>.</li>
    <li>Atacante incluido: <strong>{html.escape(display(scenario_maps.get('attackerIncludedInScenarioMaps')))}</strong>.</li>
    <li>Solo allowlist: <strong>{html.escape(display(scenario_maps.get('scenarioMapsOnlyKnownScenarioIps')))}</strong>.</li>
    <li>Sin masa de IPs externas: <strong>{html.escape(display(scenario_maps.get('scenarioMapsNoMassExternalIps')))}</strong>.</li>
    <li>Solo Device -&gt; Service: <strong>{html.escape(display(scenario_maps.get('scenarioMapsDeviceToServiceOnly')))}</strong>.</li>
  </ul>
  <p class="muted">Colores: rojo = attacker, amarillo = intranet, morado = DMZ, naranja = firewall, gris azulado = internet conocido. Las relaciones rojas indican actividad atacante/maliciosa/anómala; las naranjas, relaciones nuevas durante ataque.</p>
  {html_table(scenario_maps.get('maps', []), scenario_map_columns)}
  <h3>Relaciones principales del atacante</h3>
  {html_table(scenario_maps.get('attackerTopRelationships', []), attacker_columns)}
  <div class="figure-grid">{html_visual_graph_figures({**data, 'visualGraphs': scenario_visual_graphs})}</div>

  <h2>Alcance de red</h2>
  <p class="muted">NetFlow observa comunicaciones: una IP externa observada no equivale a activo propio y un endpoint dstIp:dstPort/proto no equivale automáticamente a servicio real. La clasificación procede de network_scope.yaml y heurísticas genéricas; no es feature del modelo.</p>

  <h2 id="topologia">Topología observada</h2>
  <p class="muted">La clasificación de scope separa el universo observado del inventario analítico de la red. Estas categorías se usan para interpretación y presentación; no son features del modelo.</p>
  <h3>Segmentos/redes</h3>
  {html_table(data['topology']['networks'], [('network', 'network'), ('devices', 'devices')])}
  <h3>Roles</h3>
  {html_table(data['topology']['roles'], [('role', 'role'), ('devices', 'devices')])}
  <h3>Activos protegidos</h3>
  {html_table(data['topology']['protectedAssets'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('assetScope', 'assetScope'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Activos conocidos del escenario</h3>
  {html_table(data['topology']['knownScenarioAssets'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('assetScope', 'assetScope'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Top activos protegidos/conocidos</h3>
  {html_table(data['topology']['topDevices'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('assetScope', 'assetScope'), ('scope', 'scope'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Servicios candidatos</h3>
  {html_table(data['topology']['candidateEnterpriseServices'], [('serviceId', 'serviceId'), ('serviceIp', 'serviceIp'), ('port', 'port'), ('proto', 'proto'), ('serviceScope', 'serviceScope'), ('serviceKind', 'serviceKind'), ('observedWindows', 'observedWindows'), ('uniqueSources', 'uniqueSources'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Puertos observados por escaneo</h3>
  {html_table(data['topology']['scannedPorts'], [('serviceIp', 'serviceIp'), ('scannedPortEndpoints', 'scannedPortEndpoints'), ('observedRelationships', 'observedRelationships'), ('observedWindows', 'observedWindows'), ('flows', 'flows'), ('maxScore', 'maxScore'), ('samplePorts', 'samplePorts'), ('phases', 'phases'), ('labels', 'labels')])}
  <h3>Endpoints externos observados</h3>
  {html_table(data['topology']['externalEndpoints'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Servicios externos observados</h3>
  {html_table(data['topology']['externalServices'], [('serviceId', 'serviceId'), ('serviceIp', 'serviceIp'), ('port', 'port'), ('proto', 'proto'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore')])}
  <h3>Entidades especiales observadas</h3>
  {html_table(data['topology']['specialEndpoints'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships')])}
  <h3>Servicios especiales observados</h3>
  {html_table(data['topology']['specialServices'], [('serviceId', 'serviceId'), ('serviceIp', 'serviceIp'), ('port', 'port'), ('proto', 'proto'), ('networkZone', 'networkZone'), ('observedRelationships', 'observedRelationships')])}

  <h2 id="modelo">Resultados del modelo de anomalías</h2>
  <p>Relaciones analizadas: <strong>{global_summary['scoredRelationships']}</strong>. Relaciones anómalas: <strong>{global_summary['anomalyRelationships']}</strong>. Tasa: <strong>{rounded(anomaly_summary['anomalyRate'] * 100, 4)}%</strong>. Threshold observado: <strong>{html.escape(display(anomaly_summary['anomalyThreshold']))}</strong>. Modelo activo: <strong>{html.escape(global_summary.get('activeModelType', model_comparison.get('activeModelType', 'unknown')))}</strong>.</p>
  <p>El score activo procede del modelo actualmente importado en Neo4j. El baseline conserva un autoencoder de aristas; <code>pyg_gnn_v1</code> introduce GraphSAGE con message passing; <code>pyg_gnn_v2</code> usa <code>edge_attr</code> durante message passing.</p>

  <h2>Comparativa de modelos</h2>
  {html_table(model_rows, model_columns)}
  <p class="muted">{html.escape(model_comparison.get('interpretation', 'Comparativa no disponible.'))}</p>
  <h2>Evolución de modelos</h2>
  <p class="muted"><code>edge_autoencoder_baseline_v1</code> no es una GNN real. <code>pyg_gnn_v1</code> usa PyTorch Geometric y GraphSAGE con <code>edge_index</code>. <code>pyg_gnn_v2</code> añade propagación edge-aware con <code>edge_attr</code>. Las etiquetas y fases se usan solo para evaluación y explicación.</p>

  <h2 id="anomalias">Anomalías principales</h2>
  {html_table(data['topAnomalies'], [('srcIp', 'srcIp'), ('srcContextRole', 'srcContextRole'), ('srcContextNetwork', 'srcContextNetwork'), ('srcScope', 'srcScope'), ('srcAssetScope', 'srcAssetScope'), ('sourceNetworkZone', 'sourceNetworkZone'), ('serviceId', 'serviceId'), ('port', 'port'), ('proto', 'proto'), ('serviceScope', 'serviceScope'), ('serviceKind', 'serviceKind'), ('windowId', 'windowId'), ('phase', 'phase'), ('label', 'label'), ('score', 'score'), ('flows', 'flows'), ('bytes', 'bytes')])}

  <h2 id="ips">IPs sospechosas</h2>
  <p>Una IP sospechosa se prioriza por relaciones anómalas, score máximo y diversidad de servicios afectados. Los roles, si existen, son metadatos explicativos.</p>
  {html_table(data['suspiciousIps'], [('ip', 'ip'), ('role', 'role'), ('network', 'network'), ('scope', 'scope'), ('assetScope', 'assetScope'), ('networkZone', 'networkZone'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore'), ('uniqueServices', 'uniqueServices'), ('phases', 'phases'), ('labels', 'labels')])}

  <h2 id="servicios">Servicios afectados</h2>
  {html_table(data['affectedServices'], [('serviceId', 'serviceId'), ('serviceIp', 'serviceIp'), ('port', 'port'), ('proto', 'proto'), ('serviceScope', 'serviceScope'), ('serviceKind', 'serviceKind'), ('networkZone', 'networkZone'), ('anomalyCount', 'anomalyCount'), ('uniqueSources', 'uniqueSources'), ('maxScore', 'maxScore'), ('phases', 'phases'), ('labels', 'labels')])}

  <h2 id="timeline">Secuencia temporal de actividad anómala</h2>
  <p>La secuencia representa una reconstrucción temporal aproximada basada en ventanas con anomalías detectadas. No implica causalidad fuerte.</p>
  {html_table(data['attackTimeline'], [('windowId', 'windowId'), ('start', 'start'), ('end', 'end'), ('phase', 'phase'), ('anomalyCount', 'anomalyCount'), ('maxScore', 'maxScore'), ('meanScore', 'meanScore'), ('topSourceIps', 'topSourceIps'), ('topServices', 'topServices'), ('topLabels', 'topLabels')])}

  <h2 id="casos">Casos de anomalía</h2>
  {html_table(data['anomalyCases'], [('caseId', 'caseId'), ('title', 'title'), ('severity', 'severity'), ('srcIp', 'srcIp'), ('serviceId', 'serviceId'), ('windowId', 'windowId'), ('phase', 'phase'), ('label', 'label'), ('anomalyScore', 'anomalyScore')])}

  <h2 id="vistas">Vistas gráficas disponibles</h2>
  {html_table(data['visualGraphs'], [('graphId', 'graphId'), ('title', 'title'), ('description', 'description'), ('mode', 'mode'), ('period', 'period'), ('nodes', 'nodes'), ('relationships', 'relationships'), ('query', 'query')])}

  <h2 id="grafos-visual">Grafos visuales automáticos</h2>
  <p class="muted">SVGs generados desde la capa Viz* de Neo4j. Neo4j Browser queda como exploración interactiva opcional.</p>
  <div class="figure-grid">{html_visual_graph_figures(data)}</div>
  <h3>Queries Neo4j Browser de respaldo</h3>
  <pre>{html.escape(visual_queries)}</pre>

  <h2>Conclusiones automáticas</h2>
  <ul>{''.join(f'<li>{html.escape(item)}</li>' for item in build_conclusions(data))}</ul>

  <h2 id="limitaciones">Limitaciones</h2>
  <ul>
    <li>El baseline <code>edge_autoencoder_baseline</code> usa un autoencoder de aristas/features derivadas del grafo y no es una GNN real.</li>
    <li><code>pyg_gnn_v1</code> introduce una GNN real con PyTorch Geometric y message passing, pero su mejora no está garantizada y debe evaluarse experimentalmente.</li>
    <li>Las etiquetas, fases y roles se usan solo para evaluación y explicación.</li>
    <li>El scope de red separa activos propios, externos y especiales para interpretación; no participa en el entrenamiento.</li>
    <li>La detección depende del umbral de anomalía.</li>
    <li>La reconstrucción temporal es aproximada.</li>
    <li>El informe se basa en los datos ya importados en Neo4j.</li>
  </ul>
</body>
</html>
"""
