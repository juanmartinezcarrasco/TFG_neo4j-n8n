"""Conexión de lectura y consultas de resultados en Neo4j."""

from __future__ import annotations

import os

from scripts.reporting.analysis.formatting import as_int, clean_text, normalize_rows, pct, rounded


def get_neo4j_driver():
    from neo4j import GraphDatabase

    uri = os.getenv("NEO4J_URI", "bolt://TFG-neo4j:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD")
    if not password:
        raise RuntimeError("Falta la variable de entorno NEO4J_PASSWORD para conectar con Neo4j.")
    return GraphDatabase.driver(uri, auth=(user, password))


def record_data(record):
    if record is None:
        return {}
    return record.data()


def run_query(session, query: str, **params) -> list[dict]:
    return [row.data() for row in session.run(query, **params)]


def collect_global_summary(session) -> dict:
    def scalar(query: str, key: str):
        return record_data(session.run(query).single()).get(key)

    data = {}
    for key, query in [
        ("devices", "MATCH (d:Device) RETURN count(d) AS value"),
        ("services", "MATCH (s:Service) RETURN count(s) AS value"),
        ("timeWindows", "MATCH (w:TimeWindow) RETURN count(w) AS value"),
        ("enterpriseAssets", "MATCH (d:Device:EnterpriseAsset) RETURN count(d) AS value"),
        ("protectedEnterpriseAssets", "MATCH (d:Device:ProtectedEnterpriseAsset) RETURN count(d) AS value"),
        ("knownScenarioAssets", "MATCH (d:Device:KnownScenarioAsset) RETURN count(d) AS value"),
        ("externalEndpoints", "MATCH (d:Device:ExternalEndpoint) RETURN count(d) AS value"),
        ("externalObservedEndpoints", "MATCH (d:Device:ExternalObservedEndpoint) RETURN count(d) AS value"),
        ("specialEndpoints", "MATCH (d:Device:SpecialEndpoint) RETURN count(d) AS value"),
        ("unknownObservedEndpoints", "MATCH (d:Device) WHERE d.assetScope = 'unknown_observed_endpoint' RETURN count(d) AS value"),
        ("privateObserved", "MATCH (d:Device) WHERE d.scope = 'private_observed' RETURN count(d) AS value"),
        ("unknownObserved", "MATCH (d:Device) WHERE d.scope = 'unknown_observed' RETURN count(d) AS value"),
        ("enterpriseServices", "MATCH (s:Service:EnterpriseService) RETURN count(s) AS value"),
        ("enterpriseServiceEndpointsObserved", "MATCH (s:Service:EnterpriseServiceEndpointObserved) RETURN count(s) AS value"),
        ("candidateEnterpriseServices", "MATCH (s:Service:CandidateEnterpriseService) RETURN count(s) AS value"),
        ("scannedPortEndpoints", "MATCH (s:Service:ScannedPortEndpoint) RETURN count(s) AS value"),
        ("externalServiceEndpoints", "MATCH (s:Service:ExternalServiceEndpoint) RETURN count(s) AS value"),
        ("externalServices", "MATCH (s:Service:ExternalServiceEndpoint) RETURN count(s) AS value"),
        ("specialServiceEndpoints", "MATCH (s:Service:SpecialServiceEndpoint) RETURN count(s) AS value"),
        ("specialServices", "MATCH (s:Service:SpecialServiceEndpoint) RETURN count(s) AS value"),
        ("unknownServiceEndpoints", "MATCH (s:Service) WHERE s.serviceScope = 'unknown_service_endpoint' RETURN count(s) AS value"),
        ("unknownServices", "MATCH (s:Service) WHERE s.serviceScope = 'unknown_service_endpoint' RETURN count(s) AS value"),
        ("scoredWindows", "MATCH (w:TimeWindow) WHERE w.gnnScoredRelationships IS NOT NULL RETURN count(w) AS value"),
        ("anomalyWindows", "MATCH (w:TimeWindow) WHERE coalesce(w.gnnHasAnomaly, false) = true RETURN count(w) AS value"),
    ]:
        data[key] = scalar(query, "value")
    data.update(
        record_data(
            session.run(
                """
                MATCH ()-[r:OBSERVED_IN_WINDOW]->()
                RETURN
                  count(r) AS observedRelationships,
                  sum(CASE WHEN r.gnnReconstructionError IS NOT NULL THEN 1 ELSE 0 END) AS scoredRelationships,
                  sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyRelationships,
                  collect(DISTINCT coalesce(r.gnnModelType, r.gnnModelVersion, 'unknown')) AS activeModelTypes,
                  sum(CASE WHEN r.baselineAnomalyScore IS NOT NULL THEN 1 ELSE 0 END) AS baselineScoredRelationships,
                  sum(CASE WHEN r.pygGnnAnomalyScore IS NOT NULL THEN 1 ELSE 0 END) AS pygScoredRelationships,
                  sum(CASE WHEN r.pygGnnAnomalyScore IS NOT NULL THEN 1 ELSE 0 END) AS pygV1ScoredRelationships,
                  sum(CASE WHEN r.pygGnnV2AnomalyScore IS NOT NULL THEN 1 ELSE 0 END) AS pygV2ScoredRelationships,
                  max(r.gnnAnomalyScore) AS maxAnomalyScore,
                  avg(r.gnnAnomalyScore) AS meanAnomalyScore,
                  max(r.gnnAnomalyThreshold) AS anomalyThreshold
                """
            ).single()
        )
    )
    observed = as_int(data.get("observedRelationships"))
    anomalies = as_int(data.get("anomalyRelationships"))
    return {
        "devices": as_int(data.get("devices")),
        "services": as_int(data.get("services")),
        "observedIps": as_int(data.get("devices")),
        "enterpriseAssets": as_int(data.get("enterpriseAssets")),
        "protectedEnterpriseAssets": as_int(data.get("protectedEnterpriseAssets")),
        "knownScenarioAssets": as_int(data.get("knownScenarioAssets")),
        "externalEndpoints": as_int(data.get("externalEndpoints")),
        "externalObservedEndpoints": as_int(data.get("externalObservedEndpoints")),
        "specialEndpoints": as_int(data.get("specialEndpoints")),
        "unknownObservedEndpoints": as_int(data.get("unknownObservedEndpoints")),
        "privateObserved": as_int(data.get("privateObserved")),
        "unknownObserved": as_int(data.get("unknownObserved")),
        "observedServiceEndpoints": as_int(data.get("services")),
        "enterpriseServices": as_int(data.get("enterpriseServices")),
        "enterpriseServiceEndpointsObserved": as_int(data.get("enterpriseServiceEndpointsObserved")),
        "candidateEnterpriseServices": as_int(data.get("candidateEnterpriseServices")),
        "scannedPortEndpoints": as_int(data.get("scannedPortEndpoints")),
        "externalServiceEndpoints": as_int(data.get("externalServiceEndpoints")),
        "externalServices": as_int(data.get("externalServices")),
        "specialServiceEndpoints": as_int(data.get("specialServiceEndpoints")),
        "specialServices": as_int(data.get("specialServices")),
        "unknownServiceEndpoints": as_int(data.get("unknownServiceEndpoints")),
        "unknownServices": as_int(data.get("unknownServices")),
        "timeWindows": as_int(data.get("timeWindows")),
        "observedRelationships": observed,
        "scoredRelationships": as_int(data.get("scoredRelationships")),
        "anomalyRelationships": anomalies,
        "anomalyRate": pct(anomalies, observed),
        "activeModelType": clean_text((data.get("activeModelTypes") or ["unknown"])[0], "unknown"),
        "activeModelTypes": data.get("activeModelTypes") or [],
        "baselineScoredRelationships": as_int(data.get("baselineScoredRelationships")),
        "pygScoredRelationships": as_int(data.get("pygScoredRelationships")),
        "pygV1ScoredRelationships": as_int(data.get("pygV1ScoredRelationships")),
        "pygV2ScoredRelationships": as_int(data.get("pygV2ScoredRelationships")),
        "scoredWindows": as_int(data.get("scoredWindows")),
        "anomalyWindows": as_int(data.get("anomalyWindows")),
        "maxAnomalyScore": rounded(data.get("maxAnomalyScore"), 6),
        "meanAnomalyScore": rounded(data.get("meanAnomalyScore"), 6),
        "anomalyThreshold": rounded(data.get("anomalyThreshold"), 12),
    }


