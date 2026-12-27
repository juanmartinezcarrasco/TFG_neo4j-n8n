"""Genera un informe de análisis a partir de una sesión de Neo4j."""

from __future__ import annotations

import argparse
import json
import time

# También se admite la invocación por ruta usada por el contenedor y por n8n.
if not __package__:
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.reporting.analysis.dataset import build_report_data
from scripts.reporting.analysis.executive import build_informe_html
from scripts.reporting.analysis.figures import write_figures, write_tables
from scripts.reporting.analysis.files import write_json, write_text
from scripts.reporting.analysis.html_report import build_html
from scripts.reporting.analysis.interactive import generate_interactive_graphs
from scripts.reporting.analysis.markdown import build_markdown
from scripts.reporting.analysis.queries import get_neo4j_driver
from scripts.reporting.analysis.settings import (
    DATA_JSON,
    FIGURES_DIR,
    INTERACTIVE_GRAPHS_DIR,
    OUTPUT_DIR,
    REPORT_EXECUTIVE_HTML,
    REPORT_HTML,
    REPORT_MD,
    SUMMARY_JSON,
    TABLES_DIR,
)
from scripts.reporting.analysis.validation import build_summary, validate_report_outputs
from scripts.reporting.analysis.visual_graphs import generate_viz_graph_svgs


def generate_report(
    top_n: int,
    include_html: bool,
    include_markdown: bool,
    include_tables: bool,
    include_visual_graphs: bool,
    include_internal_communication_maps: bool = True,
    include_scenario_communication_maps: bool = True,
    include_interactive: bool = True,
) -> dict:
    start = time.time()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    if include_tables:
        TABLES_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    interactive = include_visual_graphs and include_interactive
    if interactive:
        INTERACTIVE_GRAPHS_DIR.mkdir(parents=True, exist_ok=True)

    with get_neo4j_driver() as driver:
        with driver.session() as session:
            data = build_report_data(
                session,
                top_n=top_n,
                include_visual_graphs=include_visual_graphs,
                include_internal_communication_maps=include_internal_communication_maps,
                include_scenario_communication_maps=include_scenario_communication_maps,
            )
            if include_visual_graphs:
                generate_viz_graph_svgs(session, data)
            else:
                data["visualGraphs"] = []
            if interactive:
                generate_interactive_graphs(session, data)
            else:
                data["interactiveSummary"] = {
                    "reportInteractiveHtml": None,
                    "interactiveGraphsGenerated": 0,
                    "interactiveGraphPaths": [],
                    "interactiveReportGenerated": False,
                }

    tables_generated = write_tables(data) if include_tables else 0
    write_figures(data)
    if include_markdown:
        write_text(REPORT_MD, build_markdown(data))
    if include_html:
        write_text(REPORT_HTML, build_html(data))
        write_text(REPORT_EXECUTIVE_HTML, build_informe_html(data))

    write_json(DATA_JSON, data)
    validation_flags = {
        "htmlEmbedsFigures": False,
        "markdownLinksFigures": False,
    }
    summary = build_summary(data, tables_generated, validation_flags, elapsed=time.time() - start)
    write_json(SUMMARY_JSON, summary)
    validation_flags = validate_report_outputs(
        data, include_html=include_html, include_markdown=include_markdown, include_interactive=interactive,
    )
    summary = build_summary(data, tables_generated, validation_flags, elapsed=time.time() - start)
    if not include_html:
        summary["reportHtml"] = None
        summary["informeHtml"] = None
        summary["informeHtmlGenerated"] = False
    if not include_markdown:
        summary["reportMarkdown"] = None
    write_json(SUMMARY_JSON, summary)
    return summary


def parse_args():
    parser = argparse.ArgumentParser(description="Genera un informe automatico de analisis desde Neo4j.")
    parser.add_argument("--top-n", type=int, default=25)
    parser.add_argument("--skip-interactive", dest="include_interactive", action="store_false")
    parser.add_argument("--skip-html", dest="include_html", action="store_false", default=True)
    parser.add_argument("--skip-markdown", dest="include_markdown", action="store_false", default=True)
    parser.add_argument("--skip-tables", dest="include_tables", action="store_false", default=True)
    parser.add_argument("--skip-visual-graphs", dest="include_visual_graphs", action="store_false", default=True)
    parser.add_argument("--include-internal-communication-maps", dest="include_internal_communication_maps", action="store_true", default=True)
    parser.add_argument("--skip-internal-communication-maps", dest="include_internal_communication_maps", action="store_false")
    parser.add_argument("--include-scenario-communication-maps", dest="include_scenario_communication_maps", action="store_true", default=True)
    parser.add_argument("--skip-scenario-communication-maps", dest="include_scenario_communication_maps", action="store_false")
    return parser.parse_args()


def main():
    args = parse_args()
    summary = generate_report(
        top_n=args.top_n,
        include_html=args.include_html,
        include_interactive=args.include_interactive,
        include_markdown=args.include_markdown,
        include_tables=args.include_tables,
        include_visual_graphs=args.include_visual_graphs,
        include_internal_communication_maps=args.include_internal_communication_maps,
        include_scenario_communication_maps=args.include_scenario_communication_maps,
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
