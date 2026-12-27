"""Ubicaciones de los datos, las figuras y las salidas del informe."""

from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
OUTPUT_DIR = ROOT / "data" / "reports" / "analysis_report"
TABLES_DIR = OUTPUT_DIR / "tables"
FIGURES_DIR = OUTPUT_DIR / "figures"
INTERACTIVE_GRAPHS_DIR = OUTPUT_DIR / "interactive_graphs"
REPORT_MD = OUTPUT_DIR / "report.md"
REPORT_HTML = OUTPUT_DIR / "report.html"
REPORT_EXECUTIVE_HTML = OUTPUT_DIR / "informe.html"
REPORT_INTERACTIVE_HTML = OUTPUT_DIR / "report_interactive.html"
SUMMARY_JSON = OUTPUT_DIR / "report_summary.json"
DATA_JSON = OUTPUT_DIR / "report_data.json"
VALIDATION = "ANALYSIS REPORT OK"
BASELINE_MANIFEST = ROOT / "models" / "baselines" / "edge_autoencoder_baseline_v1" / "baseline_manifest.json"
PYG_INFERENCE_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v1_inference_summary.json"
PYG_V2_INFERENCE_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v2_inference_summary.json"
INTERNAL_MAPS_SUMMARY_JSON = ROOT / "data" / "analysis" / "graph_views" / "internal_communication_maps_summary.json"
SCENARIO_MAPS_SUMMARY_JSON = ROOT / "data" / "analysis" / "graph_views" / "scenario_communication_maps_summary.json"