def collect_topology(session, top_n: int) -> dict:
    network_query = """
    MATCH (d:Device)
    WITH coalesce(d.contextNetwork, d.networkZone, d.scope, '') AS network
    WHERE trim(toString(network)) <> ''
    RETURN network, count(*) AS devices
    ORDER BY devices DESC, network ASC
    LIMIT $limit
    """
    role_query = """
    MATCH (d:Device)
    WITH coalesce(d.contextRole, '') AS role
    WHERE trim(toString(role)) <> ''
    RETURN role, count(*) AS devices
    ORDER BY devices DESC, role ASC
    LIMIT $limit
    """
    devices_query = """
    MATCH (d:Device)-[r:OBSERVED_IN_WINDOW]->()
    WHERE coalesce(d.isProtectedEnterpriseAsset, false) = true
       OR coalesce(d.isKnownScenarioAsset, false) = true
    RETURN
      d.ip AS ip,
      coalesce(d.contextRole, '') AS role,
      coalesce(d.contextNetwork, d.networkZone, d.scope, '') AS network,
      coalesce(d.assetScope, '') AS assetScope,
      coalesce(d.networkZone, '') AS networkZone,
      coalesce(d.scope, '') AS scope,
      count(r) AS observedRelationships,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, ip ASC
    LIMIT $limit
    """
    services_query = """
    MATCH ()-[r:OBSERVED_IN_WINDOW]->(s:Service)
    WHERE coalesce(s.isCandidateEnterpriseService, false) = true
    RETURN
      s.id AS serviceId,
      coalesce(s.ip, '') AS serviceIp,
      coalesce(s.port, 0) AS port,
      coalesce(s.proto, r.proto, '') AS proto,
      coalesce(s.networkZone, '') AS networkZone,
      coalesce(s.serviceScope, '') AS serviceScope,
      coalesce(s.serviceKind, '') AS serviceKind,
      coalesce(s.observedWindows, 0) AS observedWindows,
      coalesce(s.uniqueSources, 0) AS uniqueSources,
      count(r) AS observedRelationships,
      sum(coalesce(r.flows, 0)) AS flows,
      sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, serviceId ASC
    LIMIT $limit
    """
    external_ips_query = """
    MATCH (d:Device)
    WHERE coalesce(d.isExternalObservedEndpoint, false) = true
    OPTIONAL MATCH (d)-[r:OBSERVED_IN_WINDOW]->()
    RETURN
      d.ip AS ip,
      coalesce(d.contextRole, '') AS role,
      coalesce(d.contextNetwork, d.networkZone, d.scope, '') AS network,
      coalesce(d.assetScope, '') AS assetScope,
      coalesce(d.networkZone, d.scope, '') AS networkZone,
      coalesce(d.scope, '') AS scope,
      count(r) AS observedRelationships,
      sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, ip ASC
    LIMIT $limit
    """
    external_services_query = """
    MATCH (s:Service)
    WHERE coalesce(s.isExternalServiceEndpoint, false) = true
    OPTIONAL MATCH ()-[r:OBSERVED_IN_WINDOW]->(s)
    RETURN
      s.id AS serviceId,
      coalesce(s.ip, '') AS serviceIp,
      coalesce(s.port, 0) AS port,
      coalesce(s.proto, r.proto, '') AS proto,
      coalesce(s.networkZone, s.serviceScope, '') AS networkZone,
      coalesce(s.serviceScope, '') AS serviceScope,
      coalesce(s.serviceKind, '') AS serviceKind,
      count(r) AS observedRelationships,
      sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, serviceId ASC
    LIMIT $limit
    """
    special_ips_query = """
    MATCH (d:Device)
    WHERE coalesce(d.isSpecialEndpoint, false) = true
    RETURN d.ip AS ip, coalesce(d.networkZone, d.scope, '') AS networkZone,
           coalesce(d.classificationSource, '') AS classificationSource
    ORDER BY ip ASC
    LIMIT $limit
    """
    special_services_query = """
    MATCH (s:Service)
    WHERE coalesce(s.isSpecialServiceEndpoint, false) = true
    RETURN s.id AS serviceId, coalesce(s.ip, '') AS serviceIp,
           coalesce(s.port, 0) AS port, coalesce(s.proto, '') AS proto,
           coalesce(s.networkZone, s.serviceScope, '') AS networkZone
    ORDER BY serviceId ASC
    LIMIT $limit
    """
    protected_assets_query = """
    MATCH (d:Device)
    WHERE coalesce(d.isProtectedEnterpriseAsset, false) = true
    OPTIONAL MATCH (d)-[r:OBSERVED_IN_WINDOW]->()
    RETURN d.ip AS ip, coalesce(d.contextRole, '') AS role, coalesce(d.contextNetwork, d.networkZone, d.scope, '') AS network,
           coalesce(d.assetScope, '') AS assetScope, coalesce(d.networkZone, '') AS networkZone,
           count(r) AS observedRelationships,
           sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
           max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, ip ASC
    LIMIT $limit
    """
    known_assets_query = """
    MATCH (d:Device)
    WHERE coalesce(d.isKnownScenarioAsset, false) = true
    OPTIONAL MATCH (d)-[r:OBSERVED_IN_WINDOW]->()
    RETURN d.ip AS ip, coalesce(d.contextRole, '') AS role, coalesce(d.contextNetwork, d.networkZone, d.scope, '') AS network,
           coalesce(d.assetScope, '') AS assetScope, coalesce(d.networkZone, '') AS networkZone,
           count(r) AS observedRelationships,
           sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
           max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, ip ASC
    LIMIT $limit
    """
    scanned_ports_query = """
    MATCH ()-[r:OBSERVED_IN_WINDOW]->(s:Service)
    WHERE coalesce(s.isScannedPortEndpoint, false) = true
    RETURN
      coalesce(s.ip, '') AS serviceIp,
      count(DISTINCT s.id) AS scannedPortEndpoints,
      count(r) AS observedRelationships,
      count(DISTINCT r.windowId) AS observedWindows,
      sum(coalesce(r.flows, 0)) AS flows,
      max(r.gnnAnomalyScore) AS maxScore,
      collect(DISTINCT s.port)[0..12] AS samplePorts,
      [] AS phases,
      [] AS labels
    ORDER BY scannedPortEndpoints DESC, observedRelationships DESC, serviceIp ASC
    LIMIT $limit
    """
    ports_query = """
    MATCH ()-[r:OBSERVED_IN_WINDOW]->(s:Service)
    WITH coalesce(s.port, 0) AS port,
         coalesce(s.proto, r.proto, '') AS proto,
         r
    RETURN
      port,
      proto,
      count(r) AS observedRelationships,
      sum(CASE WHEN coalesce(r.gnnIsAnomaly, false) = true THEN 1 ELSE 0 END) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore
    ORDER BY observedRelationships DESC, anomalyCount DESC, port ASC, proto ASC
    LIMIT $limit
    """
    return {
        "networks": run_query(session, network_query, limit=top_n),
        "roles": run_query(session, role_query, limit=top_n),
        "topDevices": normalize_rows(run_query(session, devices_query, limit=top_n)),
        "topServices": normalize_rows(run_query(session, services_query, limit=top_n)),
        "protectedAssets": normalize_rows(run_query(session, protected_assets_query, limit=top_n)),
        "knownScenarioAssets": normalize_rows(run_query(session, known_assets_query, limit=top_n)),
        "candidateEnterpriseServices": normalize_rows(run_query(session, services_query, limit=top_n)),
        "scannedPorts": normalize_rows(run_query(session, scanned_ports_query, limit=top_n)),
        "externalEndpoints": normalize_rows(run_query(session, external_ips_query, limit=top_n)),
        "externalServices": normalize_rows(run_query(session, external_services_query, limit=top_n)),
        "specialEndpoints": normalize_rows(run_query(session, special_ips_query, limit=top_n)),
        "specialServices": normalize_rows(run_query(session, special_services_query, limit=top_n)),
        "topPortsProtocols": normalize_rows(run_query(session, ports_query, limit=top_n)),
    }


