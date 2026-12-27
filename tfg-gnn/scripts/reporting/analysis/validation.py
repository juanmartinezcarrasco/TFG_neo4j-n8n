"""Verificación de artefactos generados y resumen de ejecución."""

from __future__ import annotations

from pathlib import Path

from scripts.reporting.analysis.formatting import as_int, clean_text
from scripts.reporting.analysis.settings import (
    DATA_JSON,
    OUTPUT_DIR,
    REPORT_EXECUTIVE_HTML,
    REPORT_HTML,
    REPORT_INTERACTIVE_HTML,
    REPORT_MD,
    SUMMARY_JSON,
    VALIDATION,
)


def file_contains(path: Path, patterns: list[str]) -> bool:
    if not path.exists():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore")
    return all(pattern in text for pattern in patterns)


def validate_report_outputs(
    data: dict, include_html: bool, include_markdown: bool, *, include_interactive: bool = True,
) -> dict:
    required = [DATA_JSON, SUMMARY_JSON]
    if include_html:
        required.append(REPORT_HTML)
        required.append(REPORT_EXECUTIVE_HTML)
    if include_markdown:
        required.append(REPORT_MD)
    missing = [str(path) for path in required if not path.exists() or path.stat().st_size <= 0]
    if missing:
        raise RuntimeError(f"Faltan artefactos del informe o estan vacios: {missing}")

    figure_summary = data.get("figureSummary", {})
    figures_generated = as_int(figure_summary.get("figuresGenerated"))
    html_embeds = True
    markdown_links = True
    if figures_generated > 0:
        if include_html:
            html_embeds = file_contains(REPORT_HTML, ["figures/"])
        if include_markdown:
            markdown_links = file_contains(REPORT_MD, ["figures/"])
        if not html_embeds:
            raise RuntimeError("report.html no referencia ni incrusta figuras generadas.")
        if not markdown_links:
            raise RuntimeError("report.md no enlaza figuras generadas.")

    visual_graphs = data.get("visualGraphs", [])
    visual_count = len(visual_graphs)
    visual_figures = as_int(figure_summary.get("visualGraphFiguresGenerated"))
    interactive_summary = data.get("interactiveSummary", {})
    if visual_count > 0:
        if visual_figures <= 0:
            raise RuntimeError("Hay VizGraph disponibles pero no se generaron SVGs visuales.")
        if include_interactive and not interactive_summary.get("interactiveReportGenerated"):
            raise RuntimeError("Hay VizGraph disponibles pero no se genero report_interactive.html.")
        if include_interactive and as_int(interactive_summary.get("interactiveGraphsGenerated")) <= 0:
            raise RuntimeError("Hay VizGraph disponibles pero no se generaron JSONs interactivos.")
        for graph in visual_graphs:
            if not graph.get("svgExists"):
                raise RuntimeError(f"No se genero SVG para VizGraph {graph.get('graphId')}.")
            if include_interactive and not graph.get("interactiveJsonExists"):
                raise RuntimeError(f"No se genero JSON interactivo para VizGraph {graph.get('graphId')}.")
            if include_html and not file_contains(REPORT_HTML, [clean_text(graph.get("graphId"))]):
                raise RuntimeError(f"report.html no contiene el graphId {graph.get('graphId')}.")
            if include_markdown and not file_contains(REPORT_MD, [clean_text(graph.get("relativeSvgPath"))]):
                raise RuntimeError(f"report.md no enlaza {graph.get('relativeSvgPath')}.")
        if include_interactive and not file_contains(REPORT_INTERACTIVE_HTML, ["graph-selector", "zoom", "pan", "properties"]):
            raise RuntimeError("report_interactive.html no contiene controles interactivos esperados.")
    internal_maps = data.get("internalCommunicationMaps", {})
    if as_int(internal_maps.get("internalCommunicationMapsGenerated")) > 0:
        if as_int(figure_summary.get("internalCommunicationMapFiguresGenerated")) <= 0:
            raise RuntimeError("Hay mapas internos VizGraph pero no se generaron SVGs de comunicaciones internas.")
        if include_interactive and as_int(interactive_summary.get("internalCommunicationInteractiveGraphsGenerated")) <= 0:
            raise RuntimeError("Hay mapas internos VizGraph pero no se generaron JSONs interactivos internos.")
        if include_html and not file_contains(REPORT_HTML, ["Mapa de comunicaciones internas", "viz_internal_"]):
            raise RuntimeError("report.html no contiene la seccion de mapas internos.")
        if include_markdown and not file_contains(REPORT_MD, ["Mapa de comunicaciones internas", "internal_"]):
            raise RuntimeError("report.md no contiene enlaces a mapas internos.")
    scenario_maps = data.get("scenarioCommunicationMaps", {})
    if as_int(scenario_maps.get("scenarioCommunicationMapsGenerated")) > 0:
        if as_int(figure_summary.get("scenarioCommunicationMapFiguresGenerated")) <= 0:
            raise RuntimeError("Hay mapas scenario VizGraph pero no se generaron SVGs de escenario.")
        if include_interactive and as_int(interactive_summary.get("scenarioCommunicationInteractiveGraphsGenerated")) <= 0:
            raise RuntimeError("Hay mapas scenario VizGraph pero no se generaron JSONs interactivos de escenario.")
        if include_html and not file_contains(REPORT_HTML, ["Mapa del escenario completo", "viz_scenario_"]):
            raise RuntimeError("report.html no contiene la seccion de mapas scenario.")
        if include_markdown and not file_contains(REPORT_MD, ["Mapa del escenario completo", "scenario_"]):
            raise RuntimeError("report.md no contiene enlaces a mapas scenario.")
    if data.get("modelComparison", {}).get("available"):
        if include_html and not file_contains(REPORT_HTML, ["Comparativa de modelos", "pyg_gnn_v1", "pyg_gnn_v2", "edge_attr"]):
            raise RuntimeError("report.html no contiene la comparativa baseline/v1/v2.")
        if include_markdown and not file_contains(REPORT_MD, ["Comparativa de modelos", "pyg_gnn_v1", "pyg_gnn_v2", "edge_attr"]):
            raise RuntimeError("report.md no contiene la comparativa baseline/v1/v2.")
        if include_interactive and not file_contains(REPORT_INTERACTIVE_HTML, ["Comparativa de modelos", "pyg_gnn_v2", "edge_attr"]):
            raise RuntimeError("report_interactive.html no contiene la comparativa baseline/v1/v2.")
    if include_html:
        confirmed = data.get("confirmedCommunicationsReport", {})
        required_sections = ["Informe de comunicaciones reales", "bytes &gt; 0"]
        if confirmed.get("available"):
            required_sections += [
                "inf-selector", "subnet-filter", "inf-only-anom",
                "Comunicaciones reales entre subredes conocidas",
                "Relaciones marcadas como anómalas por GNN v2",
            ]
            if confirmed.get("timeline"):
                required_sections.append("flujos en relaciones marcadas como anómalas")
        else:
            required_sections.append("No hay comunicaciones")
        if not file_contains(REPORT_EXECUTIVE_HTML, required_sections):
            raise RuntimeError("El informe ejecutivo no contiene las secciones esperadas para estos datos.")
    return {
        "htmlEmbedsFigures": html_embeds,
        "markdownLinksFigures": markdown_links,
    }


