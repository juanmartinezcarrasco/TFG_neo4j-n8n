"""Agregación por minuto y preparación de atributos de nodos y aristas."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.gnn.config import (
    EDGE_FEATURE_COLUMNS,
    FORBIDDEN_TOKENS,
    NETFLOW_CSV,
    NODE_FEATURE_COLUMNS,
)


def detect_forbidden(columns: list[str]) -> list[str]:
    found = []
    for column in columns:
        lower = column.lower()
        if any(token in lower for token in FORBIDDEN_TOKENS):
            found.append(column)
    return sorted(set(found))


def standardize(values: np.ndarray, mean: np.ndarray | None = None, std: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    values = values.astype(np.float32)
    if mean is None:
        mean = values.mean(axis=0)
    if std is None:
        std = values.std(axis=0)
    std = np.where(std < 1e-6, 1.0, std)
    return ((values - mean) / std).astype(np.float32), mean.astype(np.float32), std.astype(np.float32)


def load_inputs(validation_csv: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    if not NETFLOW_CSV.exists():
        raise FileNotFoundError(NETFLOW_CSV)
    if not validation_csv.exists():
        raise FileNotFoundError(validation_csv)
    netflow = pd.read_csv(NETFLOW_CSV, parse_dates=["start_time", "end_time", "window_start", "window_end"])
    validation = pd.read_csv(validation_csv, parse_dates=["start_time"])
    forbidden_netflow = detect_forbidden(list(netflow.columns))
    if forbidden_netflow:
        raise RuntimeError(f"netflow_fox.csv contiene columnas prohibidas: {forbidden_netflow}")
    return netflow, validation


def build_relation_windows(netflow: pd.DataFrame) -> pd.DataFrame:
    df = netflow.copy()
    df["serviceId"] = df["dst_ip"].astype(str) + ":" + df["dst_port"].astype("int64").astype(str) + "/" + df["protocol"].astype(str)
    source_flags = pd.get_dummies(df["source_file"], prefix="source")
    for column in ["source_tcp_complete", "source_tcp_nocomplete", "source_udp_complete"]:
        df[column] = source_flags[column] if column in source_flags else 0
    grouped = (
        df.groupby(["window_id", "window_start", "window_end", "src_ip", "dst_ip", "dst_port", "protocol", "serviceId"], as_index=False)
        .agg(
            flows=("flows", "sum"),
            total_bytes=("total_bytes", "sum"),
            total_packets=("total_packets", "sum"),
            bytes_src_to_dst=("bytes_src_to_dst", "sum"),
            bytes_dst_to_src=("bytes_dst_to_src", "sum"),
            packets_src_to_dst=("packets_src_to_dst", "sum"),
            packets_dst_to_src=("packets_dst_to_src", "sum"),
            duration_sec=("duration_sec", "sum"),
            avg_bytes_per_flow=("avg_bytes_per_flow", "mean"),
            avg_packets_per_flow=("avg_packets_per_flow", "mean"),
            source_tcp_complete=("source_tcp_complete", "max"),
            source_tcp_nocomplete=("source_tcp_nocomplete", "max"),
            source_udp_complete=("source_udp_complete", "max"),
            first_seen=("start_time", "min"),
            last_seen=("end_time", "max"),
        )
        .sort_values(["window_start", "src_ip", "serviceId"])
        .reset_index(drop=True)
    )
    grouped["edge_id"] = [f"edge_{i:06d}" for i in range(len(grouped))]
    grouped["relation_key"] = grouped["src_ip"].astype(str) + "|" + grouped["serviceId"].astype(str)
    grouped["validationJoinKey"] = grouped["window_id"].astype(str) + "|" + grouped["src_ip"].astype(str) + "|" + grouped["dst_ip"].astype(str) + "|" + grouped["dst_port"].astype(str) + "|" + grouped["protocol"].astype(str)
    relation_counts: dict[str, int] = {}
    src_seen: dict[str, set[str]] = {}
    service_seen: dict[str, set[str]] = {}
    rel_prior = []
    src_fanout = []
    service_indegree = []
    for row in grouped.itertuples(index=False):
        rel_key = row.relation_key
        src = row.src_ip
        service = row.serviceId
        rel_prior.append(relation_counts.get(rel_key, 0))
        src_fanout.append(len(src_seen.get(src, set())))
        service_indegree.append(len(service_seen.get(service, set())))
        relation_counts[rel_key] = relation_counts.get(rel_key, 0) + 1
        src_seen.setdefault(src, set()).add(service)
        service_seen.setdefault(service, set()).add(src)
    grouped["relation_frequency_prior"] = rel_prior
    grouped["src_fanout_prior"] = src_fanout
    grouped["dst_service_indegree_prior"] = service_indegree
    grouped["is_relation_first_seen"] = (grouped["relation_frequency_prior"] == 0).astype(int)
    return grouped


def build_node_mapping(edges: pd.DataFrame, train_edges: pd.DataFrame) -> tuple[dict[str, int], pd.DataFrame]:
    node_ids = sorted(set("device:" + edges["src_ip"].astype(str)) | set("device:" + edges["dst_ip"].astype(str)) | set("service:" + edges["serviceId"].astype(str)))
    mapping = {node_id: idx for idx, node_id in enumerate(node_ids)}
    features = pd.DataFrame({"node_id": node_ids})
    features["is_device"] = features["node_id"].str.startswith("device:").astype(float)
    features["is_service"] = features["node_id"].str.startswith("service:").astype(float)
    features["ip_or_service"] = features["node_id"].str.replace(r"^(device:|service:)", "", regex=True)

    src_agg = train_edges.groupby("src_ip").agg(
        log_train_bytes_out=("total_bytes", lambda x: math.log1p(float(x.sum()))),
        log_train_packets_out=("total_packets", lambda x: math.log1p(float(x.sum()))),
        log_train_flows_out=("flows", lambda x: math.log1p(float(x.sum()))),
        log_train_service_fanout=("serviceId", lambda x: math.log1p(float(x.nunique()))),
    )
    svc_agg = train_edges.groupby("serviceId").agg(
        log_train_bytes_in=("total_bytes", lambda x: math.log1p(float(x.sum()))),
        log_train_packets_in=("total_packets", lambda x: math.log1p(float(x.sum()))),
        log_train_flows_in=("flows", lambda x: math.log1p(float(x.sum()))),
        log_train_source_indegree=("src_ip", lambda x: math.log1p(float(x.nunique()))),
    )
    for col in NODE_FEATURE_COLUMNS[2:]:
        features[col] = 0.0
    for ip, row in src_agg.iterrows():
        node = "device:" + str(ip)
        if node in mapping:
            idx = features.index[features["node_id"] == node][0]
            for col in src_agg.columns:
                features.at[idx, col] = float(row[col])
    for service, row in svc_agg.iterrows():
        node = "service:" + str(service)
        if node in mapping:
            idx = features.index[features["node_id"] == node][0]
            for col in svc_agg.columns:
                features.at[idx, col] = float(row[col])
    return mapping, features


def build_edge_features(edges: pd.DataFrame) -> np.ndarray:
    feat = pd.DataFrame(index=edges.index)
    feat["log_total_bytes"] = np.log1p(edges["total_bytes"].astype(float))
    feat["log_total_packets"] = np.log1p(edges["total_packets"].astype(float))
    feat["flows"] = np.log1p(edges["flows"].astype(float))
    feat["duration_sec"] = np.log1p(edges["duration_sec"].astype(float).clip(lower=0))
    feat["avg_bytes_per_flow"] = np.log1p(edges["avg_bytes_per_flow"].astype(float).clip(lower=0))
    feat["avg_packets_per_flow"] = np.log1p(edges["avg_packets_per_flow"].astype(float).clip(lower=0))
    feat["dst_port_log"] = np.log1p(edges["dst_port"].astype(float).clip(lower=0))
    feat["proto_tcp"] = (edges["protocol"].astype(str).str.lower() == "tcp").astype(float)
    feat["proto_udp"] = (edges["protocol"].astype(str).str.lower() == "udp").astype(float)
    for col in ["source_tcp_complete", "source_tcp_nocomplete", "source_udp_complete"]:
        feat[col] = edges[col].astype(float)
    feat["relation_frequency_prior"] = np.log1p(edges["relation_frequency_prior"].astype(float))
    feat["src_fanout_prior"] = np.log1p(edges["src_fanout_prior"].astype(float))
    feat["dst_service_indegree_prior"] = np.log1p(edges["dst_service_indegree_prior"].astype(float))
    feat["is_relation_first_seen"] = edges["is_relation_first_seen"].astype(float)
    return feat[EDGE_FEATURE_COLUMNS].to_numpy(dtype=np.float32)
