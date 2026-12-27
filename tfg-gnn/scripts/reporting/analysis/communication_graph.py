"""Selección y dibujo de relaciones entre orígenes y servicios."""

from __future__ import annotations

import html
import math

from scripts.reporting.analysis.formatting import (
    as_float,
    as_int,
    clean_text,
    truncate_text,
    wrap_text,
)
from scripts.reporting.analysis.networks import (
    SUBNET_GROUPS,
    communication_node_id,
    service_label_from_row,
    subnet_prefix_label,
    subnet_title,
)


def build_informe_graph_specs(edges: list[dict]) -> list[dict]:
    specs = [
        {
            "graphId": "confirmed_communications_general",
            "title": "Comunicaciones reales entre subredes conocidas",
            "description": "Relaciones Device -> Service con bytes > 0. Las etiquetas de relación muestran bytes agregados.",
            "mode": "general",
            "group": "",
            "highlightAnomalies": False,
            "maxEdges": 90,
        },
        {
            "graphId": "confirmed_communications_general_gnn_v2",
            "title": "Comunicaciones reales con anomalías GNN v2",
            "description": "Mismo mapa general; las relaciones rojas tienen al menos una observación marcada como anómala por pyg_gnn_v2.",
            "mode": "general",
            "group": "",
            "highlightAnomalies": True,
            "maxEdges": 90,
        },
    ]
    for group in SUBNET_GROUPS:
        specs.append(
            {
                "graphId": f"confirmed_communications_{group['key']}",
                "title": f"Comunicaciones reales - {group['title']}",
                "description": f"Servicios consumidos desde {group['title']} ({subnet_prefix_label(group['key'])}) con bytes > 0.",
                "mode": "subnet",
                "group": group["key"],
                "highlightAnomalies": True,
                "maxEdges": 80,
            }
        )
    for spec in specs:
        selected = select_informe_graph_edges(
            edges,
            group=spec["group"],
            highlight_anomalies=spec["highlightAnomalies"],
            max_edges=spec["maxEdges"],
        )
        spec["candidateEdges"] = len([
            row for row in edges
            if not spec["group"] or row["sourceGroup"] == spec["group"]
        ])
        spec["selectedEdges"] = len(selected)
        spec["nodes"] = count_informe_graph_nodes(selected)
        spec["edges"] = selected
        spec["svg"] = render_informe_graph_svg(spec, selected)
    return specs


def select_informe_graph_edges(edges: list[dict], group: str, highlight_anomalies: bool, max_edges: int) -> list[dict]:
    filtered = [
        row for row in edges
        if (not group or row["sourceGroup"] == group)
        and row["sourceGroup"] != "other"
        and row["serviceGroup"] != "other"
    ]
    anomaly_rows = [
        row for row in filtered
        if row.get("pygV2Anomaly")
    ]
    selected = {}
    if highlight_anomalies:
        for row in sorted(anomaly_rows, key=lambda item: (as_float(item.get("maxPygV2Score")), as_float(item.get("bytes"))), reverse=True):
            selected.setdefault(row["relationKey"], row)
            if len(selected) >= max_edges:
                break
    for row in sorted(filtered, key=lambda item: (as_float(item.get("bytes")), as_float(item.get("maxPygV2Score"))), reverse=True):
        selected.setdefault(row["relationKey"], row)
        if len(selected) >= max_edges:
            break
    return list(selected.values())


def count_informe_graph_nodes(edges: list[dict]) -> int:
    node_ids = set()
    for row in edges:
        node_ids.add(communication_node_id("device", row.get("srcIp")))
        node_ids.add(communication_node_id("service", row.get("serviceId")))
    return len(node_ids)


def informe_edge_width(row: dict) -> float:
    total_bytes = max(as_float(row.get("bytes")), 1.0)
    return max(1.6, min(7.5, 1.2 + math.log10(total_bytes + 1) * 0.72))


def informe_node_label(node: dict) -> str:
    if node["kind"] == "service":
        return service_label_from_row(node["row"])
    return clean_text(node["id_value"], "device")


def build_informe_nodes(edges: list[dict]) -> dict[str, dict]:
    nodes = {}
    for row in edges:
        device_id = communication_node_id("device", row.get("srcIp"))
        nodes.setdefault(
            device_id,
            {
                "id": device_id,
                "kind": "device",
                "id_value": row.get("srcIp"),
                "group": row.get("sourceGroup"),
                "role": row.get("srcContextRole"),
                "network": row.get("srcContextNetwork"),
                "bytes": 0,
                "row": row,
            },
        )
        nodes[device_id]["bytes"] += as_int(row.get("bytes"))
        service_id = communication_node_id("service", row.get("serviceId"))
        nodes.setdefault(
            service_id,
            {
                "id": service_id,
                "kind": "service",
                "id_value": row.get("serviceId"),
                "group": row.get("serviceGroup"),
                "role": row.get("serviceKind"),
                "network": row.get("serviceNetworkZone"),
                "bytes": 0,
                "row": row,
            },
        )
        nodes[service_id]["bytes"] += as_int(row.get("bytes"))
    return nodes


