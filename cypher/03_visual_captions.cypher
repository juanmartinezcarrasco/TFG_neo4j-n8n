MATCH (d:Device)
SET d.display = 'Device IP: ' + d.ip;

MATCH (s:Service)
SET s.display = 'Service ' + s.id;

MATCH ()-[r:CONSUMES]->()
SET r.display = 'CONSUME ' + toString(coalesce(r.totalBytes, 0)) + ' bytes';

MATCH ()-[r:OFFERS]->()
SET r.display = 'OFRECE';
