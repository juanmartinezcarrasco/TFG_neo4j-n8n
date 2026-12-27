"""Creación de tablas y figuras de resultados."""

from __future__ import annotations

import html
from pathlib import Path

from scripts.reporting.analysis.files import write_csv, write_text
from scripts.reporting.analysis.formatting import (
    as_float,
    clean_text,
    display,
    relative_figure_path,
)
from scripts.reporting.analysis.settings import FIGURES_DIR, TABLES_DIR


def write_tables(data: dict) -> int:
    tables = [
        (
            TABLES_DIR / "top_anomalies.csv",
            data["topAnomalies"],
            ["srcIp", "srcContextRole", "srcContextNetwork", "srcScope", "srcAssetScope", "sourceNetworkZone", "serviceId", "serviceIp", "port", "proto", "serviceScope", "serviceKind", "windowId", "phase", "label", "score", "flows", "bytes", "packets"],
        ),
        (
            TABLES_DIR / "suspicious_ips.csv",
            data["suspiciousIps"],
            ["ip", "role", "network", "scope", "assetScope", "networkZone", "anomalyCount", "maxScore", "meanScore", "uniqueServices", "phases", "labels"],
        ),
        (
            TABLES_DIR / "affected_services.csv",
            data["affectedServices"],
            ["serviceId", "serviceIp", "port", "proto", "serviceScope", "serviceKind", "networkZone", "anomalyCount", "uniqueSources", "maxScore", "meanScore", "phases", "labels"],
        ),
        (
            TABLES_DIR / "attack_timeline.csv",
            data["attackTimeline"],
            ["windowId", "start", "end", "phase", "anomalyCount", "maxScore", "meanScore", "topSourceIps", "topServices", "topLabels"],
        ),
        (
            TABLES_DIR / "top_windows.csv",
            data["topWindows"],
            ["windowId", "start", "end", "anomalyCount", "maxScore", "meanScore", "uniqueSources", "uniqueServices", "phases", "labels"],
        ),
    ]
    for path, rows, columns in tables:
        write_csv(path, rows, columns)
    return len(tables)


def write_bar_svg(path: Path, title: str, rows: list[dict], label_key: str, value_key: str, limit: int = 10) -> bool:
    selected = [row for row in rows if as_float(row.get(value_key)) > 0][:limit]
    if not selected:
        return False
    width = 920
    row_height = 34
    left = 230
    top = 54
    max_value = max(as_float(row.get(value_key)) for row in selected) or 1
    height = top + len(selected) * row_height + 34
    bars = []
    for index, row in enumerate(selected):
        y = top + index * row_height
        value = as_float(row.get(value_key))
        bar_width = int((width - left - 120) * (value / max_value))
        label = clean_text(row.get(label_key), "sin_dato")[:36]
        bars.append(
            f'<text x="18" y="{y + 18}" font-size="13" fill="#102a43">{html.escape(label)}</text>'
            f'<rect x="{left}" y="{y}" width="{bar_width}" height="20" rx="3" fill="#2f80ed"/>'
            f'<text x="{left + bar_width + 8}" y="{y + 16}" font-size="12" fill="#334e68">{html.escape(str(value))}</text>'
        )
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>'
        f'<text x="18" y="30" font-size="20" font-weight="700" fill="#102a43">{html.escape(title)}</text>'
        + "".join(bars)
        + "</svg>"
    )
    write_text(path, svg)
    return True


