"""Resumen de las comunicaciones observadas y sus orígenes."""

from __future__ import annotations

from scripts.reporting.analysis.communication_graph import build_informe_graph_specs
from scripts.reporting.analysis.formatting import as_float, as_int, human_bytes, normalize_rows
from scripts.reporting.analysis.networks import (
    SUBNET_GROUPS,
    add_display_fields,
    service_label_from_row,
    subnet_group_for_ip,
    subnet_prefix_label,
    subnet_title,
)
from scripts.reporting.analysis.queries import run_query


def collect_confirmed_communication_report(session, top_n: int) -> dict:
    source_query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.totalBytes, 0) > 0
      AND src.ip IS NOT NULL
      AND trim(toString(src.ip)) <> ''
    RETURN
      src.ip AS ip,
      coalesce(src.contextRole, '') AS role,
      coalesce(src.contextNetwork, src.networkZone, src.scope, '') AS network,
      coalesce(src.assetScope, '') AS assetScope,
      coalesce(src.networkZone, '') AS networkZone,
      count(DISTINCT svc.id) AS uniqueServices,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(coalesce(r.totalBytes, 0)) AS bytes,
      sum(coalesce(r.totalPackets, 0)) AS packets,
      count(DISTINCT r.windowId) AS windows,
      sum(CASE WHEN coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS pygV2AnomalyCount,
      max(coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0)) AS maxPygV2Score
    ORDER BY bytes DESC, ip ASC
    """
    edge_query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.totalBytes, 0) > 0
      AND src.ip IS NOT NULL
      AND svc.ip IS NOT NULL
      AND trim(toString(src.ip)) <> ''
      AND trim(toString(svc.ip)) <> ''
    OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
    RETURN
      src.ip AS srcIp,
      coalesce(src.contextRole, '') AS srcContextRole,
      coalesce(src.contextNetwork, src.networkZone, src.scope, '') AS srcContextNetwork,
      coalesce(src.assetScope, '') AS srcAssetScope,
      coalesce(src.networkZone, '') AS sourceNetworkZone,
      svc.id AS serviceId,
      coalesce(svc.ip, '') AS serviceIp,
      coalesce(svc.port, 0) AS port,
      coalesce(svc.proto, r.proto, '') AS proto,
      coalesce(svc.serviceScope, '') AS serviceScope,
      coalesce(svc.serviceKind, '') AS serviceKind,
      coalesce(svc.networkZone, '') AS serviceNetworkZone,
      count(r) AS observedRelations,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(coalesce(r.totalBytes, 0)) AS bytes,
      sum(coalesce(r.totalPackets, 0)) AS packets,
      count(DISTINCT r.windowId) AS windows,
      min(coalesce(w.start, '')) AS firstSeen,
      max(coalesce(w.end, '')) AS lastSeen,
      sum(CASE WHEN coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS pygV2AnomalyCount,
      max(coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0)) AS maxPygV2Score,
      avg(CASE WHEN coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0) ELSE NULL END) AS meanPygV2AnomalyScore,
      [] AS phases,
      [] AS labels
    ORDER BY bytes DESC, pygV2AnomalyCount DESC, maxPygV2Score DESC, srcIp ASC, serviceId ASC
    """
    anomaly_ip_query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.totalBytes, 0) > 0
      AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true
      AND src.ip IS NOT NULL
    RETURN
      src.ip AS ip,
      coalesce(src.contextRole, '') AS role,
      coalesce(src.contextNetwork, src.networkZone, src.scope, '') AS network,
      count(r) AS anomalyRelations,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(coalesce(r.totalBytes, 0)) AS bytes,
      count(DISTINCT svc.id) AS uniqueServices,
      max(coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0)) AS maxScore,
      [] AS phases,
      [] AS labels
    ORDER BY anomalyRelations DESC, maxScore DESC, bytes DESC, ip ASC
    LIMIT $limit
    """
    anomaly_service_query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.totalBytes, 0) > 0
      AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true
      AND svc.id IS NOT NULL
    RETURN
      svc.id AS serviceId,
      coalesce(svc.ip, '') AS serviceIp,
      coalesce(svc.port, 0) AS port,
      coalesce(svc.proto, r.proto, '') AS proto,
      coalesce(svc.serviceScope, '') AS serviceScope,
      coalesce(svc.serviceKind, '') AS serviceKind,
      count(r) AS anomalyRelations,
      count(DISTINCT src.ip) AS uniqueSources,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(coalesce(r.totalBytes, 0)) AS bytes,
      max(coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0)) AS maxScore,
      [] AS phases,
      [] AS labels
    ORDER BY anomalyRelations DESC, maxScore DESC, bytes DESC, serviceId ASC
    LIMIT $limit
    """
    timeline_query = """
    MATCH (w:TimeWindow)
    OPTIONAL MATCH ()-[r:OBSERVED_IN_WINDOW]->()
    WHERE r.windowId = w.windowId
    WITH w, r
    RETURN
      w.windowId AS windowId,
      coalesce(w.start, '') AS start,
      coalesce(w.end, '') AS end,
      sum(CASE WHEN r IS NOT NULL AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyRelations,
      sum(CASE WHEN r IS NOT NULL AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN coalesce(r.flows, 0) ELSE 0 END) AS anomalyFlowCount,
      sum(CASE WHEN r IS NOT NULL AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true THEN coalesce(r.totalBytes, 0) ELSE 0 END) AS anomalyBytes,
      max(CASE WHEN r IS NOT NULL THEN coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0) ELSE 0.0 END) AS maxScore,
      [] AS phases
    ORDER BY start ASC, windowId ASC
    """
    top_windows_query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.totalBytes, 0) > 0
      AND coalesce(r.pygGnnV2IsAnomaly, r.gnnIsAnomaly, false) = true
    OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
    RETURN
      r.windowId AS windowId,
      coalesce(w.start, '') AS start,
      coalesce(w.end, '') AS end,
      count(r) AS anomalyRelations,
      sum(coalesce(r.flows, 0)) AS anomalyFlowCount,
      sum(coalesce(r.totalBytes, 0)) AS anomalyBytes,
      count(DISTINCT src.ip) AS uniqueSources,
      count(DISTINCT svc.id) AS uniqueServices,
      max(coalesce(r.pygGnnV2AnomalyScore, r.gnnAnomalyScore, 0.0)) AS maxScore,
      [] AS phases
    ORDER BY anomalyRelations DESC, maxScore DESC, windowId ASC
    LIMIT $limit
    """

    source_rows = [add_source_display_fields(row) for row in normalize_rows(run_query(session, source_query))]
    raw_edges = [add_display_fields(row) for row in normalize_rows(run_query(session, edge_query))]
    confirmed_edges = [
        row for row in raw_edges
        if row["sourceGroup"] != "other" and row["serviceGroup"] != "other"
    ]
    group_totals = build_source_group_totals(source_rows)
    known_edges = sorted(
        confirmed_edges,
        key=lambda row: (as_int(row.get("pygV2AnomalyCount")) > 0, as_float(row.get("maxPygV2Score")), as_float(row.get("bytes"))),
        reverse=True,
    )
    top_relation_rows = sorted(confirmed_edges, key=lambda row: as_float(row.get("bytes")), reverse=True)[:150]
    top_anomaly_rows = [row for row in known_edges if row.get("pygV2Anomaly")][:150]
    anomaly_ips = [add_anomaly_display_fields(row) for row in normalize_rows(run_query(session, anomaly_ip_query, limit=top_n))]
    anomaly_services = [add_anomaly_service_display_fields(row) for row in normalize_rows(run_query(session, anomaly_service_query, limit=top_n))]
    timeline = [add_timeline_display_fields(row) for row in normalize_rows(run_query(session, timeline_query))]
    top_windows = [add_timeline_display_fields(row) for row in normalize_rows(run_query(session, top_windows_query, limit=max(top_n, 20)))]

    return {
        "available": bool(source_rows),
        "subnetGroups": group_totals,
        "sourceIps": sorted(source_rows, key=lambda row: (subnet_group_order(row["sourceGroup"]), -as_float(row.get("bytes")), row.get("ip", ""))),
        "confirmedEdgesCandidateCount": len(confirmed_edges),
        "confirmedEdgesTable": top_relation_rows,
        "pygV2AnomalyEdgesTable": top_anomaly_rows,
        "graphs": build_informe_graph_specs(confirmed_edges),
        "anomalousIps": anomaly_ips,
        "anomalousServices": anomaly_services,
        "timeline": timeline,
        "topWindows": top_windows,
        "modelType": "pyg_gnn_v2",
        "notes": [
            "Se filtran comunicaciones con totalBytes > 0 para evitar escaneos sin intercambio de datos.",
            "Las subredes se agrupan por prefijo conocido del escenario, sin hardcodear IPs individuales.",
            "Las relaciones rojas indican comunicaciones con al menos una relación marcada como anómala por pyg_gnn_v2.",
        ],
    }


def add_source_display_fields(row: dict) -> dict:
    enriched = dict(row)
    enriched["sourceGroup"] = subnet_group_for_ip(row.get("ip"))
    enriched["sourceGroupTitle"] = subnet_title(enriched["sourceGroup"])
    enriched["prefix"] = subnet_prefix_label(enriched["sourceGroup"])
    enriched["bytesHuman"] = human_bytes(row.get("bytes"))
    enriched["pygV2Anomaly"] = as_int(row.get("pygV2AnomalyCount")) > 0
    return enriched


def add_anomaly_display_fields(row: dict) -> dict:
    enriched = dict(row)
    enriched["sourceGroup"] = subnet_group_for_ip(row.get("ip"))
    enriched["sourceGroupTitle"] = subnet_title(enriched["sourceGroup"])
    enriched["bytesHuman"] = human_bytes(row.get("bytes"))
    return enriched


def add_anomaly_service_display_fields(row: dict) -> dict:
    enriched = dict(row)
    enriched["serviceLabel"] = service_label_from_row(row)
    enriched["serviceGroup"] = subnet_group_for_ip(row.get("serviceIp"))
    enriched["serviceGroupTitle"] = subnet_title(enriched["serviceGroup"])
    enriched["bytesHuman"] = human_bytes(row.get("bytes"))
    return enriched


def add_timeline_display_fields(row: dict) -> dict:
    enriched = dict(row)
    enriched["anomalyBytesHuman"] = human_bytes(row.get("anomalyBytes"))
    return enriched


def subnet_group_order(group_key: str) -> int:
    order = {group["key"]: index for index, group in enumerate(SUBNET_GROUPS)}
    return order.get(group_key, len(SUBNET_GROUPS))


def build_source_group_totals(source_rows: list[dict]) -> list[dict]:
    grouped = {
        group["key"]: {
            "group": group["key"],
            "title": group["title"],
            "prefix": subnet_prefix_label(group["key"]),
            "activeIps": 0,
            "flows": 0,
            "bytes": 0,
            "packets": 0,
            "anomalousIps": 0,
        }
        for group in SUBNET_GROUPS
    }
    grouped["other"] = {
        "group": "other",
        "title": "OTRAS",
        "prefix": "otras",
        "activeIps": 0,
        "flows": 0,
        "bytes": 0,
        "packets": 0,
        "anomalousIps": 0,
    }
    for row in source_rows:
        group_key = row["sourceGroup"]
        item = grouped.setdefault(
            group_key,
            {
                "group": group_key,
                "title": subnet_title(group_key),
                "prefix": subnet_prefix_label(group_key),
                "activeIps": 0,
                "flows": 0,
                "bytes": 0,
                "packets": 0,
                "anomalousIps": 0,
            },
        )
        item["activeIps"] += 1
        item["flows"] += as_int(row.get("flows"))
        item["bytes"] += as_int(row.get("bytes"))
        item["packets"] += as_int(row.get("packets"))
        if row.get("pygV2Anomaly"):
            item["anomalousIps"] += 1
    totals = sorted(grouped.values(), key=lambda item: subnet_group_order(item["group"]))
    total_row = {
        "group": "total",
        "title": "TOTAL",
        "prefix": "",
        "activeIps": sum(as_int(item.get("activeIps")) for item in totals),
        "flows": sum(as_int(item.get("flows")) for item in totals),
        "bytes": sum(as_int(item.get("bytes")) for item in totals),
        "packets": sum(as_int(item.get("packets")) for item in totals),
        "anomalousIps": sum(as_int(item.get("anomalousIps")) for item in totals),
    }
    for item in totals + [total_row]:
        item["bytesHuman"] = human_bytes(item["bytes"])
    return totals + [total_row]
