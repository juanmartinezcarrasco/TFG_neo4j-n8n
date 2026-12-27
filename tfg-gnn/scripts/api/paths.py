"""Rutas de los datos, los scripts y los resultados de FOX."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw" / "fox"
PROCESSED_DIR = ROOT / "data" / "processed" / "fox"
GRAPHIDS_DIR = ROOT / "data" / "graphids" / "AIT-FOX-v1"
GNN_DIR = ROOT / "data" / "gnn"
NEO4J_DIR = ROOT / "data" / "neo4j"
PREPROCESSING_SUMMARY = GNN_DIR / "preprocessing_summary.json"
IMPORT_SUMMARY = NEO4J_DIR / "import_time_windows_summary.json"
GNN_SCORES_IMPORT_SUMMARY = GNN_DIR / "fox_graph" / "gnn_scores_neo4j_import_summary.json"
GRAPH_VIEWS_SUMMARY = ROOT / "data" / "analysis" / "graph_views" / "graph_views_summary.json"
ANALYSIS_REPORT_SUMMARY = ROOT / "data" / "reports" / "analysis_report" / "report_summary.json"
NETWORK_SCOPE_SUMMARY = ROOT / "data" / "analysis" / "network_scope" / "network_scope_summary.json"
NETWORK_TOPOLOGY_SUMMARY = ROOT / "data" / "analysis" / "network_topology" / "network_topology_summary.json"
NETFLOW_FOX_SUMMARY = PROCESSED_DIR / "netflow_fox_summary.json"
NETFLOW_FOX_VALIDATION_SUMMARY = PROCESSED_DIR / "netflow_fox_validation_summary.json"
NETFLOW_NEO4J_IMPORT_SUMMARY = NEO4J_DIR / "import_netflow_windows_summary.json"
NETFLOW_GNN_TRAINING_SUMMARY = ROOT / "models" / "fox_gnn_v2_netflow" / "training_summary.json"
NETFLOW_GNN_SCORES_IMPORT_SUMMARY = ROOT / "data" / "gnn" / "netflow_fox" / "gnn_scores_neo4j_import_summary.json"
GNN_DISCORD_SUMMARY = ROOT / "data" / "alerts" / "gnn_discord_summary.json"
FINAL_REPORT_SUMMARY = ROOT / "data" / "reports" / "final_report" / "report_summary.json"
NEO4J_TO_PYG_DIR = ROOT / "data" / "gnn" / "neo4j_to_pyg" / "fox_fold3"
NEO4J_TO_PYG_REPORT_DIR = ROOT / "data" / "reports" / "neo4j_to_pyg" / "fox_fold3"
NEO4J_TO_PYG_MODEL_DIR = ROOT / "models" / "neo4j_gnn_v2_netflow" / "fox_fold3_pre_attack_train"
NEO4J_TO_PYG_TRAINING_SUMMARY = NEO4J_TO_PYG_DIR / "neo4j_fold3_training_summary.json"
NEO4J_TO_PYG_EXTRACTION_SUMMARY = NEO4J_TO_PYG_DIR / "neo4j_extraction_summary.json"
NEO4J_TO_PYG_PARITY_REPORT = ROOT / "data" / "reports" / "neo4j_to_pyg" / "02_parity_report.json"
NEO4J_TO_PYG_COMPARISON_REPORT = NEO4J_TO_PYG_REPORT_DIR / "neo4j_vs_csv_fold3_comparison.md"
NEO4J_NVL_REPORT = ROOT / "data" / "reports" / "neo4j_nvl" / "interactive_report" / "index.html"
RAW_FILES = [
    RAW_DIR / "tcp_complete.csv",
    RAW_DIR / "tcp_nocomplete.csv",
    RAW_DIR / "udp_complete.csv",
]
OUTPUT_FILES = {
    "tstat_etiquetado": PROCESSED_DIR / "tstat_etiquetado.csv",
    "ait_fox_v1": GRAPHIDS_DIR / "AIT-FOX-v1.csv",
    "preprocessing_summary": PREPROCESSING_SUMMARY,
}
_GNN_LEGACY_DIR = ROOT / "scripts" / "legacy" / "gnn"
_GNN_DATASET_SCRIPT = _GNN_LEGACY_DIR / "prepare_gnn_dataset_from_neo4j.py"
_GNN_DATASET_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "gnn_dataset_summary.json"
_GNN_PYG_DATASET_SCRIPT = _GNN_LEGACY_DIR / "prepare_pyg_dataset_from_csv.py"
_GNN_PYG_DATASET_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg" / "pyg_dataset_summary.json"
_GNN_PYG_V2_DATASET_SCRIPT = _GNN_LEGACY_DIR / "prepare_pyg_v2_dataset_from_csv.py"
_GNN_PYG_V2_DATASET_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg_v2" / "pyg_dataset_v2_summary.json"
_GNN_TRAIN_SCRIPT = _GNN_LEGACY_DIR / "train_gnn_model.py"
_GNN_TRAINING_SUMMARY = ROOT / "models" / "baselines" / "edge_autoencoder_baseline_v1" / "training_summary.json"
_GNN_PYG_TRAIN_SCRIPT = _GNN_LEGACY_DIR / "train_pyg_gnn_model.py"
_GNN_PYG_TRAINING_SUMMARY = ROOT / "models" / "fox_pyg_gnn_v1" / "training_summary.json"
_GNN_PYG_V2_TRAIN_SCRIPT = _GNN_LEGACY_DIR / "train_pyg_gnn_v2_model.py"
_GNN_PYG_V2_TRAINING_SUMMARY = ROOT / "models" / "fox_pyg_gnn_v2" / "training_summary.json"
_GNN_INFERENCE_SCRIPT = _GNN_LEGACY_DIR / "run_gnn_inference.py"
_GNN_INFERENCE_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "gnn_inference_summary.json"
_GNN_PYG_INFERENCE_SCRIPT = _GNN_LEGACY_DIR / "run_pyg_gnn_inference.py"
_GNN_PYG_INFERENCE_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v1_inference_summary.json"
_GNN_PYG_V2_INFERENCE_SCRIPT = _GNN_LEGACY_DIR / "run_pyg_gnn_v2_inference.py"
_GNN_PYG_V2_INFERENCE_SUMMARY = ROOT / "data" / "gnn" / "fox_graph" / "pyg_gnn_v2_inference_summary.json"
