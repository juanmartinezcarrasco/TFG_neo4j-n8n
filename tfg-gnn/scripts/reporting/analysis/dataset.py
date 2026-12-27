"""Composición de las secciones de datos del informe."""

from __future__ import annotations

from scripts.reporting.analysis.formatting import clean_text, now_iso
from scripts.reporting.analysis.model_data import (
    collect_anomaly_cases,
    collect_internal_communication_summary,
    collect_model_comparison,
    collect_scenario_communication_summary,
)
from scripts.reporting.analysis.queries import (
    collect_affected_services,
    collect_global_summary,
    collect_suspicious_ips,
    collect_top_anomalies,
    collect_topology,
)
from scripts.reporting.analysis.timeline import (
    collect_attack_timeline,
    collect_top_values,
    collect_top_windows,
    collect_visual_graphs,
)
from scripts.reporting.analysis.traffic import collect_confirmed_communication_report


def build_report_data(
    session,
    top_n: int,
    include_visual_graphs: bool,
    include_internal_communication_maps: bool = True,
    include_scenario_communication_maps: bool = True,
) -> dict:
    generated_at = now_iso()
    global_summary = collect_global_summary(session)
    topology = collect_topology(session, top_n)
    top_anomalies = collect_top_anomalies(session, top_n)
    suspicious_ips = collect_suspicious_ips(session, top_n)
    affected_services = collect_affected_services(session, top_n)
    attack_timeline, has_phases = collect_attack_timeline(session, top_n)
    top_windows = collect_top_windows(session, top_n)
    top_phases = collect_top_values(session, "dominantAttackPhase", "phase", top_n)
    top_labels = collect_top_values(session, "dominantLabel", "label", top_n)
    visual_graphs = collect_visual_graphs(session, include_visual_graphs)
    if not include_internal_communication_maps:
        visual_graphs = [
            graph for graph in visual_graphs
            if not clean_text(graph.get("graphId")).startswith("viz_internal_")
        ]
    if not include_scenario_communication_maps:
        visual_graphs = [
            graph for graph in visual_graphs
            if not clean_text(graph.get("graphId")).startswith("viz_scenario_")
        ]
    anomaly_cases, anomaly_cases_available = collect_anomaly_cases(session, top_n, top_anomalies)
    model_comparison = collect_model_comparison()
    internal_communication_maps = (
        collect_internal_communication_summary()
        if include_internal_communication_maps
        else {"available": False, "maps": [], "internalCommunicationMapsGenerated": 0}
    )
    scenario_communication_maps = (
        collect_scenario_communication_summary()
        if include_scenario_communication_maps
        else {"available": False, "maps": [], "scenarioCommunicationMapsGenerated": 0}
    )
    confirmed_communications = collect_confirmed_communication_report(session, top_n=max(top_n, 25))

    anomaly_summary = {
        "scoredRelationships": global_summary["scoredRelationships"],
        "anomalyRelationships": global_summary["anomalyRelationships"],
        "anomalyRate": global_summary["anomalyRate"],
        "anomalyWindows": global_summary["anomalyWindows"],
        "maxAnomalyScore": global_summary["maxAnomalyScore"],
        "meanAnomalyScore": global_summary["meanAnomalyScore"],
        "anomalyThreshold": global_summary["anomalyThreshold"],
        "topPhases": top_phases,
        "topLabels": top_labels,
        "hasPhaseData": has_phases,
    }
    network_scope = {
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
    }
    service_scope = {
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
    }

    return {
        "generatedAt": generated_at,
        "globalSummary": global_summary,
        "networkScope": network_scope,
        "serviceScope": service_scope,
        "topology": topology,
        "anomalySummary": anomaly_summary,
        "topAnomalies": top_anomalies,
        "suspiciousIps": suspicious_ips,
        "affectedServices": affected_services,
        "attackTimeline": attack_timeline,
        "topWindows": top_windows,
        "anomalyCases": anomaly_cases,
        "anomalyCasesAvailable": anomaly_cases_available,
        "visualGraphs": visual_graphs,
        "internalCommunicationMaps": internal_communication_maps,
        "scenarioCommunicationMaps": scenario_communication_maps,
        "confirmedCommunicationsReport": confirmed_communications,
        "modelComparison": model_comparison,
        "visualQueries": [
            {"graphId": graph.get("graphId"), "query": graph.get("query", "")}
            for graph in visual_graphs
            if graph.get("query")
        ],
    }
