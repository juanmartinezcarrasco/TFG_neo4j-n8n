"""Recogida de casos, comparativas de modelos y resúmenes locales."""

from __future__ import annotations

from scripts.reporting.analysis.files import read_json_file
from scripts.reporting.analysis.formatting import as_float, as_int, display, normalize_rows
from scripts.reporting.analysis.queries import run_query
from scripts.reporting.analysis.settings import (
    BASELINE_MANIFEST,
    INTERNAL_MAPS_SUMMARY_JSON,
    PYG_INFERENCE_SUMMARY,
    PYG_V2_INFERENCE_SUMMARY,
    SCENARIO_MAPS_SUMMARY_JSON,
)


def collect_anomaly_cases(session, top_n: int, fallback_anomalies: list[dict]) -> tuple[list[dict], bool]:
    query = """
    MATCH (c:AnomalyCase)
    RETURN
      c.id AS caseId,
      coalesce(c.title, c.id) AS title,
      coalesce(c.severity, '') AS severity,
      coalesce(c.srcIp, '') AS srcIp,
      coalesce(c.serviceId, '') AS serviceId,
      coalesce(c.windowId, '') AS windowId,
      coalesce(c.phase, '') AS phase,
      coalesce(c.label, '') AS label,
      c.anomalyScore AS anomalyScore,
      coalesce(c.explanation, '') AS explanation
    ORDER BY anomalyScore DESC, caseId ASC
    LIMIT $limit
    """
    rows = normalize_rows(run_query(session, query, limit=top_n))
    if rows:
        return rows, True

    fallback = []
    for item in fallback_anomalies[:top_n]:
        fallback.append(
            {
                "caseId": "",
                "title": f"Anomalia observada {display(item.get('srcIp'))} -> {display(item.get('serviceId'))}",
                "severity": "",
                "srcIp": item.get("srcIp", ""),
                "serviceId": item.get("serviceId", ""),
                "windowId": item.get("windowId", ""),
                "phase": item.get("phase", ""),
                "label": item.get("label", ""),
                "anomalyScore": item.get("score"),
                "explanation": "Caso derivado directamente de una relacion OBSERVED_IN_WINDOW anomala.",
            }
        )
    return fallback, False


def collect_model_comparison() -> dict:
    baseline = read_json_file(BASELINE_MANIFEST)
    pyg_v1 = read_json_file(PYG_INFERENCE_SUMMARY)
    pyg_v2 = read_json_file(PYG_V2_INFERENCE_SUMMARY)

    baseline_metrics = None
    if baseline:
        baseline_metrics = {
            "modelType": "edge_autoencoder_baseline_v1",
            "isRealGnn": False,
            "usesPytorchGeometric": False,
            "usesMessagePassing": False,
            "usesEdgeAttrInMessagePassing": False,
            "precision": baseline.get("precision"),
            "recall": baseline.get("recall"),
            "f1": baseline.get("f1"),
            "prAuc": baseline.get("prAuc"),
            "anomalyRate": baseline.get("anomalyRate"),
            "anomalyRows": baseline.get("anomalyRows"),
            "rowsScored": baseline.get("rowsScored"),
            "threshold": baseline.get("threshold"),
            "note": baseline.get("note", "Baseline neuronal de aristas. No es una GNN real."),
        }

    def metrics_from_summary(summary: dict | None, default_model_type: str) -> dict | None:
        if not summary:
            return None
        evaluation = summary.get("metrics", {}).get("evaluation", {})
        return {
            "modelType": summary.get("modelType", default_model_type),
            "isRealGnn": True,
            "usesPytorchGeometric": bool(summary.get("usesPytorchGeometric")),
            "usesMessagePassing": bool(summary.get("usesMessagePassing")),
            "usesEdgeIndex": bool(summary.get("usesEdgeIndex")),
            "usesEdgeAttrInMessagePassing": bool(summary.get("usesEdgeAttrInMessagePassing")),
            "usesCleanTrainMessageGraph": bool(summary.get("usesCleanTrainMessageGraph")),
            "precision": summary.get("precision", evaluation.get("precision")),
            "recall": summary.get("recall", evaluation.get("recall")),
            "f1": summary.get("f1", evaluation.get("f1")),
            "prAuc": summary.get("prAuc", evaluation.get("prAuc")),
            "anomalyRate": summary.get("anomalyRate"),
            "anomalyRows": summary.get("anomalyRows"),
            "rowsScored": summary.get("rowsScored", summary.get("totalRows")),
            "threshold": summary.get("threshold"),
            "thresholdPercentile": summary.get("thresholdPercentile"),
            "validation": summary.get("validation"),
        }

    pyg_v1_metrics = metrics_from_summary(pyg_v1, "pyg_gnn_v1")
    pyg_v2_metrics = metrics_from_summary(pyg_v2, "pyg_gnn_v2")
    rows = [row for row in [baseline_metrics, pyg_v1_metrics, pyg_v2_metrics] if row]

    def best_by(metric: str):
        candidates = [row for row in rows if row.get(metric) is not None]
        if not candidates:
            return None
        return max(candidates, key=lambda row: as_float(row.get(metric))).get("modelType")

    best_f1 = best_by("f1")
    best_recall = best_by("recall")
    best_precision = best_by("precision")

    interpretation = "Comparativa no disponible: faltan summaries de modelos."
    if baseline_metrics and pyg_v1_metrics and pyg_v2_metrics:
        v1_f1 = as_float(pyg_v1_metrics.get("f1"))
        v2_f1 = as_float(pyg_v2_metrics.get("f1"))
        base_f1 = as_float(baseline_metrics.get("f1"))
        if v2_f1 > v1_f1 and v2_f1 < base_f1:
            interpretation = (
                "pyg_gnn_v2 mejora a pyg_gnn_v1 en F1/recall/PR-AUC al usar edge_attr en message passing, "
                "pero no supera al baseline de aristas en F1. Es una mejora metodológica y parcial de rendimiento."
            )
        elif v2_f1 > base_f1:
            interpretation = (
                "pyg_gnn_v2 supera al baseline por F1 en esta ejecución. Debe revisarse junto con precision, recall, "
                "threshold activo y barrido de thresholds."
            )
        else:
            interpretation = (
                "pyg_gnn_v2 no mejora el F1 del baseline. El resultado se documenta como experimento honesto; "
                "la arquitectura sí usa edge_attr y message passing real."
            )

    return {
        "available": bool(rows),
        "baselineMetrics": baseline_metrics,
        "pygGnnMetrics": pyg_v2_metrics or pyg_v1_metrics,
        "pygGnnV1Metrics": pyg_v1_metrics,
        "pygGnnV2Metrics": pyg_v2_metrics,
        "activeModelType": "pyg_gnn_v2" if pyg_v2_metrics else ("pyg_gnn_v1" if pyg_v1_metrics else "edge_autoencoder_baseline_v1"),
        "bestModelByF1": best_f1,
        "bestModelByRecall": best_recall,
        "bestModelByPrecision": best_precision,
        "usesPytorchGeometric": bool((pyg_v2_metrics or pyg_v1_metrics or {}).get("usesPytorchGeometric")),
        "usesMessagePassing": bool((pyg_v2_metrics or pyg_v1_metrics or {}).get("usesMessagePassing")),
        "usesEdgeAttrInMessagePassing": bool((pyg_v2_metrics or {}).get("usesEdgeAttrInMessagePassing")),
        "interpretation": interpretation,
    }


