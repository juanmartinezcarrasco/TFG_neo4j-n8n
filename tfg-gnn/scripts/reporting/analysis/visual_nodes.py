"""Atributos de presentación, posiciones y componentes de los grafos."""

from __future__ import annotations

import html
import math

from scripts.reporting.analysis.formatting import (
    clean_text,
    safe_filename,
    truncate_text,
    wrap_text,
)


def node_key(properties: dict) -> str:
    return clean_text(properties.get("id") or properties.get("label") or properties.get("graphId") or "node")


def node_label(properties: dict) -> str:
    return clean_text(properties.get("displayLabel") or properties.get("label") or properties.get("id") or "Nodo")


def node_type(labels: list[str]) -> str:
    ordered = [
        "VizInternalAttackerDevice",
        "VizInternalDevice",
        "VizInternalService",
        "VizScenarioAttackerDevice",
        "VizScenarioDevice",
        "VizScenarioService",
        "VizPhase",
        "VizIp",
        "VizService",
        "VizCase",
        "VizWindow",
        "VizNode",
    ]
    for label in ordered:
        if label in labels:
            return label
    return labels[0] if labels else "VizNode"


def node_color(labels: list[str]) -> str:
    if "VizInternalAttackerDevice" in labels:
        return "#ef4444"
    if "VizInternalDevice" in labels:
        return "#facc15"
    if "VizInternalService" in labels:
        return "#3b82f6"
    if "VizScenarioAttackerDevice" in labels:
        return "#E53935"
    if "VizScenarioDevice" in labels:
        return "#90A4AE"
    if "VizScenarioService" in labels:
        return "#90A4AE"
    if "VizZone" in labels:
        return "#a7f3d0"
    if "VizPhase" in labels:
        return "#ffb3a7"
    if "VizIp" in labels:
        return "#f6ad55"
    if "VizService" in labels:
        return "#f6e05e"
    if "VizCase" in labels:
        return "#c4b5fd"
    if "VizWindow" in labels:
        return "#d8b4fe"
    return "#bfdbfe" if "VizNode" in labels else "#e2e8f0"


def node_metric_lines(properties: dict, max_lines: int = 3) -> list[str]:
    candidates = []
    for key, label in [
        ("anomalyCount", "anom"),
        ("maxScore", "maxScore"),
        ("score", "score"),
        ("timeRange", "time"),
        ("windowId", "window"),
        ("windows", "windows"),
        ("phase", "phase"),
        ("role", "role"),
        ("serviceId", "svc"),
        ("port", "port"),
        ("proto", "proto"),
        ("totalBytesHuman", "bytes"),
        ("flows", "flows"),
    ]:
        value = properties.get(key)
        if value in (None, "", []):
            continue
        if isinstance(value, list):
            text = f"{label}: {len(value)}"
        else:
            text = f"{label}: {truncate_text(value, 28)}"
        candidates.append(text)
    return candidates[:max_lines]


def svg_text_block(x: float, y: float, lines: list[str], *, font_size: int, fill: str = "#102a43", anchor: str = "middle") -> str:
    rendered = []
    for index, line in enumerate(lines):
        rendered.append(
            f'<text x="{x:.1f}" y="{y + index * (font_size + 3):.1f}" text-anchor="{anchor}" '
            f'font-size="{font_size}" fill="{fill}">{html.escape(clean_text(line))}</text>'
        )
    return "".join(rendered)


def svg_node(node_id: str, properties: dict, labels: list[str], x: float, y: float) -> str:
    color = clean_text(properties.get("nodeColor"), "") or node_color(labels)
    title_lines = wrap_text(node_label(properties), max_chars=20, max_lines=3)
    metrics = node_metric_lines(properties, max_lines=3)
    radius = 58 if len(title_lines) + len(metrics) <= 4 else 66
    body = [
        f'<g id="{html.escape(safe_filename(node_id))}">',
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}" stroke="#334e68" stroke-width="1.5"/>',
        f'<text x="{x:.1f}" y="{y - radius + 16:.1f}" text-anchor="middle" font-size="10" fill="#52606d">{html.escape(node_type(labels))}</text>',
        svg_text_block(x, y - 18, title_lines, font_size=12, fill="#102a43"),
    ]
    if metrics:
        body.append(svg_text_block(x, y + 18, wrap_text(" | ".join(metrics), max_chars=26, max_lines=2), font_size=10, fill="#334e68"))
    body.append("</g>")
    return "".join(body)