def graph_group_columns(mode: str, group: str) -> list[str]:
    if mode == "subnet" and group:
        return [group, "services"]
    return [item["key"] for item in SUBNET_GROUPS]


def render_informe_graph_svg(spec: dict, edges: list[dict]) -> str:
    nodes = build_informe_nodes(edges)
    columns = graph_group_columns(spec.get("mode", "general"), spec.get("group", ""))
    if spec.get("mode") == "subnet":
        column_titles = {
            spec.get("group"): f"Devices {subnet_title(spec.get('group'))}",
            "services": "Services consumidos",
        }
    else:
        column_titles = {group["key"]: group["title"] for group in SUBNET_GROUPS}

    nodes_by_column = {column: [] for column in columns}
    for node in nodes.values():
        if spec.get("mode") == "subnet":
            column = spec.get("group") if node["kind"] == "device" else "services"
        else:
            column = node.get("group")
        if column in nodes_by_column:
            nodes_by_column[column].append(node)
    for column in nodes_by_column:
        nodes_by_column[column].sort(key=lambda item: (-as_int(item.get("bytes")), item["kind"], informe_node_label(item)))

    width = 1180 if len(columns) >= 3 else 980
    max_rows = max([len(items) for items in nodes_by_column.values()] + [1])
    height = max(560, 180 + max_rows * 72)
    left_margin = 95
    usable_width = width - 2 * left_margin
    col_gap = usable_width / max(len(columns) - 1, 1)
    x_by_column = {column: left_margin + index * col_gap for index, column in enumerate(columns)}
    top_y = 170
    positions = {}
    for column, items in nodes_by_column.items():
        gap = max(58, min(92, (height - 250) / max(len(items) - 1, 1)))
        for index, node in enumerate(items):
            x = x_by_column[column]
            if spec.get("mode") == "subnet":
                x = 160 if node["kind"] == "device" else width - 180
            else:
                x += -48 if node["kind"] == "device" else 48
            positions[node["id"]] = (x, top_y + index * gap)

    title = clean_text(spec.get("title"), "Comunicaciones reales")
    description = clean_text(spec.get("description"), "")
    svg_parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{html.escape(title)}">',
        '<defs><marker id="arrow-info" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#64748b"/></marker></defs>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="28" y="34" font-size="23" font-weight="800" fill="#0f172a">{html.escape(truncate_text(title, 105))}</text>',
        f'<text x="28" y="58" font-size="13" fill="#475569">{html.escape(truncate_text(description, 150))}</text>',
        f'<text x="28" y="80" font-size="12" fill="#64748b">Relaciones reales con bytes > 0 · candidatas={spec.get("candidateEdges", 0)} · mostradas={spec.get("selectedEdges", 0)} · nodos={spec.get("nodes", 0)}</text>',
        '<rect x="28" y="98" width="18" height="18" rx="5" fill="#FACC15" stroke="#A16207"/>',
        '<text x="52" y="112" font-size="12" fill="#334155">Device origen</text>',
        '<rect x="170" y="98" width="18" height="18" rx="5" fill="#2563EB" stroke="#1E3A8A"/>',
        '<text x="194" y="112" font-size="12" fill="#334155">Service confirmado</text>',
        '<line x1="355" y1="107" x2="420" y2="107" stroke="#DC2626" stroke-width="4" marker-end="url(#arrow-info)"/>',
        '<text x="430" y="112" font-size="12" fill="#334155">Relación anómala PyG v2</text>',
    ]
    for column in columns:
        x = x_by_column[column]
        svg_parts.append(
            f'<text x="{x:.1f}" y="145" text-anchor="middle" font-size="13" font-weight="800" fill="#334155">{html.escape(column_titles.get(column, column.upper()))}</text>'
        )
        svg_parts.append(
            f'<line x1="{x:.1f}" y1="154" x2="{x:.1f}" y2="{height - 42}" stroke="#e2e8f0" stroke-width="1"/>'
        )

    for row in sorted(edges, key=lambda item: as_float(item.get("bytes"))):
        src_id = communication_node_id("device", row.get("srcIp"))
        dst_id = communication_node_id("service", row.get("serviceId"))
        if src_id not in positions or dst_id not in positions:
            continue
        x1, y1 = positions[src_id]
        x2, y2 = positions[dst_id]
        anomalous = bool(row.get("pygV2Anomaly"))
        stroke = "#DC2626" if anomalous and spec.get("highlightAnomalies") else "#94A3B8"
        opacity = "0.9" if anomalous else "0.72"
        width_value = informe_edge_width(row)
        svg_parts.append(
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width_value:.1f}" opacity="{opacity}" marker-end="url(#arrow-info)"/>'
        )
        label_x = (x1 + x2) / 2
        label_y = (y1 + y2) / 2 - 6
        svg_parts.append(
            f'<rect x="{label_x - 44:.1f}" y="{label_y - 14:.1f}" width="88" height="19" rx="4" fill="#ffffff" stroke="#e2e8f0" opacity="0.94"/>'
            f'<text x="{label_x:.1f}" y="{label_y:.1f}" text-anchor="middle" font-size="10" font-weight="800" fill="#334155">{html.escape(truncate_text(row.get("bytesHuman"), 15))}</text>'
        )

    for node in nodes.values():
        if node["id"] not in positions:
            continue
        x, y = positions[node["id"]]
        is_service = node["kind"] == "service"
        fill = "#2563EB" if is_service else "#FACC15"
        stroke = "#1E3A8A" if is_service else "#A16207"
        text_fill = "#ffffff" if is_service else "#0f172a"
        label = informe_node_label(node)
        lines = wrap_text(label, max_chars=22 if is_service else 18, max_lines=3)
        if is_service:
            width_node = 150
            height_node = 58
            svg_parts.append(
                f'<rect x="{x - width_node/2:.1f}" y="{y - height_node/2:.1f}" width="{width_node}" height="{height_node}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            )
        else:
            svg_parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="48" fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
            )
        kind_label = "Service" if is_service else "Device"
        svg_parts.append(
            f'<text x="{x:.1f}" y="{y - 24:.1f}" text-anchor="middle" font-size="10" font-weight="700" fill="{text_fill}">{kind_label}</text>'
        )
        start_y = y - (len(lines) - 1) * 7
        for index, line in enumerate(lines):
            svg_parts.append(
                f'<text x="{x:.1f}" y="{start_y + index * 14:.1f}" text-anchor="middle" font-size="11" font-weight="800" fill="{text_fill}">{html.escape(line)}</text>'
            )
    svg_parts.append("</svg>")
    return "".join(svg_parts)


