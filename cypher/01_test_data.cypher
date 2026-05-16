MERGE (client:Device {ip: '192.168.1.10'})
ON CREATE SET
  client.firstSeen = datetime(),
  client.notified = false
SET client.lastSeen = datetime()

MERGE (server:Device {ip: '192.168.1.20'})
ON CREATE SET
  server.firstSeen = datetime(),
  server.notified = false
SET server.lastSeen = datetime()

MERGE (svc:Service {id: '192.168.1.20:443/tcp'})
ON CREATE SET
  svc.ip = '192.168.1.20',
  svc.port = 443,
  svc.proto = 'tcp',
  svc.firstSeen = datetime(),
  svc.notified = false
SET svc.lastSeen = datetime()

MERGE (server)-[:OFFERS]->(svc)

MERGE (client)-[r:CONSUMES]->(svc)
ON CREATE SET
  r.id = '192.168.1.10->192.168.1.20:443/tcp',
  r.firstSeen = datetime(),
  r.notified = false,
  r.flows = 0,
  r.totalBytes = 0
SET
  r.lastSeen = datetime(),
  r.flows = r.flows + 1,
  r.totalBytes = r.totalBytes + 1500;
