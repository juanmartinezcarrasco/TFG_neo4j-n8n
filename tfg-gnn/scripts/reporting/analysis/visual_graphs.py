"""Representación SVG de las vistas por zonas y por servicios."""

from __future__ import annotations

import html
import math
from collections import defaultdict

from scripts.reporting.analysis.files import write_text
from scripts.reporting.analysis.formatting import (
    as_float,
    as_int,
    clean_text,
    relative_figure_path,
    safe_filename,
    truncate_text,
    visual_graph_svg_filename,
    wrap_text,
)
from scripts.reporting.analysis.settings import FIGURES_DIR
from scripts.reporting.analysis.timeline import fetch_viz_graph_detail
from scripts.reporting.analysis.visual_nodes import (
    build_radial_positions,
    build_timeline_positions,
    build_viz_node_map,
    node_color,
    node_key,
    node_label,
    select_viz_graph_subset,
    svg_header,
    svg_node,
)


def render_viz_graph_svg(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> str:
    graph_id = clean_text(graph.get("graphId"), "viz_graph")
    if graph_id.startswith("viz_internal_"):
        return render_internal_bipartite_svg(graph, node_rows, rel_rows)
    if graph_id.startswith("viz_scenario_"):
        return render_scenario_columns_svg(graph, node_rows, rel_rows)

    title = clean_text(graph.get("title"), graph_id)
    description = clean_text(graph.get("description"), "Grafo visual generado desde Neo4j.")
    nodes_map = build_viz_node_map(node_rows, rel_rows)
    all_rels = rel_rows
    is_timeline = "timeline" in graph_id.lower() or any(rel.get("relType") == "NEXT_PHASE" for rel in all_rels)
    nodes, rels, truncated = select_viz_graph_subset(nodes_map, all_rels, max_nodes=30, max_rels=40)

    if is_timeline:
        width = max(960, 180 + max(len(nodes), 1) * 150)
        height = 420
        positions = build_timeline_positions(nodes, width, y=235)
    else:
        width = 1100
        height = 760 if len(nodes) > 10 else 620
        positions = build_radial_positions(nodes, rels, width, height)

    rel_label_visible = len(rels) <= 15
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#52606d"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        svg_header(title, description, graph_id, len(nodes_map), len(all_rels), truncated),
    ]
    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src not in positions or dst not in positions:
            continue
        x1, y1 = positions[src]
        x2, y2 = positions[dst]
        svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#52606d" stroke-width="1.4" marker-end="url(#arrow)" opacity="0.75"/>'
        )
        if rel_label_visible:
            label = truncate_text(rel.get("relType"), 22)
            svg_parts.append(
                f'<text x="{((x1 + x2) / 2):.1f}" y="{((y1 + y2) / 2 - 6):.1f}" text-anchor="middle" font-size="10" fill="#334e68">{html.escape(label)}</text>'
            )
    for node in nodes:
        x, y = positions.get(node["id"], (width / 2, height / 2))
        svg_parts.append(svg_node(node["id"], node["properties"], node["labels"], x, y))
    svg_parts.append("</svg>")
    return "".join(svg_parts)


def internal_svg_title(graph: dict) -> str:
    graph_id = clean_text(graph.get("graphId"))
    titles = {
        "viz_internal_employees_before_attack": "Empleados internos - antes del ataque",
        "viz_internal_employees_during_attack": "Empleados internos - durante el ataque",
        "viz_internal_employees_full_dataset": "Empleados internos - dataset completo",
        "viz_internal_enterprise_before_attack": "Red interna completa - antes del ataque",
        "viz_internal_enterprise_during_attack": "Red interna completa - durante el ataque",
        "viz_internal_enterprise_full_dataset": "Red interna completa - dataset completo",
    }
    return titles.get(graph_id, clean_text(graph.get("title"), graph_id))


def edge_label(rel: dict) -> str:
    props = rel.get("relProps") or {}
    return clean_text(
        props.get("displayLabel")
        or props.get("label")
        or props.get("caption")
        or props.get("totalBytesHuman")
        or rel.get("relType"),
        "",
    )


def edge_width(rel: dict) -> float:
    props = rel.get("relProps") or {}
    total_bytes = max(as_float(props.get("totalBytes")), 1.0)
    width = 1.5 + min(5.0, math.log10(total_bytes + 1) * 0.8)
    if props.get("newDuringAttack") or as_int(props.get("anomalyCount")) > 0:
        width += 1.2
    return min(8.0, max(2.0, width))


