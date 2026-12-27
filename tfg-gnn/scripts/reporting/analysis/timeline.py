"""Series temporales y detalle de ventanas del grafo."""

from __future__ import annotations

from scripts.reporting.analysis.formatting import normalize_rows
from scripts.reporting.analysis.queries import run_query


def has_meaningful_phase_data(session) -> bool:
    return False


def collect_attack_timeline(session, top_n: int) -> tuple[list[dict], bool]:
    if has_meaningful_phase_data(session):
        query = """
        MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
        WHERE coalesce(r.gnnIsAnomaly, false) = true
          AND r.dominantAttackPhase IS NOT NULL
          AND trim(toString(r.dominantAttackPhase)) <> ''
        OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
        RETURN
          r.windowId AS windowId,
          coalesce(w.start, '') AS start,
          coalesce(w.end, '') AS end,
          r.dominantAttackPhase AS phase,
          count(r) AS anomalyCount,
          max(r.gnnAnomalyScore) AS maxScore,
          avg(r.gnnAnomalyScore) AS meanScore,
          collect(DISTINCT src.ip)[0..8] AS topSourceIps,
          collect(DISTINCT svc.id)[0..8] AS topServices,
          collect(DISTINCT r.dominantLabel)[0..8] AS topLabels
        ORDER BY start ASC, windowId ASC, phase ASC
        LIMIT $limit
        """
        return normalize_rows(run_query(session, query, limit=max(top_n, 50))), True

    query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.gnnIsAnomaly, false) = true
    OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
    RETURN
      r.windowId AS windowId,
      coalesce(w.start, '') AS start,
      coalesce(w.end, '') AS end,
      '' AS phase,
      count(r) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore,
      avg(r.gnnAnomalyScore) AS meanScore,
      collect(DISTINCT src.ip)[0..8] AS topSourceIps,
      collect(DISTINCT svc.id)[0..8] AS topServices,
      [] AS topLabels
    ORDER BY start ASC, windowId ASC
    LIMIT $limit
    """
    return normalize_rows(run_query(session, query, limit=max(top_n, 50))), False


def collect_top_windows(session, top_n: int) -> list[dict]:
    query = """
    MATCH (src:Device)-[r:OBSERVED_IN_WINDOW]->(svc:Service)
    WHERE coalesce(r.gnnIsAnomaly, false) = true
    OPTIONAL MATCH (w:TimeWindow {windowId: r.windowId})
    RETURN
      r.windowId AS windowId,
      coalesce(w.start, '') AS start,
      coalesce(w.end, '') AS end,
      count(r) AS anomalyCount,
      max(r.gnnAnomalyScore) AS maxScore,
      avg(r.gnnAnomalyScore) AS meanScore,
      count(DISTINCT src.ip) AS uniqueSources,
      count(DISTINCT svc.id) AS uniqueServices,
      [] AS phases,
      [] AS labels
    ORDER BY anomalyCount DESC, maxScore DESC, windowId ASC
    LIMIT $limit
    """
    return normalize_rows(run_query(session, query, limit=top_n))


def collect_top_values(session, property_name: str, alias: str, top_n: int) -> list[dict]:
    return []


def collect_visual_graphs(session, include_visual_graphs: bool) -> list[dict]:
    if not include_visual_graphs:
        return []
    query = """
    MATCH (g:VizGraph)
    RETURN
      g.id AS graphId,
      coalesce(g.title, g.id) AS title,
      coalesce(g.description, '') AS description,
      coalesce(g.nodeCount, 0) AS nodes,
      coalesce(g.relationshipCount, 0) AS relationships,
      g.mode AS mode,
      g.period AS period,
      g.activeModelType AS activeModelType,
      g.validation AS validation,
      coalesce(g.query, '') AS query
    ORDER BY graphId
    """
    return normalize_rows(run_query(session, query))


def fetch_viz_graph_detail(session, graph_id: str) -> tuple[list[dict], list[dict]]:
    nodes_query = """
    MATCH (n:VizNode)
    WHERE n.graphId = $graphId
    RETURN properties(n) AS node, labels(n) AS labels
    """
    rels_query = """
    MATCH (a:VizNode)-[r]->(b:VizNode)
    WHERE a.graphId = $graphId
      AND b.graphId = $graphId
    RETURN
      properties(a) AS source,
      labels(a) AS sourceLabels,
      type(r) AS relType,
      properties(r) AS relProps,
      properties(b) AS target,
      labels(b) AS targetLabels
    """
    nodes = run_query(session, nodes_query, graphId=graph_id)
    rels = run_query(session, rels_query, graphId=graph_id)
    return nodes, rels