def collect_top_anomalies(session, top_n: int) -> list[dict]:
    query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.gnnIsAnomaly, false) = true
    OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
    RETURN
      src.ip AS srcIp,
      coalesce(src.contextRole, '') AS srcContextRole,
      coalesce(src.contextNetwork, src.networkZone, src.scope, '') AS srcContextNetwork,
      coalesce(src.scope, '') AS srcScope,
      coalesce(src.assetScope, '') AS srcAssetScope,
      coalesce(src.networkZone, '') AS sourceNetworkZone,
      svc.id AS serviceId,
      coalesce(svc.ip, '') AS serviceIp,
      coalesce(svc.port, 0) AS port,
      coalesce(svc.proto, r.proto, '') AS proto,
      coalesce(svc.serviceScope, '') AS serviceScope,
      coalesce(svc.serviceKind, '') AS serviceKind,
      r.windowId AS windowId,
      coalesce(w.start, '') AS windowStart,
      coalesce(w.end, '') AS windowEnd,
      '' AS phase,
      '' AS label,
      r.gnnReconstructionError AS reconstructionError,
      r.gnnAnomalyThreshold AS threshold,
      r.gnnAnomalyScore AS score,
      coalesce(r.flows, 0) AS flows,
      coalesce(r.totalBytes, 0) AS bytes,
      coalesce(r.totalPackets, 0) AS packets
    ORDER BY score DESC, srcIp ASC, serviceId ASC, windowId ASC
    LIMIT $limit
    """
    return normalize_rows(run_query(session, query, limit=top_n))


def collect_suspicious_ips(session, top_n: int) -> list[dict]:
    query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.gnnIsAnomaly, false) = true
    RETURN
      src.ip AS ip,
      coalesce(src.contextRole, '') AS role,
      coalesce(src.contextNetwork, src.networkZone, src.scope, '') AS network,
      coalesce(src.scope, '') AS scope,
      coalesce(src.assetScope, '') AS assetScope,
      coalesce(src.networkZone, '') AS networkZone,
      count(r) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore,
      avg(r.gnnAnomalyScore) AS meanScore,
      count(DISTINCT svc.id) AS uniqueServices,
      [] AS phases,
      [] AS labels
    ORDER BY anomalyCount DESC, maxScore DESC, ip ASC
    LIMIT $limit
    """
    return normalize_rows(run_query(session, query, limit=top_n))


def collect_affected_services(session, top_n: int) -> list[dict]:
    query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.gnnIsAnomaly, false) = true
    RETURN
      svc.id AS serviceId,
      coalesce(svc.ip, '') AS serviceIp,
      coalesce(svc.port, 0) AS port,
      coalesce(svc.proto, r.proto, '') AS proto,
      coalesce(svc.serviceScope, '') AS serviceScope,
      coalesce(svc.serviceKind, '') AS serviceKind,
      coalesce(svc.networkZone, '') AS networkZone,
      count(r) AS anomalyCount,
      count(DISTINCT src.ip) AS uniqueSources,
      max(r.gnnAnomalyScore) AS maxScore,
      avg(r.gnnAnomalyScore) AS meanScore,
      [] AS phases,
      [] AS labels
    ORDER BY anomalyCount DESC, maxScore DESC, serviceId ASC
    LIMIT $limit
    """
    return normalize_rows(run_query(session, query, limit=top_n))