def write_figures(data: dict) -> dict:
    for legacy_name in ["top_enterprise_assets.svg", "top_enterprise_services.svg"]:
        legacy_path = FIGURES_DIR / legacy_name
        if legacy_path.exists():
            legacy_path.unlink()

    general_figures = []
    overview_rows = [
        {"label": "Scoreadas", "value": data["globalSummary"]["scoredRelationships"]},
        {"label": "Anómalas", "value": data["globalSummary"]["anomalyRelationships"]},
        {"label": "Ventanas anómalas", "value": data["globalSummary"]["anomalyWindows"]},
    ]
    external_surface_rows = [
        {"label": "IPs observadas", "value": data["networkScope"]["observedIps"]},
        {"label": "Activos protegidos", "value": data["networkScope"]["protectedEnterpriseAssets"]},
        {"label": "Activos conocidos", "value": data["networkScope"]["knownScenarioAssets"]},
        {"label": "Endpoints externos", "value": data["networkScope"]["externalObservedEndpoints"]},
        {"label": "Endpoints especiales", "value": data["networkScope"]["specialEndpoints"]},
        {"label": "Servicios observados", "value": data["serviceScope"]["observedServiceEndpoints"]},
        {"label": "Servicios candidatos", "value": data["serviceScope"]["candidateEnterpriseServices"]},
        {"label": "Puertos escaneados", "value": data["serviceScope"]["scannedPortEndpoints"]},
        {"label": "Servicios externos", "value": data["serviceScope"]["externalServiceEndpoints"]},
    ]
    figure_specs = [
        (
            FIGURES_DIR / "scope_overview.svg",
            "Resumen de alcance",
            "Separacion entre IPs observadas, activos protegidos/conocidos y endpoints externos/especiales.",
            external_surface_rows,
            "label",
            "value",
            8,
        ),
        (
            FIGURES_DIR / "anomaly_overview.svg",
            "Resumen de anomalías",
            "Comparación de relaciones scoreadas, relaciones anómalas y ventanas anómalas.",
            overview_rows,
            "label",
            "value",
            3,
        ),
        (
            FIGURES_DIR / "protected_assets.svg",
            "Top activos protegidos",
            "Activos protegidos o conocidos priorizados por actividad observada.",
            data["topology"]["protectedAssets"] or data["topology"]["topDevices"],
            "ip",
            "observedRelationships",
            10,
        ),
        (
            FIGURES_DIR / "candidate_enterprise_services.svg",
            "Top servicios candidatos",
            "Endpoints candidatos a servicio real priorizados por actividad observada.",
            data["topology"]["candidateEnterpriseServices"],
            "serviceId",
            "observedRelationships",
            10,
        ),
        (
            FIGURES_DIR / "scanned_ports_summary.svg",
            "Puertos posiblemente escaneados",
            "Resumen por IP objetivo de endpoints marcados como puertos posiblemente escaneados.",
            data["topology"]["scannedPorts"],
            "serviceIp",
            "scannedPortEndpoints",
            10,
        ),
        (
            FIGURES_DIR / "external_surface_summary.svg",
            "Resumen de superficie observada",
            "Superficie externa observada y endpoints de servicio externos.",
            external_surface_rows,
            "label",
            "value",
            8,
        ),
        (
            FIGURES_DIR / "top_suspicious_ips.svg",
            "Top IPs sospechosas",
            "IPs observadas priorizadas por número de relaciones anómalas; la tabla indica su scope.",
            data["suspiciousIps"],
            "ip",
            "anomalyCount",
            10,
        ),
        (
            FIGURES_DIR / "top_affected_services.svg",
            "Top servicios afectados",
            "Endpoints de servicio observados priorizados por anomalías; la tabla indica si son empresariales o externos.",
            data["affectedServices"],
            "serviceId",
            "anomalyCount",
            10,
        ),
    ]
    for path, title, description, rows, label_key, value_key, limit in figure_specs:
        exists = write_bar_svg(path, title, rows, label_key, value_key, limit)
        if exists:
            general_figures.append(
                {
                    "title": title,
                    "description": description,
                    "path": str(path),
                    "relativePath": relative_figure_path(path),
                    "exists": path.exists() and path.stat().st_size > 0,
                }
            )

    readme = [
        "# Figuras generadas",
        "",
        "Estas figuras son SVG simples generadas con Python estándar, sin dependencias externas.",
        "",
    ]
    if general_figures:
        readme.append("## Figuras generales")
        readme.append("")
        for figure in general_figures:
            readme.append(f"- `{Path(figure['path']).name}`: {figure['description']}")
    visual_graphs = [graph for graph in data.get("visualGraphs", []) if graph.get("svgExists")]
    if visual_graphs:
        readme.extend(["", "## Figuras VizGraph", ""])
        for graph in visual_graphs:
            readme.append(f"- `{Path(graph['svgPath']).name}`: {display(graph.get('title'), graph.get('graphId'))}.")
    if not general_figures and not visual_graphs:
        readme.append("No hubo datos suficientes para generar figuras.")
    write_text(FIGURES_DIR / "README.md", "\n".join(readme) + "\n")

    visual_paths = [graph["svgPath"] for graph in visual_graphs]
    internal_visual_paths = [
        graph["svgPath"]
        for graph in visual_graphs
        if clean_text(graph.get("graphId")).startswith("viz_internal_")
    ]
    scenario_visual_paths = [
        graph["svgPath"]
        for graph in visual_graphs
        if clean_text(graph.get("graphId")).startswith("viz_scenario_")
    ]
    general_paths = [figure["path"] for figure in general_figures]
    data["generalFigures"] = general_figures
    data["figureSummary"] = {
        "generalFiguresGenerated": len(general_figures),
        "visualGraphFiguresGenerated": len(visual_paths),
        "internalCommunicationMapFiguresGenerated": len(internal_visual_paths),
        "scenarioCommunicationMapFiguresGenerated": len(scenario_visual_paths),
        "figuresGenerated": len(general_figures) + len(visual_paths),
        "figurePaths": general_paths + visual_paths,
        "visualGraphFigurePaths": visual_paths,
        "internalCommunicationMapFigurePaths": internal_visual_paths,
        "scenarioCommunicationMapFigurePaths": scenario_visual_paths,
    }
    return data["figureSummary"]