def render_timeline_svg(timeline_rows: list[dict]) -> str:
    rows = timeline_rows or []
    width = 1120
    height = 300
    if not rows:
        return '<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="180"><rect width="100%" height="100%" fill="#fff"/><text x="24" y="40" font-size="18" fill="#334155">No hay timeline disponible.</text></svg>'
    bins_count = min(160, max(1, len(rows)))
    bins = [{"anomalyFlowCount": 0, "anomalyRelations": 0, "maxScore": 0.0, "start": "", "end": ""} for _ in range(bins_count)]
    for index, row in enumerate(rows):
        bin_index = min(bins_count - 1, int(index * bins_count / max(len(rows), 1)))
        current = bins[bin_index]
        current["anomalyFlowCount"] += as_int(row.get("anomalyFlowCount", row.get("anomalyRelations")))
        current["anomalyRelations"] += as_int(row.get("anomalyRelations"))
        current["maxScore"] = max(as_float(current.get("maxScore")), as_float(row.get("maxScore")))
        if not current["start"]:
            current["start"] = clean_text(row.get("start"))
        current["end"] = clean_text(row.get("end"))
    max_count = max(as_int(item.get("anomalyFlowCount")) for item in bins) or 1
    chart_left = 52
    chart_top = 64
    chart_width = width - 100
    chart_height = 170
    bar_width = max(2.0, chart_width / bins_count)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<text x="24" y="32" font-size="21" font-weight="800" fill="#0f172a">Línea temporal de anomalías PyG v2</text>',
        '<text x="24" y="52" font-size="12" fill="#64748b">Cada barra agrupa ventanas consecutivas desde el inicio del dataset. Eje Y: flujos en relaciones marcadas como anómalas.</text>',
        f'<line x1="{chart_left}" y1="{chart_top + chart_height}" x2="{chart_left + chart_width}" y2="{chart_top + chart_height}" stroke="#cbd5e1"/>',
    ]
    for index, item in enumerate(bins):
        value = as_int(item.get("anomalyFlowCount"))
        bar_h = (value / max_count) * chart_height if value else 1
        x = chart_left + index * bar_width
        y = chart_top + chart_height - bar_h
        fill = "#DC2626" if value else "#CBD5E1"
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(1.0, bar_width - 1):.1f}" height="{bar_h:.1f}" fill="{fill}" opacity="0.82"/>')
    top_bins = sorted(enumerate(bins), key=lambda pair: as_int(pair[1].get("anomalyFlowCount")), reverse=True)[:5]
    for rank, (index, item) in enumerate(top_bins, start=1):
        if as_int(item.get("anomalyFlowCount")) <= 0:
            continue
        x = chart_left + index * bar_width + bar_width / 2
        value = as_int(item.get("anomalyFlowCount"))
        y = chart_top + chart_height - (value / max_count) * chart_height - 8
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#991B1B"/>')
        parts.append(f'<text x="{x:.1f}" y="{y - 8:.1f}" text-anchor="middle" font-size="10" fill="#991B1B">{rank}</text>')
    parts.append(f'<text x="{chart_left}" y="{height - 28}" font-size="11" fill="#64748b">{html.escape(clean_text(rows[0].get("start"), "inicio"))}</text>')
    parts.append(f'<text x="{chart_left + chart_width}" y="{height - 28}" text-anchor="end" font-size="11" fill="#64748b">{html.escape(clean_text(rows[-1].get("end"), "fin"))}</text>')
    parts.append("</svg>")
    return "".join(parts)
