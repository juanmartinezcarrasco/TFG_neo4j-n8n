"""Preparación y exportación de los grafos interactivos."""

from __future__ import annotations

from collections import defaultdict

from scripts.reporting.analysis.files import write_json, write_text
from scripts.reporting.analysis.formatting import as_float, as_int, clean_text, safe_filename
from scripts.reporting.analysis.interactive_page import build_interactive_html
from scripts.reporting.analysis.settings import (
    INTERACTIVE_GRAPHS_DIR,
    OUTPUT_DIR,
    REPORT_INTERACTIVE_HTML,
)
from scripts.reporting.analysis.timeline import fetch_viz_graph_detail
from scripts.reporting.analysis.visual_graphs import (
    edge_width,
    scenario_edge_color,
    scenario_edge_width,
    scenario_zone_order,
)
from scripts.reporting.analysis.visual_nodes import (
    build_viz_node_map,
    node_color,
    node_key,
    node_label,
    node_type,
)


def build_interactive_graph_payload(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> dict:
    graph_id = clean_text(graph.get("graphId"))
    if graph_id.startswith("viz_internal_"):
        return build_internal_interactive_graph_payload(graph, node_rows, rel_rows)
    if graph_id.startswith("viz_scenario_"):
        return build_scenario_interactive_graph_payload(graph, node_rows, rel_rows)

    nodes_map = build_viz_node_map(node_rows, rel_rows)
    nodes = []
    for node in sorted(nodes_map.values(), key=lambda item: node_label(item["properties"])):
        properties = node.get("properties") or {}
        labels = node.get("labels") or []
        nodes.append(
            {
                "id": node_key(properties),
                "label": node_label(properties),
                "type": node_type(labels),
                "labels": labels,
                "properties": properties,
            }
        )

    edges = []
    for index, rel in enumerate(rel_rows, start=1):
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        rel_type = clean_text(rel.get("relType"), "REL")
        edges.append(
            {
                "id": f"{safe_filename(src)}__{safe_filename(rel_type)}__{safe_filename(dst)}__{index}",
                "source": src,
                "target": dst,
                "label": rel_type,
                "type": rel_type,
                "properties": rel.get("relProps") or {},
            }
        )
    return {
        "graphId": graph.get("graphId"),
        "title": graph.get("title"),
        "description": graph.get("description"),
        "nodes": nodes,
        "edges": edges,
    }


def build_internal_interactive_graph_payload(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> dict:
    nodes_map = build_viz_node_map(node_rows, rel_rows)
    device_nodes = [
        node for node in nodes_map.values()
        if "VizInternalDevice" in node.get("labels", []) or "VizInternalAttackerDevice" in node.get("labels", [])
    ]
    service_nodes = [
        node for node in nodes_map.values()
        if "VizInternalService" in node.get("labels", [])
    ]
    service_bytes = defaultdict(float)
    for rel in rel_rows:
        service_bytes[node_key(rel.get("target") or {})] += as_float((rel.get("relProps") or {}).get("totalBytes"))
    device_nodes = sorted(device_nodes, key=lambda node: (clean_text((node.get("properties") or {}).get("role")), node_label(node.get("properties") or {})))
    service_nodes = sorted(service_nodes, key=lambda node: (-service_bytes.get(node["id"], 0), node_label(node.get("properties") or {})))

    top_y = 110
    row_count = max(len(device_nodes), len(service_nodes), 1)
    gap = max(72, min(105, 560 / max(row_count - 1, 1)))
    positions = {}
    for index, node in enumerate(device_nodes):
        positions[node["id"]] = {"x": 120, "y": top_y + index * gap}
    for index, node in enumerate(service_nodes):
        positions[node["id"]] = {"x": 650, "y": top_y + index * gap}

    nodes = []
    for node in device_nodes + service_nodes:
        properties = node.get("properties") or {}
        labels = node.get("labels") or []
        pos = positions.get(node["id"], {"x": 0, "y": 0})
        nodes.append(
            {
                "id": node_key(properties),
                "label": node_label(properties),
                "displayLabel": clean_text(properties.get("displayLabel") or node_label(properties)),
                "nodeKind": clean_text(properties.get("nodeKind")),
                "color": clean_text(properties.get("nodeColor") or properties.get("color") or node_color(labels)),
                "tooltip": clean_text(properties.get("tooltip") or properties.get("title") or node_label(properties)),
                "type": node_type(labels),
                "labels": labels,
                "x": pos["x"],
                "y": pos["y"],
                "fixed": True,
                "properties": properties,
            }
        )

    edges = []
    for index, rel in enumerate(rel_rows, start=1):
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        props = rel.get("relProps") or {}
        label = clean_text(props.get("displayLabel") or props.get("totalBytesHuman") or props.get("caption") or "")
        edges.append(
            {
                "id": f"{safe_filename(src)}__internal__{safe_filename(dst)}__{index}",
                "source": src,
                "target": dst,
                "label": label,
                "displayLabel": label,
                "tooltip": clean_text(props.get("tooltip") or props.get("title") or label),
                "width": edge_width(rel),
                "totalBytes": as_int(props.get("totalBytes")),
                "flows": as_int(props.get("flows")),
                "windows": as_int(props.get("windows")),
                "type": clean_text(rel.get("relType"), "VIZ_CONSUMES_INTERNAL"),
                "properties": props,
            }
        )
    return {
        "graphId": graph.get("graphId"),
        "title": graph.get("title"),
        "description": graph.get("description"),
        "layout": "bipartite_internal",
        "nodes": nodes,
        "edges": edges,
    }


def build_scenario_interactive_graph_payload(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> dict:
    nodes_map = build_viz_node_map(node_rows, rel_rows)
    nodes_by_zone = defaultdict(list)
    for node in nodes_map.values():
        props = node.get("properties") or {}
        network = clean_text(props.get("network"), "unknown").lower()
        nodes_by_zone[network].append(node)
    for zone in nodes_by_zone:
        nodes_by_zone[zone].sort(
            key=lambda node: (
                0 if "VizScenarioAttackerDevice" in node.get("labels", []) else 1,
                0 if "VizScenarioDevice" in node.get("labels", []) else 1,
                clean_text((node.get("properties") or {}).get("role")),
                node_label(node.get("properties") or {}),
            )
        )

    x_by_zone = {"internet": 120, "firewall": 340, "dmz": 560, "intranet": 800, "unknown": 1020}
    positions = {}
    for zone, items in nodes_by_zone.items():
        gap = max(68, min(96, 640 / max(len(items) - 1, 1)))
        for index, node in enumerate(items):
            positions[node["id"]] = {
                "x": x_by_zone.get(zone, x_by_zone["unknown"]),
                "y": 115 + index * gap,
            }

    nodes = []
    for node in sorted(nodes_map.values(), key=lambda item: (scenario_zone_order((item.get("properties") or {}).get("network")), node_label(item.get("properties") or {}))):
        properties = node.get("properties") or {}
        labels = node.get("labels") or []
        pos = positions.get(node["id"], {"x": 0, "y": 0})
        nodes.append(
            {
                "id": node_key(properties),
                "label": node_label(properties),
                "displayLabel": clean_text(properties.get("displayLabel") or node_label(properties)),
                "nodeKind": clean_text(properties.get("nodeKind")),
                "network": clean_text(properties.get("network"), "unknown"),
                "color": clean_text(properties.get("nodeColor") or properties.get("color") or node_color(labels)),
                "tooltip": clean_text(properties.get("tooltip") or properties.get("title") or node_label(properties)),
                "type": node_type(labels),
                "labels": labels,
                "x": pos["x"],
                "y": pos["y"],
                "fixed": True,
                "shape": "rect" if "VizScenarioService" in labels else "circle",
                "properties": properties,
            }
        )

    edges = []
    for index, rel in enumerate(rel_rows, start=1):
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        props = rel.get("relProps") or {}
        label = clean_text(props.get("displayLabel") or props.get("caption") or props.get("totalBytesHuman") or props.get("flows") or "")
        edges.append(
            {
                "id": f"{safe_filename(src)}__scenario__{safe_filename(dst)}__{index}",
                "source": src,
                "target": dst,
                "label": label,
                "displayLabel": label,
                "tooltip": clean_text(props.get("tooltip") or props.get("title") or label),
                "width": scenario_edge_width(rel),
                "color": scenario_edge_color(rel),
                "totalBytes": as_int(props.get("totalBytes")),
                "flows": as_int(props.get("flows")),
                "windows": as_int(props.get("windows")),
                "type": clean_text(rel.get("relType"), "VIZ_SCENARIO_COMMUNICATES"),
                "properties": props,
            }
        )
    return {
        "graphId": graph.get("graphId"),
        "title": graph.get("title"),
        "description": graph.get("description"),
        "layout": "scenario_columns",
        "nodes": nodes,
        "edges": edges,
    }


def generate_interactive_graphs(session, data: dict) -> dict:
    INTERACTIVE_GRAPHS_DIR.mkdir(parents=True, exist_ok=True)
    graphs = []
    graph_paths = []
    for graph in data.get("visualGraphs", []):
        graph_id = clean_text(graph.get("graphId"))
        if not graph_id:
            continue
        node_rows, rel_rows = fetch_viz_graph_detail(session, graph_id)
        if not node_rows and not rel_rows:
            continue
        payload = build_interactive_graph_payload(graph, node_rows, rel_rows)
        filename = safe_filename(graph_id)
        if filename.startswith("viz_scenario_"):
            filename = filename.removeprefix("viz_")
        path = INTERACTIVE_GRAPHS_DIR / f"{filename}.json"
        write_json(path, payload)
        rel_path = path.relative_to(OUTPUT_DIR).as_posix()
        graph["interactiveJsonPath"] = str(path)
        graph["relativeInteractiveJsonPath"] = rel_path
        graph["interactiveJsonExists"] = path.exists() and path.stat().st_size > 0
        graphs.append(payload)
        graph_paths.append(str(path))

    # La página vacía también debe generarse en una primera ejecución.
    write_text(REPORT_INTERACTIVE_HTML, build_interactive_html(graphs, graph_paths, data.get("modelComparison")))

    summary = {
        "reportInteractiveHtml": str(REPORT_INTERACTIVE_HTML),
        "interactiveGraphsGenerated": len(graph_paths),
        "internalCommunicationInteractiveGraphsGenerated": sum(
            1 for graph in data.get("visualGraphs", [])
            if clean_text(graph.get("graphId")).startswith("viz_internal_")
            and graph.get("interactiveJsonExists")
        ),
        "scenarioCommunicationInteractiveGraphsGenerated": sum(
            1 for graph in data.get("visualGraphs", [])
            if clean_text(graph.get("graphId")).startswith("viz_scenario_")
            and graph.get("interactiveJsonExists")
        ),
        "interactiveGraphPaths": graph_paths,
        "interactiveReportGenerated": REPORT_INTERACTIVE_HTML.exists() and REPORT_INTERACTIVE_HTML.stat().st_size > 0,
    }
    data["interactiveSummary"] = summary
    return summary