def render_internal_bipartite_svg(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> str:
    graph_id = clean_text(graph.get("graphId"), "viz_internal")
    title = internal_svg_title(graph)
    description = clean_text(graph.get("description"), "Mapa interno agregado.")
    nodes_map = build_viz_node_map(node_rows, rel_rows)
    device_nodes = [
        node for node in nodes_map.values()
        if "VizInternalDevice" in node.get("labels", []) or "VizInternalAttackerDevice" in node.get("labels", [])
    ]
    service_nodes = [
        node for node in nodes_map.values()
        if "VizInternalService" in node.get("labels", [])
    ]

    rels = sorted(
        rel_rows,
        key=lambda rel: -as_float((rel.get("relProps") or {}).get("totalBytes")),
    )
    service_bytes = defaultdict(float)
    for rel in rels:
        service_bytes[node_key(rel.get("target") or {})] += as_float((rel.get("relProps") or {}).get("totalBytes"))
    device_nodes = sorted(device_nodes, key=lambda node: (clean_text((node.get("properties") or {}).get("role")), node_label(node.get("properties") or {})))
    service_nodes = sorted(service_nodes, key=lambda node: (-service_bytes.get(node["id"], 0), node_label(node.get("properties") or {})))

    row_count = max(len(device_nodes), len(service_nodes), 1)
    width = 980
    height = max(520, 170 + row_count * 86)
    device_x = 150
    service_x = 760
    top_y = 155
    usable_h = max(120, height - 230)
    device_gap = usable_h / max(len(device_nodes) - 1, 1)
    service_gap = usable_h / max(len(service_nodes) - 1, 1)
    positions = {}
    for index, node in enumerate(device_nodes):
        positions[node["id"]] = (device_x, top_y + index * device_gap)
    for index, node in enumerate(service_nodes):
        positions[node["id"]] = (service_x, top_y + index * service_gap)

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><marker id="arrow-internal" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#6b7280"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="34" font-size="22" font-weight="700" fill="#102a43">{html.escape(truncate_text(title, 100))}</text>',
        f'<text x="32" y="58" font-size="13" fill="#52606d">{html.escape(truncate_text(description, 135))}</text>',
        f'<text x="32" y="80" font-size="12" fill="#65758b">graphId={html.escape(graph_id)} · devices={len(device_nodes)} · services={len(service_nodes)} · relaciones={len(rels)} · layout bipartito agregado</text>',
        '<rect x="32" y="96" width="18" height="18" rx="9" fill="#FFD84A" stroke="#9A7A00"/>',
        '<text x="58" y="110" font-size="12" fill="#334e68">Device interno</text>',
        '<rect x="180" y="96" width="18" height="18" rx="9" fill="#E53935" stroke="#8B0000"/>',
        '<text x="206" y="110" font-size="12" fill="#334e68">Device interno con actividad atacante</text>',
        '<rect x="450" y="96" width="18" height="18" rx="9" fill="#2196F3" stroke="#0D47A1"/>',
        '<text x="476" y="110" font-size="12" fill="#334e68">Service interno</text>',
    ]

    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src not in positions or dst not in positions:
            continue
        x1, y1 = positions[src]
        x2, y2 = positions[dst]
        props = rel.get("relProps") or {}
        stroke = "#d97706" if props.get("newDuringAttack") or as_int(props.get("anomalyCount")) > 0 else "#9ca3af"
        width_value = edge_width(rel)
        label = edge_label(rel)
        svg_parts.append(
            f'<line x1="{x1 + 58:.1f}" y1="{y1:.1f}" x2="{x2 - 70:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width_value:.1f}" marker-end="url(#arrow-internal)" opacity="0.82"/>'
        )
        label_x = (x1 + x2) / 2
        label_y = (y1 + y2) / 2 - 8
        svg_parts.append(
            f'<rect x="{label_x - 44:.1f}" y="{label_y - 15:.1f}" width="88" height="20" rx="4" fill="#ffffff" stroke="#e5e7eb"/>'
            f'<text x="{label_x:.1f}" y="{label_y:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="#334e68">{html.escape(truncate_text(label, 16))}</text>'
        )

    def render_internal_node(node: dict):
        props = node.get("properties") or {}
        labels = node.get("labels") or []
        x, y = positions.get(node["id"], (width / 2, height / 2))
        is_service = "VizInternalService" in labels
        is_attacker = "VizInternalAttackerDevice" in labels
        fill = props.get("nodeColor") or ("#2196F3" if is_service else ("#E53935" if is_attacker else "#FFD84A"))
        stroke = "#0D47A1" if is_service else ("#8B0000" if is_attacker else "#9A7A00")
        text_fill = "#ffffff" if is_service or is_attacker else "#000000"
        radius = 54 if not is_service else 62
        svg = [
            f'<g id="{html.escape(safe_filename(node["id"]))}">',
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>',
        ]
        caption = clean_text(props.get("caption") or node_label(props))
        lines = wrap_text(caption, max_chars=24 if is_service else 18, max_lines=3)
        start_y = y - (len(lines) - 1) * 8
        for index, line in enumerate(lines):
            svg.append(
                f'<text x="{x:.1f}" y="{start_y + index * 16:.1f}" text-anchor="middle" font-size="12" font-weight="700" fill="{text_fill}">{html.escape(line)}</text>'
            )
        svg.append("</g>")
        return "".join(svg)

    for node in device_nodes:
        svg_parts.append(render_internal_node(node))
    for node in service_nodes:
        svg_parts.append(render_internal_node(node))
    svg_parts.append("</svg>")
    return "".join(svg_parts)


