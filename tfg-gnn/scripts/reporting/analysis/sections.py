"""Bloques comunes de figuras, tablas y conclusiones."""

from __future__ import annotations

import html

from scripts.reporting.analysis.formatting import as_float, as_int, display, truncate_text


def markdown_table(rows: list[dict], columns: list[tuple[str, str]], empty_text: str = "No disponible.") -> str:
    if not rows:
        return empty_text
    headers = [label for _, label in columns]
    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        values = []
        for key, _ in columns:
            value = display(row.get(key), "")
            values.append(value.replace("|", "\\|").replace("\n", " "))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)


def html_table(rows: list[dict], columns: list[tuple[str, str]]) -> str:
    if not rows:
        return "<p class=\"muted\">No disponible en este dataset.</p>"
    header = "".join(f"<th>{html.escape(label)}</th>" for _, label in columns)
    body_rows = []
    for row in rows:
        cells = []
        for key, _ in columns:
            cells.append(f"<td>{html.escape(display(row.get(key), ''))}</td>")
        body_rows.append("<tr>" + "".join(cells) + "</tr>")
    return f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"


def build_conclusions(data: dict) -> list[str]:
    global_summary = data["globalSummary"]
    anomaly_summary = data["anomalySummary"]
    suspicious_ips = data["suspiciousIps"]
    affected_services = data["affectedServices"]
    conclusions = []

    if anomaly_summary["anomalyRelationships"] > 0:
        conclusions.append(
            "Se observa actividad anómala en una parte del grafo scoreado. "
            "La concentración debe interpretarse como priorización para revisión, no como causalidad fuerte."
        )
    else:
        conclusions.append("No se han detectado relaciones anómalas con el umbral actual.")

    if suspicious_ips:
        top_ip = suspicious_ips[0]
        conclusions.append(
            "La IP sospechosa priorizada por score y volumen de anomalías es "
            f"{display(top_ip.get('ip'))}, con {display(top_ip.get('anomalyCount'), '0')} relaciones anómalas."
        )
    else:
        conclusions.append("No hay IPs sospechosas destacadas en los resultados disponibles.")

    if affected_services:
        top_service = affected_services[0]
        conclusions.append(
            "El servicio con mayor concentración de anomalías es "
            f"{display(top_service.get('serviceId'))}, con {display(top_service.get('anomalyCount'), '0')} relaciones anómalas."
        )
    else:
        conclusions.append("No hay servicios afectados destacados en los resultados disponibles.")

    if anomaly_summary.get("topPhases"):
        phase_names = [display(item.get("phase")) for item in anomaly_summary["topPhases"][:3]]
        conclusions.append(
            "Existen fases o categorías temporales asociadas a anomalías. Las principales son: "
            + ", ".join(phase_names)
            + ". Se usan solo como metadatos explicativos."
        )
    else:
        conclusions.append(
            "No hay fases de ataque disponibles o no están pobladas; el análisis temporal se basa en ventanas y scores."
        )

    if global_summary["scoredRelationships"] == 0:
        conclusions.append(
            "No hay relaciones con score GNN. Conviene ejecutar la inferencia e importación de scores antes de usar este informe."
        )

    return conclusions


def markdown_general_figures(data: dict) -> str:
    figures = data.get("generalFigures", [])
    if not figures:
        return "No se generaron figuras generales para este dataset."
    lines = []
    for figure in figures:
        if not figure.get("exists"):
            continue
        title = display(figure.get("title"), "Figura")
        description = display(figure.get("description"), "")
        rel_path = figure.get("relativePath", "")
        lines.extend([f"### {title}", "", description, "", f"![{title}]({rel_path})", ""])
    return "\n".join(lines).strip() or "No se generaron figuras generales para este dataset."


def markdown_visual_graph_figures(data: dict) -> str:
    visual_graphs = data.get("visualGraphs", [])
    if not visual_graphs:
        return "No hay vistas Viz* disponibles. Ejecute Workflow 08 para generarlas."
    lines = []
    for graph in visual_graphs:
        title = display(graph.get("title"), graph.get("graphId", "VizGraph"))
        graph_id = display(graph.get("graphId"), "")
        description = display(graph.get("description"), "")
        lines.extend([f"### {title}", "", f"`graphId`: `{graph_id}`", "", description, ""])
        if graph.get("svgExists") and graph.get("relativeSvgPath"):
            lines.extend([f"![{title}]({graph['relativeSvgPath']})", ""])
        else:
            lines.extend(["No se generó SVG para esta vista.", ""])
        if graph.get("query"):
            lines.extend(["Consulta Neo4j:", "", "```cypher", graph["query"], "```", ""])
    return "\n".join(lines).strip()


def html_img_card(title: str, description: str, relative_path: str, alt: str) -> str:
    return (
        '<section class="figure-card">'
        f'<h3>{html.escape(title)}</h3>'
        f'<p class="muted">{html.escape(description)}</p>'
        f'<img src="{html.escape(relative_path)}" alt="{html.escape(alt)}">'
        '</section>'
    )


def html_general_figures(data: dict) -> str:
    figures = [figure for figure in data.get("generalFigures", []) if figure.get("exists")]
    if not figures:
        return '<p class="muted">No se generaron figuras generales para este dataset.</p>'
    return "".join(
        html_img_card(
            display(figure.get("title"), "Figura"),
            display(figure.get("description"), ""),
            figure.get("relativePath", ""),
            display(figure.get("title"), "Figura"),
        )
        for figure in figures
    )


def html_visual_graph_figures(data: dict) -> str:
    graphs = data.get("visualGraphs", [])
    if not graphs:
        return '<p class="muted">No hay vistas Viz* disponibles. Ejecute Workflow 08 para generarlas.</p>'
    sections = []
    for graph in graphs:
        title = display(graph.get("title"), graph.get("graphId", "VizGraph"))
        graph_id = display(graph.get("graphId"), "")
        description = display(graph.get("description"), "")
        image = ""
        if graph.get("svgExists") and graph.get("relativeSvgPath"):
            image = f'<img src="{html.escape(graph["relativeSvgPath"])}" alt="{html.escape(graph_id)}">'
        else:
            image = '<p class="muted">No se generó SVG para esta vista.</p>'
        query = graph.get("query") or "Consulta no disponible."
        sections.append(
            '<section class="figure-card">'
            f'<h3>{html.escape(title)}</h3>'
            f'<p><code>{html.escape(graph_id)}</code></p>'
            f'<p class="muted">{html.escape(description)}</p>'
            f'{image}'
            '<h4>Consulta Neo4j Browser</h4>'
            f'<pre>{html.escape(query)}</pre>'
            '</section>'
        )
    return "".join(sections)


def render_top_bar_svg(rows: list[dict], label_key: str, value_key: str, title: str, limit: int = 12) -> str:
    selected = [row for row in rows if as_float(row.get(value_key)) > 0][:limit]
    if not selected:
        return '<p class="muted">No disponible en este dataset.</p>'
    width = 1120
    height = 66 + len(selected) * 34
    left = 260
    max_value = max(as_float(row.get(value_key)) for row in selected) or 1.0
    parts = [
        f'<div class="chart"><svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="18" y="30" font-size="20" font-weight="800" fill="#0f172a">{html.escape(title)}</text>',
    ]
    for index, row in enumerate(selected):
        y = 54 + index * 34
        value = as_float(row.get(value_key))
        bar_w = max(3, int((width - left - 120) * (value / max_value)))
        label = truncate_text(row.get(label_key), 34)
        parts.append(f'<text x="18" y="{y + 16}" font-size="12" fill="#334155">{html.escape(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y}" width="{bar_w}" height="20" rx="4" fill="#DC2626" opacity="0.82"/>')
        parts.append(f'<text x="{left + bar_w + 8}" y="{y + 15}" font-size="12" font-weight="700" fill="#334155">{html.escape(str(as_int(value)))}</text>')
    parts.append("</svg></div>")
    return "".join(parts)
