CALL {
  MATCH (d:Device)
  WHERE coalesce(d.notified, false) = false
  RETURN collect(DISTINCT d.ip) AS newDevices
}

CALL {
  MATCH (s:Service)
  WHERE coalesce(s.notified, false) = false
  RETURN collect(DISTINCT {
    id: s.id,
    ip: s.ip,
    port: s.port,
    proto: s.proto
  }) AS newServices
}

CALL {
  MATCH (src:Device)-[r:CONSUMES]->(svc:Service)
  WHERE coalesce(r.notified, false) = false
  RETURN collect(DISTINCT {
    id: r.id,
    client: src.ip,
    server: svc.ip,
    service: svc.id,
    port: svc.port,
    proto: svc.proto,
    flows: r.flows,
    totalBytes: r.totalBytes
  }) AS newRelations
}

RETURN
  newDevices,
  newServices,
  newRelations;
