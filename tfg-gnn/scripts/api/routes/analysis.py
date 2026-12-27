"""Vistas del grafo e informes de análisis."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from scripts.api.paths import ANALYSIS_REPORT_SUMMARY, GRAPH_VIEWS_SUMMARY, ROOT
from scripts.api.runtime import read_json_if_exists, run_python_script
from scripts.api.schemas import ExportGraphViewsRequest, GenerateAnalysisReportRequest


router = APIRouter()


@router.post("/analysis/export-graph-views")
def export_graph_views(request: ExportGraphViewsRequest):
    """
    Ejecuta scripts/legacy/analysis/export_graph_views.py.

    Este endpoint lo usara el Workflow 08 para generar artefactos JSON
    de explicabilidad grafica a partir de los scores GNN ya importados
    en Neo4j. No reentrena el modelo ni resetea Neo4j.
    """
    script_path = ROOT / "scripts" / "legacy" / "analysis" / "export_graph_views.py"
    if not script_path.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "export_graph_views",
                "message": f"No existe el script: {script_path}",
            },
        )

    extra_args = [
        "--top-n",
        str(request.top_n),
        "--suspicious-ip-limit",
        str(request.suspicious_ip_limit),
        "--affected-services-limit",
        str(request.affected_services_limit),
    ]
    if request.write_neo4j_cases:
        extra_args.append("--write-neo4j-cases")
    if request.write_visual_graphs:
        extra_args.append("--write-visual-graphs")
    else:
        extra_args.append("--skip-visual-graphs")
    if request.include_internal_communication_maps:
        extra_args.append("--include-internal-communication-maps")
    else:
        extra_args.append("--skip-internal-communication-maps")
    extra_args.extend(
        [
            "--internal-map-max-edges",
            str(request.internal_map_max_edges),
            "--internal-map-top-services-per-device",
            str(request.internal_map_top_services_per_device),
            "--internal-map-min-total-bytes",
            str(request.internal_map_min_total_bytes),
        ]
    )
    if request.include_scenario_communication_maps:
        extra_args.append("--include-scenario-communication-maps")
    else:
        extra_args.append("--skip-scenario-communication-maps")
    extra_args.extend(["--scenario-map-max-edges", str(request.scenario_map_max_edges)])
    if request.scenario_map_include_zero_byte_scans:
        extra_args.append("--scenario-map-include-zero-byte-scans")
    else:
        extra_args.append("--skip-scenario-map-zero-byte-scans")
    if request.scenario_map_include_attacker:
        extra_args.append("--scenario-map-include-attacker")
    else:
        extra_args.append("--skip-scenario-map-attacker")

    cmd, result = run_python_script(
        "scripts/legacy/analysis/export_graph_views.py",
        extra_args=extra_args,
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "export_graph_views",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(GRAPH_VIEWS_SUMMARY)
    if summary is None:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "export_graph_views",
                "message": f"No se encontro el summary: {GRAPH_VIEWS_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": summary.get("status"),
        "step": "export_graph_views",
        "message": "Workflow 08 completado correctamente. Vistas gráficas de anomalías generadas.",
        "outputDir": summary.get("outputDir"),
        "summaryJson": str(GRAPH_VIEWS_SUMMARY),
        "generatedFiles": summary.get("outputFiles", {}),
        "totalObservedRelationships": summary.get("totalObservedRelationships"),
        "scoredRelationships": summary.get("scoredRelationships"),
        "anomalyRelationships": summary.get("anomalyRelationships"),
        "activeModelType": summary.get("activeModelType"),
        "activeModelTypes": summary.get("activeModelTypes"),
        "baselineScoredRelationships": summary.get("baselineScoredRelationships"),
        "pygScoredRelationships": summary.get("pygScoredRelationships"),
        "pygV1ScoredRelationships": summary.get("pygV1ScoredRelationships"),
        "pygV2ScoredRelationships": summary.get("pygV2ScoredRelationships"),
        "anomalyCases": summary.get("anomalyCases"),
        "topAnomalySubgraphs": summary.get("topAnomalySubgraphs"),
        "suspiciousIpProfiles": summary.get("suspiciousIpProfiles"),
        "affectedServices": summary.get("affectedServices"),
        "neo4jCases": summary.get("neo4jCases"),
        "visualGraphsGenerated": summary.get("visualGraphsGenerated"),
        "visualGraphs": summary.get("visualGraphs"),
        "visualGraphsValidation": summary.get("visualGraphsValidation"),
        "visualQueriesCypher": summary.get("visualQueriesCypher"),
        "internalCommunicationMapsGenerated": summary.get("internalCommunicationMapsGenerated"),
        "internalCommunicationMapsSummary": summary.get("internalCommunicationMapsSummary"),
        "internalCommunicationMaps": summary.get("internalCommunicationMaps"),
        "internalEmployeeDeviceCount": summary.get("internalEmployeeDeviceCount"),
        "internalAttackerDeviceCount": summary.get("internalAttackerDeviceCount"),
        "noExternalDevicesInInternalMaps": summary.get("noExternalDevicesInInternalMaps"),
        "noExternalServicesInInternalMaps": summary.get("noExternalServicesInInternalMaps"),
        "onlyDeviceToServiceRelationships": summary.get("onlyDeviceToServiceRelationships"),
        "scenarioCommunicationMapsGenerated": summary.get("scenarioCommunicationMapsGenerated"),
        "scenarioCommunicationMapsSummary": summary.get("scenarioCommunicationMapsSummary"),
        "scenarioCommunicationMaps": summary.get("scenarioCommunicationMaps"),
        "knownScenarioIpsCount": summary.get("knownScenarioIpsCount"),
        "attackerIp": summary.get("attackerIp"),
        "attackerIncludedInScenarioMaps": summary.get("attackerIncludedInScenarioMaps"),
        "scenarioMapsOnlyKnownScenarioIps": summary.get("scenarioMapsOnlyKnownScenarioIps"),
        "scenarioMapsNoMassExternalIps": summary.get("scenarioMapsNoMassExternalIps"),
        "scenarioMapsDeviceToServiceOnly": summary.get("scenarioMapsDeviceToServiceOnly"),
        "scenarioAttackerTopRelationships": summary.get("scenarioAttackerTopRelationships"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/reports/generate-analysis-report")
def generate_analysis_report(request: GenerateAnalysisReportRequest):
    """
    Ejecuta scripts/reporting/generate_analysis_report.py.

    Este endpoint lo usara el Workflow 09 para generar un informe
    automatico y reutilizable a partir del grafo cargado en Neo4j.
    No reentrena el modelo, no preprocesa CSVs y no resetea Neo4j.
    """
    script_path = ROOT / "scripts" / "reporting" / "generate_analysis_report.py"
    if not script_path.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "generate_analysis_report",
                "message": f"No existe el script: {script_path}",
            },
        )

    extra_args = ["--top-n", str(request.top_n)]
    if not request.include_html:
        extra_args.append("--skip-html")
    if not request.include_markdown:
        extra_args.append("--skip-markdown")
    if not request.include_tables:
        extra_args.append("--skip-tables")
    if not request.include_visual_graphs:
        extra_args.append("--skip-visual-graphs")
    if request.include_internal_communication_maps:
        extra_args.append("--include-internal-communication-maps")
    else:
        extra_args.append("--skip-internal-communication-maps")
    if request.include_scenario_communication_maps:
        extra_args.append("--include-scenario-communication-maps")
    else:
        extra_args.append("--skip-scenario-communication-maps")

    cmd, result = run_python_script(
        "scripts/reporting/generate_analysis_report.py",
        extra_args=extra_args,
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "generate_analysis_report",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(ANALYSIS_REPORT_SUMMARY)
    if summary is None:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "generate_analysis_report",
                "message": f"No se encontro el summary: {ANALYSIS_REPORT_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": summary.get("status"),
        "step": "generate_analysis_report",
        "message": "Workflow 09 completado correctamente. Informe automático de análisis generado.",
        "outputDir": summary.get("outputDir"),
        "reportMarkdown": summary.get("reportMarkdown"),
        "reportHtml": summary.get("reportHtml"),
        "informeHtml": summary.get("informeHtml"),
        "informeHtmlGenerated": summary.get("informeHtmlGenerated"),
        "informeInteractiveViewer": summary.get("informeInteractiveViewer"),
        "informeNeo4jLiveQueryPanel": summary.get("informeNeo4jLiveQueryPanel"),
        "timelineUsesAnomalyFlows": summary.get("timelineUsesAnomalyFlows"),
        "datasetAuthorLabelsHiddenInInforme": summary.get("datasetAuthorLabelsHiddenInInforme"),
        "reportInteractiveHtml": summary.get("reportInteractiveHtml"),
        "summaryJson": str(ANALYSIS_REPORT_SUMMARY),
        "dataJson": summary.get("dataJson"),
        "tablesGenerated": summary.get("tablesGenerated"),
        "figuresGenerated": summary.get("figuresGenerated"),
        "generalFiguresGenerated": summary.get("generalFiguresGenerated"),
        "visualGraphFiguresGenerated": summary.get("visualGraphFiguresGenerated"),
        "internalCommunicationMapFiguresGenerated": summary.get("internalCommunicationMapFiguresGenerated"),
        "scenarioCommunicationMapFiguresGenerated": summary.get("scenarioCommunicationMapFiguresGenerated"),
        "htmlEmbedsFigures": summary.get("htmlEmbedsFigures"),
        "markdownLinksFigures": summary.get("markdownLinksFigures"),
        "figurePaths": summary.get("figurePaths"),
        "visualGraphFigurePaths": summary.get("visualGraphFigurePaths"),
        "internalCommunicationMapFigurePaths": summary.get("internalCommunicationMapFigurePaths"),
        "scenarioCommunicationMapFigurePaths": summary.get("scenarioCommunicationMapFigurePaths"),
        "interactiveGraphsGenerated": summary.get("interactiveGraphsGenerated"),
        "internalCommunicationInteractiveGraphsGenerated": summary.get("internalCommunicationInteractiveGraphsGenerated"),
        "scenarioCommunicationInteractiveGraphsGenerated": summary.get("scenarioCommunicationInteractiveGraphsGenerated"),
        "interactiveGraphPaths": summary.get("interactiveGraphPaths"),
        "interactiveReportGenerated": summary.get("interactiveReportGenerated"),
        "internalCommunicationMapsGenerated": summary.get("internalCommunicationMapsGenerated"),
        "internalEmployeeDeviceCount": summary.get("internalEmployeeDeviceCount"),
        "internalAttackerDeviceCount": summary.get("internalAttackerDeviceCount"),
        "noExternalDevicesInInternalMaps": summary.get("noExternalDevicesInInternalMaps"),
        "noExternalServicesInInternalMaps": summary.get("noExternalServicesInInternalMaps"),
        "onlyDeviceToServiceRelationships": summary.get("onlyDeviceToServiceRelationships"),
        "scenarioCommunicationMapsGenerated": summary.get("scenarioCommunicationMapsGenerated"),
        "knownScenarioIpsCount": summary.get("knownScenarioIpsCount"),
        "attackerIp": summary.get("attackerIp"),
        "attackerIncludedInScenarioMaps": summary.get("attackerIncludedInScenarioMaps"),
        "scenarioMapsOnlyKnownScenarioIps": summary.get("scenarioMapsOnlyKnownScenarioIps"),
        "scenarioMapsNoMassExternalIps": summary.get("scenarioMapsNoMassExternalIps"),
        "scenarioMapsDeviceToServiceOnly": summary.get("scenarioMapsDeviceToServiceOnly"),
        "bestScenarioAttackMap": summary.get("bestScenarioAttackMap"),
        "scenarioAttackerTopRelationships": summary.get("scenarioAttackerTopRelationships"),
        "confirmedCommunicationEdges": summary.get("confirmedCommunicationEdges"),
        "confirmedCommunicationSourceIps": summary.get("confirmedCommunicationSourceIps"),
        "confirmedCommunicationGraphs": summary.get("confirmedCommunicationGraphs"),
        "confirmedCommunicationAnomalyEdges": summary.get("confirmedCommunicationAnomalyEdges"),
        "confirmedCommunicationSubnetGroups": summary.get("confirmedCommunicationSubnetGroups"),
        "observedIps": summary.get("observedIps"),
        "enterpriseAssets": summary.get("enterpriseAssets"),
        "protectedEnterpriseAssets": summary.get("protectedEnterpriseAssets"),
        "knownScenarioAssets": summary.get("knownScenarioAssets"),
        "externalEndpoints": summary.get("externalEndpoints"),
        "externalObservedEndpoints": summary.get("externalObservedEndpoints"),
        "specialEndpoints": summary.get("specialEndpoints"),
        "unknownObservedEndpoints": summary.get("unknownObservedEndpoints"),
        "privateObserved": summary.get("privateObserved"),
        "unknownObserved": summary.get("unknownObserved"),
        "observedServiceEndpoints": summary.get("observedServiceEndpoints"),
        "enterpriseServices": summary.get("enterpriseServices"),
        "enterpriseServiceEndpointsObserved": summary.get("enterpriseServiceEndpointsObserved"),
        "candidateEnterpriseServices": summary.get("candidateEnterpriseServices"),
        "scannedPortEndpoints": summary.get("scannedPortEndpoints"),
        "externalServiceEndpoints": summary.get("externalServiceEndpoints"),
        "externalServices": summary.get("externalServices"),
        "specialServiceEndpoints": summary.get("specialServiceEndpoints"),
        "specialServices": summary.get("specialServices"),
        "unknownServiceEndpoints": summary.get("unknownServiceEndpoints"),
        "unknownServices": summary.get("unknownServices"),
        "activeModelType": summary.get("activeModelType"),
        "baselineScoredRelationships": summary.get("baselineScoredRelationships"),
        "pygScoredRelationships": summary.get("pygScoredRelationships"),
        "pygV1ScoredRelationships": summary.get("pygV1ScoredRelationships"),
        "pygV2ScoredRelationships": summary.get("pygV2ScoredRelationships"),
        "baselineMetrics": summary.get("baselineMetrics"),
        "pygGnnMetrics": summary.get("pygGnnMetrics"),
        "pygGnnV1Metrics": summary.get("pygGnnV1Metrics"),
        "pygGnnV2Metrics": summary.get("pygGnnV2Metrics"),
        "bestModelByF1": summary.get("bestModelByF1"),
        "bestModelByRecall": summary.get("bestModelByRecall"),
        "bestModelByPrecision": summary.get("bestModelByPrecision"),
        "modelComparisonAvailable": summary.get("modelComparisonAvailable"),
        "usesPytorchGeometric": summary.get("usesPytorchGeometric"),
        "usesMessagePassing": summary.get("usesMessagePassing"),
        "usesEdgeAttrInMessagePassing": summary.get("usesEdgeAttrInMessagePassing"),
        "scoredRelationships": summary.get("scoredRelationships"),
        "anomalyRelationships": summary.get("anomalyRelationships"),
        "anomalyWindows": summary.get("anomalyWindows"),
        "suspiciousIps": summary.get("suspiciousIps"),
        "affectedServices": summary.get("affectedServices"),
        "visualGraphs": summary.get("visualGraphs"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }
