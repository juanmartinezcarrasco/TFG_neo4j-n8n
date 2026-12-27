"""Ubicaciones y esquema de características del entrenamiento FOX."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data" / "gnn" / "netflow_fox"
MODEL_DIR = ROOT / "models" / "fox_gnn_v2_netflow"
NETFLOW_CSV = ROOT / "data" / "processed" / "fox" / "netflow_fox.csv"
VALIDATION_CSV = ROOT / "data" / "processed" / "fox" / "validacion_fox.csv"
PYG_DATA = DATA_DIR / "pyg_data.pt"
NODE_MAPPING_JSON = DATA_DIR / "node_mapping.json"
EDGE_MAPPING_CSV = DATA_DIR / "edge_mapping.csv"
TRAIN_EDGES_CSV = DATA_DIR / "train_edges.csv"
INFERENCE_EDGES_CSV = DATA_DIR / "inference_edges.csv"
SCORES_CSV = DATA_DIR / "gnn_scores.csv"
SCORES_BY_FLOW_CSV = DATA_DIR / "gnn_scores_by_flow.csv"
EVAL_REL_WINDOW_CSV = DATA_DIR / "gnn_evaluation_relation_window.csv"
EVAL_FLOW_LEVEL_CSV = DATA_DIR / "gnn_evaluation_flow_level.csv"
METRICS_JSON = DATA_DIR / "gnn_metrics.json"
THRESHOLD_SWEEP_JSON = DATA_DIR / "threshold_sweep.json"
LEAKAGE_AUDIT_JSON = DATA_DIR / "leakage_audit.json"
FOLD_COMPARISON_SUMMARY_JSON = DATA_DIR / "fold_comparison_summary.json"
MODEL_PT = MODEL_DIR / "model.pt"
MODEL_CONFIG_JSON = MODEL_DIR / "model_config.json"
FEATURE_CONFIG_JSON = MODEL_DIR / "feature_config.json"
TRAINING_SUMMARY_JSON = MODEL_DIR / "training_summary.json"
TRAINING_METRICS_JSON = MODEL_DIR / "training_metrics.json"
SEED = 42
FORBIDDEN_TOKENS = [
    "role",
    "network",
    "label",
    "attack",
    "phase",
    "malicious",
    "attacker",
    "ground_truth",
    "knownscenario",
    "enterpriseasset",
    "networkzone",
    "scope",
    "servicekind",
]
NODE_FEATURE_COLUMNS = [
    "is_device",
    "is_service",
    "log_train_bytes_out",
    "log_train_packets_out",
    "log_train_flows_out",
    "log_train_service_fanout",
    "log_train_bytes_in",
    "log_train_packets_in",
    "log_train_flows_in",
    "log_train_source_indegree",
]
EDGE_FEATURE_COLUMNS = [
    "log_total_bytes",
    "log_total_packets",
    "flows",
    "duration_sec",
    "avg_bytes_per_flow",
    "avg_packets_per_flow",
    "dst_port_log",
    "proto_tcp",
    "proto_udp",
    "source_tcp_complete",
    "source_tcp_nocomplete",
    "source_udp_complete",
    "relation_frequency_prior",
    "src_fanout_prior",
    "dst_service_indegree_prior",
    "is_relation_first_seen",
]


def resolve_output_dirs(output_subdir: str | None) -> tuple[Path, Path, bool]:
    if not output_subdir:
        return DATA_DIR, MODEL_DIR, False
    relative = Path(output_subdir)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError(f"output_subdir debe ser relativo y seguro: {output_subdir!r}")
    return DATA_DIR / relative, MODEL_DIR / relative, True


def parse_time(value: str | None) -> pd.Timestamp | None:
    return pd.Timestamp(value) if value else None