def build_summary(data: dict, tables_generated: int, validation_flags: dict, elapsed: float) -> dict:
    global_summary = data["globalSummary"]
    figure_summary = data.get("figureSummary", {})
    interactive_summary = data.get("interactiveSummary", {})
    model_comparison = data.get("modelComparison", {})
    internal_maps = data.get("internalCommunicationMaps", {})
    scenario_maps = data.get("scenarioCommunicationMaps", {})
    return {
        "status": "ok",
        "generatedAt": data["generatedAt"],
        "outputDir": str(OUTPUT_DIR),
        "reportMarkdown": str(REPORT_MD),
        "reportHtml": str(REPORT_HTML),
        "informeHtml": str(REPORT_EXECUTIVE_HTML),
        "informeHtmlGenerated": REPORT_EXECUTIVE_HTML.exists() and REPORT_EXECUTIVE_HTML.stat().st_size > 0,
        "informeInteractiveViewer": file_contains(REPORT_EXECUTIVE_HTML, ["inf-selector", "subnet-filter", "inf-only-anom"]),
        "informeNeo4jLiveQueryPanel": False,
        "timelineUsesAnomalyFlows": file_contains(REPORT_EXECUTIVE_HTML, ["flujos en relaciones marcadas como anómalas"]),
        "datasetAuthorLabelsHiddenInInforme": file_contains(REPORT_EXECUTIVE_HTML, ["roles y redes proceden solo de", "entorno_empresa.yaml"]),
        "reportInteractiveHtml": interactive_summary.get("reportInteractiveHtml", str(REPORT_INTERACTIVE_HTML)),
        "summaryJson": str(SUMMARY_JSON),
        "dataJson": str(DATA_JSON),
        "tablesGenerated": tables_generated,
        "figuresGenerated": figure_summary.get("figuresGenerated", 0),
        "generalFiguresGenerated": figure_summary.get("generalFiguresGenerated", 0),
        "visualGraphFiguresGenerated": figure_summary.get("visualGraphFiguresGenerated", 0),
        "internalCommunicationMapFiguresGenerated": figure_summary.get("internalCommunicationMapFiguresGenerated", 0),
        "scenarioCommunicationMapFiguresGenerated": figure_summary.get("scenarioCommunicationMapFiguresGenerated", 0),
        "htmlEmbedsFigures": validation_flags.get("htmlEmbedsFigures", False),
        "markdownLinksFigures": validation_flags.get("markdownLinksFigures", False),
        "figurePaths": figure_summary.get("figurePaths", []),
        "visualGraphFigurePaths": figure_summary.get("visualGraphFigurePaths", []),
        "internalCommunicationMapFigurePaths": figure_summary.get("internalCommunicationMapFigurePaths", []),
        "scenarioCommunicationMapFigurePaths": figure_summary.get("scenarioCommunicationMapFigurePaths", []),
        "interactiveGraphsGenerated": interactive_summary.get("interactiveGraphsGenerated", 0),
        "internalCommunicationInteractiveGraphsGenerated": interactive_summary.get("internalCommunicationInteractiveGraphsGenerated", 0),
        "scenarioCommunicationInteractiveGraphsGenerated": interactive_summary.get("scenarioCommunicationInteractiveGraphsGenerated", 0),
        "interactiveGraphPaths": interactive_summary.get("interactiveGraphPaths", []),
        "interactiveReportGenerated": interactive_summary.get("interactiveReportGenerated", False),
        "internalCommunicationMapsGenerated": internal_maps.get("internalCommunicationMapsGenerated", 0),
        "internalEmployeeDeviceCount": internal_maps.get("internalEmployeeDeviceCount", 0),
        "internalAttackerDeviceCount": internal_maps.get("internalAttackerDeviceCount", 0),
        "noExternalDevicesInInternalMaps": internal_maps.get("noExternalDevicesInInternalMaps"),
        "noExternalServicesInInternalMaps": internal_maps.get("noExternalServicesInInternalMaps"),
        "onlyDeviceToServiceRelationships": internal_maps.get("onlyDeviceToServiceRelationships"),
        "scenarioCommunicationMapsGenerated": scenario_maps.get("scenarioCommunicationMapsGenerated", 0),
        "knownScenarioIpsCount": scenario_maps.get("knownScenarioIpsCount", 0),
        "attackerIp": scenario_maps.get("attackerIp"),
        "attackerIncludedInScenarioMaps": scenario_maps.get("attackerIncludedInScenarioMaps"),
        "scenarioMapsOnlyKnownScenarioIps": scenario_maps.get("scenarioMapsOnlyKnownScenarioIps"),
        "scenarioMapsNoMassExternalIps": scenario_maps.get("scenarioMapsNoMassExternalIps"),
        "scenarioMapsDeviceToServiceOnly": scenario_maps.get("scenarioMapsDeviceToServiceOnly"),
        "bestScenarioAttackMap": "viz_scenario_attacker_during_attack" if scenario_maps.get("attackerIncludedInScenarioMaps") else "",
        "scenarioAttackerTopRelationships": scenario_maps.get("attackerTopRelationships", []),
        "confirmedCommunicationEdges": data.get("confirmedCommunicationsReport", {}).get("confirmedEdgesCandidateCount", 0),
        "confirmedCommunicationSourceIps": len(data.get("confirmedCommunicationsReport", {}).get("sourceIps", [])),
        "confirmedCommunicationGraphs": len(data.get("confirmedCommunicationsReport", {}).get("graphs", [])),
        "confirmedCommunicationAnomalyEdges": len(data.get("confirmedCommunicationsReport", {}).get("pygV2AnomalyEdgesTable", [])),
        "confirmedCommunicationSubnetGroups": data.get("confirmedCommunicationsReport", {}).get("subnetGroups", []),
        "observedIps": global_summary["observedIps"],
        "enterpriseAssets": global_summary["enterpriseAssets"],
        "protectedEnterpriseAssets": global_summary["protectedEnterpriseAssets"],
        "knownScenarioAssets": global_summary["knownScenarioAssets"],
        "externalEndpoints": global_summary["externalEndpoints"],
        "externalObservedEndpoints": global_summary["externalObservedEndpoints"],
        "specialEndpoints": global_summary["specialEndpoints"],
        "unknownObservedEndpoints": global_summary["unknownObservedEndpoints"],
        "privateObserved": global_summary["privateObserved"],
        "unknownObserved": global_summary["unknownObserved"],
        "observedServiceEndpoints": global_summary["observedServiceEndpoints"],
        "enterpriseServices": global_summary["enterpriseServices"],
        "enterpriseServiceEndpointsObserved": global_summary["enterpriseServiceEndpointsObserved"],
        "candidateEnterpriseServices": global_summary["candidateEnterpriseServices"],
        "scannedPortEndpoints": global_summary["scannedPortEndpoints"],
        "externalServiceEndpoints": global_summary["externalServiceEndpoints"],
        "externalServices": global_summary["externalServices"],
        "specialServiceEndpoints": global_summary["specialServiceEndpoints"],
        "specialServices": global_summary["specialServices"],
        "unknownServiceEndpoints": global_summary["unknownServiceEndpoints"],
        "unknownServices": global_summary["unknownServices"],
        "activeModelType": global_summary.get("activeModelType", model_comparison.get("activeModelType")),
        "baselineScoredRelationships": global_summary.get("baselineScoredRelationships"),
        "pygScoredRelationships": global_summary.get("pygScoredRelationships"),
        "pygV1ScoredRelationships": global_summary.get("pygV1ScoredRelationships"),
        "pygV2ScoredRelationships": global_summary.get("pygV2ScoredRelationships"),
        "baselineMetrics": model_comparison.get("baselineMetrics"),
        "pygGnnMetrics": model_comparison.get("pygGnnMetrics"),
        "pygGnnV1Metrics": model_comparison.get("pygGnnV1Metrics"),
        "pygGnnV2Metrics": model_comparison.get("pygGnnV2Metrics"),
        "modelComparisonAvailable": model_comparison.get("available", False),
        "bestModelByF1": model_comparison.get("bestModelByF1"),
        "bestModelByRecall": model_comparison.get("bestModelByRecall"),
        "bestModelByPrecision": model_comparison.get("bestModelByPrecision"),
        "usesPytorchGeometric": model_comparison.get("usesPytorchGeometric", False),
        "usesMessagePassing": model_comparison.get("usesMessagePassing", False),
        "usesEdgeAttrInMessagePassing": model_comparison.get("usesEdgeAttrInMessagePassing", False),
        "scoredRelationships": global_summary["scoredRelationships"],
        "anomalyRelationships": global_summary["anomalyRelationships"],
        "anomalyWindows": global_summary["anomalyWindows"],
        "suspiciousIps": len(data["suspiciousIps"]),
        "affectedServices": len(data["affectedServices"]),
        "visualGraphs": len(data["visualGraphs"]),
        "elapsedSeconds": round(elapsed, 3),
        "validation": VALIDATION,
    }
