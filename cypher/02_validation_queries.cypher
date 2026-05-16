MATCH (n)
RETURN labels(n) AS tipo, count(n) AS total;

MATCH ()-[r]->()
RETURN type(r) AS relacion, count(r) AS total;

MATCH (client:Device)-[r:CONSUMES]->(svc:Service)<-[:OFFERS]-(server:Device)
RETURN
  client.ip AS cliente,
  server.ip AS servidor,
  svc.id AS servicio,
  r.flows AS flows,
  r.totalBytes AS bytes;