def scenario_zone_order(network: str) -> int:
    order = {"internet": 0, "firewall": 1, "dmz": 2, "intranet": 3}
    return order.get(clean_text(network, "unknown").lower(), 4)


def scenario_edge_width(rel: dict) -> float:
    props = rel.get("relProps") or {}
    total_bytes = max(as_float(props.get("totalBytes")), 0.0)
    flows = max(as_float(props.get("flows")), 1.0)
    basis = total_bytes if total_bytes > 0 else flows * 256
    width = 1.4 + min(5.2, math.log10(basis + 1) * 0.72)
    if as_int(props.get("attackerFlows")) > 0 or as_int(props.get("maliciousFlows")) > 0 or as_int(props.get("anomalyCount")) > 0:
        width += 1.3
    if props.get("newDuringAttack"):
        width += 0.8
    return min(8.5, max(2.0, width))


def scenario_edge_color(rel: dict) -> str:
    props = rel.get("relProps") or {}
    if as_int(props.get("attackerFlows")) > 0 or as_int(props.get("maliciousFlows")) > 0 or as_int(props.get("anomalyCount")) > 0:
        return "#E53935"
    if props.get("newDuringAttack"):
        return "#FB8C00"
    return "#B0B0B0"


def render_scenario_columns_svg(graph: dict, node_rows: list[dict], rel_rows: list[dict]) -> str:
    graph_id = clean_text(graph.get("graphId"), "viz_scenario")
    title = clean_text(graph.get("title"), graph_id)
    description = clean_text(graph.get("description"), "Mapa del escenario conocido.")
    nodes_map = build_viz_node_map(node_rows, rel_rows)
    nodes = sorted(
        nodes_map.values(),
        key=lambda node: (
            scenario_zone_order((node.get("properties") or {}).get("network")),
            0 if "VizScenarioAttackerDevice" in node.get("labels", []) else 1,
            clean_text((node.get("properties") or {}).get("role")),
            node_label(node.get("properties") or {}),
        ),
    )
    rels = sorted(
        rel_rows,
        key=lambda rel: (
            -as_int((rel.get("relProps") or {}).get("attackerFlows")),
            -as_int((rel.get("relProps") or {}).get("maliciousFlows")),
            -as_int((rel.get("relProps") or {}).get("anomalyCount")),
            -as_float((rel.get("relProps") or {}).get("totalBytes")),
            -as_int((rel.get("relProps") or {}).get("flows")),
        ),
    )
    zones = ["internet", "firewall", "dmz", "intranet"]
    zone_nodes = {zone: [] for zone in zones}
    zone_nodes["unknown"] = []
    for node in nodes:
        network = clean_text((node.get("properties") or {}).get("network"), "unknown").lower()
        zone_nodes.setdefault(network if network in zone_nodes else "unknown", []).append(node)

    max_rows = max([len(items) for items in zone_nodes.values()] + [1])
    width = 1160
    height = max(620, 180 + max_rows * 74)
    x_by_zone = {"internet": 140, "firewall": 380, "dmz": 620, "intranet": 900, "unknown": 1050}
    y_top = 170
    positions = {}
    for zone, items in zone_nodes.items():
        gap = max(62, min(88, (height - 240) / max(len(items) - 1, 1)))
        for index, node in enumerate(items):
            positions[node["id"]] = (x_by_zone.get(zone, 1050), y_top + index * gap)

    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<defs><marker id="arrow-scenario" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#6b7280"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="34" font-size="22" font-weight="700" fill="#102a43">{html.escape(truncate_text(title, 100))}</text>',
        f'<text x="32" y="58" font-size="13" fill="#52606d">{html.escape(truncate_text(description, 135))}</text>',
        f'<text x="32" y="80" font-size="12" fill="#65758b">graphId={html.escape(graph_id)} · nodos={len(nodes)} · relaciones={len(rels)} · layout por zonas del escenario</text>',
    ]
    legend = [
        ("Attacker", "#E53935"),
        ("Internet conocido", "#90A4AE"),
        ("Firewall", "#FB8C00"),
        ("DMZ", "#AB47BC"),
        ("Intranet", "#FFD84A"),
        ("Edge anómala", "#E53935"),
        ("Edge nueva", "#FB8C00"),
    ]
    lx = 32
    for label, color in legend:
        svg_parts.append(f'<rect x="{lx}" y="98" width="18" height="18" rx="5" fill="{color}" stroke="#334e68"/>')
        svg_parts.append(f'<text x="{lx + 24}" y="112" font-size="12" fill="#334e68">{html.escape(label)}</text>')
        lx += max(92, len(label) * 8 + 42)
    for zone, x in x_by_zone.items():
        if zone == "unknown" and not zone_nodes.get(zone):
            continue
        svg_parts.append(f'<text x="{x}" y="145" text-anchor="middle" font-size="13" font-weight="700" fill="#334e68">{html.escape(zone.upper())}</text>')

    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src not in positions or dst not in positions:
            continue
        x1, y1 = positions[src]
        x2, y2 = positions[dst]
        stroke = scenario_edge_color(rel)
        label = edge_label(rel)
        width_value = scenario_edge_width(rel)
        svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width_value:.1f}" marker-end="url(#arrow-scenario)" opacity="0.75"/>'
        )
        if len(rels) <= 35 or scenario_edge_color(rel) != "#B0B0B0":
            label_x = (x1 + x2) / 2
            label_y = (y1 + y2) / 2 - 6
            svg_parts.append(
                f'<rect x="{label_x - 48:.1f}" y="{label_y - 15:.1f}" width="96" height="20" rx="4" fill="#ffffff" stroke="#e5e7eb" opacity="0.92"/>'
                f'<text x="{label_x:.1f}" y="{label_y:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="#334e68">{html.escape(truncate_text(label, 18))}</text>'
            )

    for node in nodes:
        props = node.get("properties") or {}
        labels = node.get("labels") or []
        x, y = positions.get(node["id"], (width / 2, height / 2))
        is_service = "VizScenarioService" in labels
        is_attacker = "VizScenarioAttackerDevice" in labels
        fill = clean_text(props.get("nodeColor") or props.get("color") or node_color(labels), "#90A4AE")
        stroke = "#0D47A1" if is_service else ("#8B0000" if is_attacker else "#334e68")
        text_fill = "#ffffff" if is_service or is_attacker or fill in {"#AB47BC", "#E53935", "#FB8C00"} else "#102a43"
        caption = clean_text(props.get("caption") or props.get("displayLabel") or node_label(props))
        lines = wrap_text(caption, max_chars=22 if is_service else 18, max_lines=3)
        if is_service:
            w = 150
            h = 62
            svg_parts.append(
                f'<rect x="{x - w/2:.1f}" y="{y - h/2:.1f}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            )
        else:
            radius = 48 if not is_attacker else 56
            svg_parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            )
        start_y = y - (len(lines) - 1) * 8
        for index, line in enumerate(lines):
            svg_parts.append(
                f'<text x="{x:.1f}" y="{start_y + index * 16:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{text_fill}">{html.escape(line)}</text>'
            )
    svg_parts.append("</svg>")
    return "".join(svg_parts)


def generate_viz_graph_svgs(session, data: dict) -> dict:
    visual_paths = []
    for graph in data.get("visualGraphs", []):
        graph_id = clean_text(graph.get("graphId"))
        if not graph_id:
            continue
        node_rows, rel_rows = fetch_viz_graph_detail(session, graph_id)
        if not node_rows and not rel_rows:
            graph.update({"svgPath": "", "relativeSvgPath": "", "svgExists": False})
            continue
        filename = visual_graph_svg_filename(graph_id)
        path = FIGURES_DIR / filename
        svg = render_viz_graph_svg(graph, node_rows, rel_rows)
        write_text(path, svg)
        graph.update(
            {
                "nodes": as_int(graph.get("nodes") or len(node_rows)),
                "relationships": as_int(graph.get("relationships") or len(rel_rows)),
                "svgPath": str(path),
                "relativeSvgPath": relative_figure_path(path),
                "svgExists": path.exists() and path.stat().st_size > 0,
            }
        )
        if graph["svgExists"]:
            visual_paths.append(str(path))
    return {
        "visualGraphFiguresGenerated": len(visual_paths),
        "visualGraphFigurePaths": visual_paths,
    }