def model_rows_from_comparison(model_comparison: dict) -> list[dict]:
    rows = []
    for key, label in [
        ("baselineMetrics", "edge_autoencoder_baseline_v1"),
        ("pygGnnV1Metrics", "pyg_gnn_v1"),
        ("pygGnnV2Metrics", "pyg_gnn_v2"),
    ]:
        metrics = model_comparison.get(key)
        if metrics:
            row = dict(metrics)
            row["label"] = label
            rows.append(row)
    return rows


def collect_internal_communication_summary() -> dict:
    summary = read_json_file(INTERNAL_MAPS_SUMMARY_JSON) or {}
    maps = summary.get("maps") or []
    if not maps:
        return {
            "available": False,
            "summaryJson": str(INTERNAL_MAPS_SUMMARY_JSON),
            "internalCommunicationMapsGenerated": 0,
            "internalCommunicationMapFiguresGenerated": 0,
            "internalCommunicationInteractiveGraphsGenerated": 0,
            "internalEmployeeDeviceCount": 0,
            "internalAttackerDeviceCount": 0,
            "noExternalDevicesInInternalMaps": None,
            "noExternalServicesInInternalMaps": None,
            "activeModelType": summary.get("activeModelType"),
            "maps": [],
        }
    return {
        "available": True,
        "summaryJson": str(INTERNAL_MAPS_SUMMARY_JSON),
        "internalCommunicationMapsGenerated": as_int(summary.get("internalCommunicationMapsGenerated")),
        "internalEmployeeDeviceCount": as_int(summary.get("internalEmployeeDeviceCount")),
        "internalAttackerDeviceCount": as_int(summary.get("internalAttackerDeviceCount")),
        "noExternalDevicesInInternalMaps": summary.get("noExternalDevicesInInternalMaps"),
        "noExternalServicesInInternalMaps": summary.get("noExternalServicesInInternalMaps"),
        "onlyDeviceToServiceRelationships": summary.get("onlyDeviceToServiceRelationships"),
        "activeModelType": summary.get("activeModelType"),
        "warning": summary.get("warning", ""),
        "maps": maps,
    }


def collect_scenario_communication_summary() -> dict:
    summary = read_json_file(SCENARIO_MAPS_SUMMARY_JSON) or {}
    maps = summary.get("maps") or []
    if not maps:
        return {
            "available": False,
            "summaryJson": str(SCENARIO_MAPS_SUMMARY_JSON),
            "scenarioCommunicationMapsGenerated": 0,
            "knownScenarioIpsCount": summary.get("knownScenarioIpsCount", 0),
            "attackerIp": summary.get("attackerIp", "192.168.130.77"),
            "attackerIncludedInScenarioMaps": False,
            "scenarioMapsOnlyKnownScenarioIps": None,
            "scenarioMapsNoMassExternalIps": None,
            "scenarioMapsDeviceToServiceOnly": None,
            "maps": [],
            "attackerTopRelationships": [],
        }
    return {
        "available": True,
        "summaryJson": str(SCENARIO_MAPS_SUMMARY_JSON),
        "scenarioCommunicationMapsGenerated": as_int(summary.get("scenarioCommunicationMapsGenerated")),
        "knownScenarioIpsCount": as_int(summary.get("knownScenarioIpsCount")),
        "attackerIp": summary.get("attackerIp", "192.168.130.77"),
        "attackerIncludedInScenarioMaps": summary.get("attackerIncludedInScenarioMaps"),
        "scenarioMapsOnlyKnownScenarioIps": summary.get("scenarioMapsOnlyKnownScenarioIps"),
        "scenarioMapsNoMassExternalIps": summary.get("scenarioMapsNoMassExternalIps"),
        "scenarioMapsDeviceToServiceOnly": summary.get("scenarioMapsDeviceToServiceOnly"),
        "activeModelType": summary.get("activeModelType"),
        "networksIncluded": summary.get("networksIncluded", []),
        "attackerTopRelationships": summary.get("attackerTopRelationships", []),
        "maps": maps,
    }
