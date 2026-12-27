WITH
  $deviceIps AS deviceIps,
  $serviceIds AS serviceIds,
  $relationIds AS relationIds

CALL (deviceIps) {
  MATCH (d:Device)
  WHERE d.ip IN deviceIps
  SET
    d.notified = true,
    d.notifiedAt = datetime()
  RETURN count(d) AS devicesMarked
}

CALL (serviceIds) {
  MATCH (s:Service)
  WHERE s.id IN serviceIds
  SET
    s.notified = true,
    s.notifiedAt = datetime()
  RETURN count(s) AS servicesMarked
}

CALL (relationIds) {
  MATCH ()-[r:CONSUMES]->()
  WHERE r.id IN relationIds
  SET
    r.notified = true,
    r.notifiedAt = datetime()
  RETURN count(r) AS relationsMarked
}

RETURN
  devicesMarked,
  servicesMarked,
  relationsMarked;