def svg_header(title: str, description: str, graph_id: str, node_count: int, rel_count: int, truncated: bool) -> str:
    lines = [
        f'<text x="32" y="34" font-size="22" font-weight="700" fill="#102a43">{html.escape(truncate_text(title, 100))}</text>',
        f'<text x="32" y="58" font-size="13" fill="#52606d">{html.escape(truncate_text(description, 135))}</text>',
        f'<text x="32" y="80" font-size="12" fill="#65758b">graphId={html.escape(graph_id)} · nodos={node_count} · relaciones={rel_count} · vista visual resumida para explicación</text>',
    ]
    if truncated:
        lines.append('<text x="32" y="100" font-size="12" fill="#9f3412">Vista resumida: se muestran los nodos/relaciones principales.</text>')
    return "".join(lines)


def build_viz_node_map(node_rows: list[dict], rel_rows: list[dict]) -> dict[str, dict]:
    nodes = {}
    for row in node_rows:
        properties = row.get("node") or {}
        key = node_key(properties)
        nodes[key] = {"id": key, "properties": properties, "labels": row.get("labels") or []}
    for rel in rel_rows:
        for prop_key, label_key in [("source", "sourceLabels"), ("target", "targetLabels")]:
            properties = rel.get(prop_key) or {}
            key = node_key(properties)
            nodes.setdefault(key, {"id": key, "properties": properties, "labels": rel.get(label_key) or []})
    return nodes


def node_sort_key(node: dict):
    props = node["properties"]
    order_value = props.get("order")
    if order_value is not None:
        try:
            return (0, float(order_value), node_label(props))
        except (TypeError, ValueError):
            return (0, clean_text(order_value), node_label(props))
    return (1, node_label(props), node_key(props))


def build_timeline_positions(nodes: list[dict], width: int, y: int) -> dict[str, tuple[float, float]]:
    ordered = sorted(nodes, key=node_sort_key)
    if not ordered:
        return {}
    usable = width - 180
    gap = usable / max(len(ordered) - 1, 1)
    return {node["id"]: (90 + index * gap, y) for index, node in enumerate(ordered)}


def connected_components(node_ids: set[str], rels: list[dict]) -> list[list[str]]:
    adjacency = {node_id: set() for node_id in node_ids}
    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src in adjacency and dst in adjacency:
            adjacency[src].add(dst)
            adjacency[dst].add(src)
    seen = set()
    components = []
    for node_id in sorted(node_ids):
        if node_id in seen:
            continue
        stack = [node_id]
        seen.add(node_id)
        component = []
        while stack:
            current = stack.pop()
            component.append(current)
            for nxt in adjacency[current]:
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        components.append(component)
    return sorted(components, key=len, reverse=True)


def build_radial_positions(nodes: list[dict], rels: list[dict], width: int, height: int) -> dict[str, tuple[float, float]]:
    node_ids = {node["id"] for node in nodes}
    degree = {node_id: 0 for node_id in node_ids}
    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src in degree:
            degree[src] += 1
        if dst in degree:
            degree[dst] += 1
    components = connected_components(node_ids, rels) or [list(node_ids)]
    columns = min(2, max(1, len(components)))
    rows = math.ceil(len(components) / columns)
    cell_w = width / columns
    cell_h = max(240, (height - 130) / rows)
    positions = {}
    for index, component in enumerate(components):
        col = index % columns
        row = index // columns
        center_x = cell_w * col + cell_w / 2
        center_y = 140 + cell_h * row + cell_h / 2
        ranked = sorted(component, key=lambda item: (-degree.get(item, 0), item))
        center = ranked[0]
        positions[center] = (center_x, center_y)
        outer = ranked[1:]
        radius = min(cell_w, cell_h) * 0.35 if outer else 0
        for outer_index, node_id in enumerate(outer):
            angle = (2 * math.pi * outer_index) / max(len(outer), 1)
            positions[node_id] = (center_x + radius * math.cos(angle), center_y + radius * math.sin(angle))
    return positions


def select_viz_graph_subset(nodes: dict[str, dict], rels: list[dict], max_nodes: int = 30, max_rels: int = 40) -> tuple[list[dict], list[dict], bool]:
    degree = {node_id: 0 for node_id in nodes}
    for rel in rels:
        src = node_key(rel.get("source") or {})
        dst = node_key(rel.get("target") or {})
        if src in degree:
            degree[src] += 1
        if dst in degree:
            degree[dst] += 1
    ranked_nodes = sorted(nodes.values(), key=lambda node: (-degree.get(node["id"], 0), node_label(node["properties"])))
    selected_nodes = ranked_nodes[:max_nodes]
    selected_ids = {node["id"] for node in selected_nodes}
    selected_rels = [
        rel
        for rel in rels
        if node_key(rel.get("source") or {}) in selected_ids and node_key(rel.get("target") or {}) in selected_ids
    ][:max_rels]
    truncated = len(ranked_nodes) > max_nodes or len(rels) > max_rels
    return selected_nodes, selected_rels, truncated
