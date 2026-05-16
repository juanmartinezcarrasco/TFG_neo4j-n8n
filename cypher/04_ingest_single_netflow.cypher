WITH
  $srcIp AS srcIp,
  $dstIp AS dstIp,
  toLower(toString($proto)) AS proto,
  toInteger($dstPort) AS port,
  coalesce(toInteger($bytes), 0) AS bytes,
  coalesce($label, 'unknown') AS label

WITH
  srcIp,
  dstIp,
  proto,
  port,
  bytes,
  label,
  dstIp + ':' + toString(port) + '/' + proto AS serviceId

MERGE (src:Device {ip: srcIp})
ON CREATE SET
  src.firstSeen = datetime(),
  src.notified = false
SET
  src.lastSeen = datetime(),
  src.display = 'Device IP: ' + srcIp

MERGE (dst:Device {ip: dstIp})
ON CREATE SET
  dst.firstSeen = datetime(),
  dst.notified = false
SET
  dst.lastSeen = datetime(),
  dst.display = 'Device IP: ' + dstIp

MERGE (svc:Service {id: serviceId})
ON CREATE SET
  svc.ip = dstIp,
  svc.port = port,
  svc.proto = proto,
  svc.firstSeen = datetime(),
  svc.notified = false
SET
  svc.lastSeen = datetime(),
  svc.display = 'Service ' + serviceId

MERGE (dst)-[offers:OFFERS]->(svc)
SET offers.display = 'OFRECE'

MERGE (src)-[r:CONSUMES]->(svc)
ON CREATE SET
  r.id = srcIp + '->' + serviceId,
  r.firstSeen = datetime(),
  r.notified = false,
  r.totalBytes = 0,
  r.flows = 0
SET
  r.lastSeen = datetime(),
  r.totalBytes = coalesce(r.totalBytes, 0) + bytes,
  r.flows = coalesce(r.flows, 0) + 1,
  r.label = label,
  r.display = 'CONSUME ' + toString(coalesce(r.totalBytes, 0)) + ' bytes'

RETURN
  srcIp AS cliente,
  dstIp AS servidor,
  serviceId AS servicio,
  r.flows AS flows,
  r.totalBytes AS totalBytes;
