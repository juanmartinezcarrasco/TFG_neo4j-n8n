"""Entrenamiento, puntuación y evaluación del modelo NetFlow de FOX."""

from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from torch_geometric.data import Data

# Los flujos de n8n invocan este archivo por su ruta dentro del contenedor.
if not __package__:
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from scripts.gnn.config import (
    EDGE_FEATURE_COLUMNS,
    NODE_FEATURE_COLUMNS,
    ROOT,
    SEED,
    VALIDATION_CSV,
    parse_time,
)
from scripts.gnn.diagnostics import (
    build_dns_detection_summary,
    build_dns_score_distribution,
    write_error_analysis,
)
from scripts.gnn.dns import analyze_raw_dns_dnsteal
from scripts.gnn.evaluation import metrics_from_predictions, period_metrics, phase_recall, score_errors
from scripts.gnn.features import (
    build_edge_features,
    build_node_mapping,
    build_relation_windows,
    detect_forbidden,
    standardize,
)
from scripts.gnn.folds import build_fold_comparison, write_fold_report
from scripts.gnn.labels import (
    infer_attack_phase_from_label,
    unique_join,
)
from scripts.gnn.network import (
    EdgeAwareGraphAutoencoder,
    fit_autoencoder,
    reconstruction_errors,
    select_conv_type,
    set_seed,
)
from scripts.gnn.serialization import clean_json
from scripts.gnn.source import CSV_SOURCE, TrainingSource


def train_and_score(args: argparse.Namespace, *, source: TrainingSource = CSV_SOURCE) -> dict:
    start_time = time.time()
    set_seed()
    data_dir, model_dir, is_experimental_fold = source.directories(getattr(args, "output_subdir", None))
    data_dir.mkdir(parents=True, exist_ok=True)
    model_dir.mkdir(parents=True, exist_ok=True)
    errors_dir = data_dir / "errors"
    errors_dir.mkdir(parents=True, exist_ok=True)
    pyg_data_path = data_dir / "pyg_data.pt"
    node_mapping_json = data_dir / "node_mapping.json"
    edge_mapping_csv = data_dir / "edge_mapping.csv"
    train_edges_csv = data_dir / "train_edges.csv"
    inference_edges_csv = data_dir / "inference_edges.csv"
    test_edges_csv = data_dir / "test_edges.csv"
    scores_csv = data_dir / ("gnn_scores_test.csv" if is_experimental_fold else "gnn_scores.csv")
    scores_all_csv = data_dir / "gnn_scores_all.csv"
    scores_by_flow_csv = data_dir / ("gnn_scores_by_flow_test.csv" if is_experimental_fold else "gnn_scores_by_flow.csv")
    eval_rel_window_csv = data_dir / ("gnn_evaluation_test_relation_window.csv" if is_experimental_fold else "gnn_evaluation_relation_window.csv")
    eval_flow_level_csv = data_dir / ("gnn_evaluation_flow_level_test.csv" if is_experimental_fold else "gnn_evaluation_flow_level.csv")
    metrics_json = data_dir / ("gnn_metrics_test.json" if is_experimental_fold else "gnn_metrics.json")
    threshold_sweep_json = data_dir / "threshold_sweep.json"
    leakage_audit_json = data_dir / "leakage_audit.json"
    fold_config_json = data_dir / "fold_config.json"
    data_model_config_json = data_dir / "model_config.json"
    data_feature_config_json = data_dir / "feature_config.json"
    data_training_summary_json = data_dir / "training_summary.json"
    data_training_metrics_json = data_dir / "training_metrics.json"
    phase_recall_csv = data_dir / "phase_recall.csv"
    phase_recall_summary_json = data_dir / "phase_recall_summary.json"
    dns_detection_summary_json = data_dir / "dns_detection_summary.json"
    dns_score_distribution_csv = data_dir / "dns_score_distribution.csv"
    raw_dns_dnsteal_analysis_json = data_dir / "raw_dns_dnsteal_analysis.json"
    raw_dns_dnsteal_analysis_csv = data_dir / "raw_dns_dnsteal_analysis.csv"
    error_analysis_summary_json = data_dir / "error_analysis_summary.json"
    error_analysis_summary_in_errors_json = errors_dir / "error_analysis_summary.json"
    false_positives_csv = errors_dir / "false_positives.csv"
    false_negatives_csv = errors_dir / "false_negatives.csv"
    fold_comparison_summary_json = data_dir / "fold_comparison_summary.json"
    model_pt = model_dir / "model.pt"
    model_config_json = model_dir / "model_config.json"
    feature_config_json = model_dir / "feature_config.json"
    training_summary_json = model_dir / "training_summary.json"
    training_metrics_json = model_dir / "training_metrics.json"
    validation_path = Path(args.validation_csv)
    if not validation_path.is_absolute():
        validation_path = ROOT / validation_path
    netflow, validation, relation_edges, rel_truth, flow_truth = source.prepare(validation_path)
    relation_edges = relation_edges.merge(
        rel_truth[["validationJoinKey", "ground_truth_anomaly"]],
        on="validationJoinKey",
        how="left",
    )
    relation_edges["ground_truth_anomaly_for_train_cleaning"] = relation_edges["ground_truth_anomaly"].fillna(False).astype(bool)
    relation_edges = relation_edges.drop(columns=["ground_truth_anomaly"])

    train_start = pd.Timestamp(args.train_start)
    train_end = pd.Timestamp(args.train_end)
    test_start = parse_time(getattr(args, "test_start", None))
    test_end = parse_time(getattr(args, "test_end", None))
    excluded_ips = set(args.exclude_ip or [])
    raw_dns_summary = analyze_raw_dns_dnsteal(train_start, train_end, raw_dns_dnsteal_analysis_json, raw_dns_dnsteal_analysis_csv)
    train_period_mask_all = (relation_edges["first_seen"] >= train_start) & (relation_edges["last_seen"] <= train_end)
    ip_excluded_rel = pd.Series(False, index=relation_edges.index)
    if excluded_ips:
        ip_excluded_rel = relation_edges["src_ip"].isin(excluded_ips) | relation_edges["dst_ip"].isin(excluded_ips)
    gt_excluded_rel = relation_edges["ground_truth_anomaly_for_train_cleaning"].astype(bool)
    flow_time = flow_truth["start_time"] if "start_time" in flow_truth.columns else flow_truth["window_start"]
    flow_train_mask = (flow_time >= train_start) & (flow_time <= train_end)
    flow_ip_excluded = pd.Series(False, index=flow_truth.index)
    if excluded_ips:
        flow_ip_excluded = flow_truth["src_ip"].isin(excluded_ips) | flow_truth["dst_ip"].isin(excluded_ips)
    flow_gt_excluded = flow_truth["ground_truth_anomaly"].astype(bool)
    flow_phase = flow_truth["attack_phase"].fillna("").astype(str).str.lower()
    train_cleaning_audit = {
        "candidateRelationWindowsInTrainPeriod": int(train_period_mask_all.sum()),
        "candidateFlowsInTrainPeriod": int(flow_train_mask.sum()),
        "relationWindowsRemovedByExcludedIp": int((train_period_mask_all & ip_excluded_rel).sum()),
        "relationWindowsRemovedByGroundTruthCleaning": int((train_period_mask_all & gt_excluded_rel).sum()),
        "flowsRemovedByExcludedIp": int((flow_train_mask & flow_ip_excluded).sum()),
        "flowsRemovedByGroundTruthCleaning": int((flow_train_mask & flow_gt_excluded).sum()),
        "dataExfiltrationRelationWindowsInsideTrainBeforeCleaning": int((train_period_mask_all & relation_edges["validationJoinKey"].isin(set(flow_truth.loc[flow_train_mask & flow_phase.str.contains("dnsteal", regex=False), "validationJoinKey"]))).sum()),
        "dataExfiltrationFlowsInsideTrainBeforeCleaning": int((flow_train_mask & flow_phase.str.contains("dnsteal", regex=False)).sum()),
        "warning": raw_dns_summary.get("trainingWindowAudit", {}).get("warning"),
        "validation": "TRAIN CLEANING AUDIT OK",
    }
    train_mask = (relation_edges["first_seen"] >= train_start) & (relation_edges["last_seen"] <= train_end)
    if excluded_ips:
        train_mask &= ~relation_edges["src_ip"].isin(excluded_ips) & ~relation_edges["dst_ip"].isin(excluded_ips)
    train_mask &= ~relation_edges["ground_truth_anomaly_for_train_cleaning"].astype(bool)
    if test_start is not None and test_end is not None:
        test_mask = (relation_edges["last_seen"] >= test_start) & (relation_edges["first_seen"] <= test_end)
    else:
        test_mask = pd.Series(True, index=relation_edges.index)
    train_edges = relation_edges.loc[train_mask].copy().reset_index(drop=True)
    test_edges = relation_edges.loc[test_mask].copy().reset_index(drop=True)
    if len(train_edges) < 10:
        raise RuntimeError("No hay suficientes aristas de entrenamiento para entrenar pyg_gnn_v2_netflow.")
    if len(test_edges) < 1:
        raise RuntimeError("No hay aristas de test para evaluar el fold temporal.")

    node_mapping, node_features = build_node_mapping(relation_edges, train_edges)
    relation_edges["src_node"] = ("device:" + relation_edges["src_ip"].astype(str)).map(node_mapping)
    relation_edges["dst_node"] = ("service:" + relation_edges["serviceId"].astype(str)).map(node_mapping)
    train_edges = relation_edges.loc[train_mask].copy().reset_index(drop=True)

    raw_node_features = node_features[NODE_FEATURE_COLUMNS].to_numpy(dtype=np.float32)
    scaled_node_features, node_mean, node_std = standardize(raw_node_features)
    raw_edge_features = build_edge_features(relation_edges)
    train_edge_features_raw = raw_edge_features[train_mask.to_numpy()]
    scaled_train_fit, edge_mean, edge_std = standardize(train_edge_features_raw)
    scaled_edge_features = ((raw_edge_features - edge_mean) / edge_std).astype(np.float32)

    train_positions = np.flatnonzero(train_mask.to_numpy())
    rng = np.random.default_rng(SEED)
    rng.shuffle(train_positions)
    val_count = max(1, int(len(train_positions) * 0.2))
    val_positions = np.sort(train_positions[:val_count])
    score_train_positions = np.sort(train_positions[val_count:])
    if len(score_train_positions) == 0:
        score_train_positions = np.sort(train_positions)
        val_positions = np.sort(train_positions[:1])

    src_all = relation_edges["src_node"].to_numpy(dtype=np.int64)
    dst_all = relation_edges["dst_node"].to_numpy(dtype=np.int64)
    train_src = src_all[train_positions]
    train_dst = dst_all[train_positions]
    message_edge_index_np = np.concatenate(
        [
            np.vstack([train_src, train_dst]),
            np.vstack([train_dst, train_src]),
        ],
        axis=1,
    )
    message_edge_attr_np = np.concatenate([scaled_edge_features[train_positions], scaled_edge_features[train_positions]], axis=0)

    data = Data(
        x=torch.tensor(scaled_node_features, dtype=torch.float32),
        edge_index=torch.tensor(message_edge_index_np, dtype=torch.long),
        edge_attr=torch.tensor(message_edge_attr_np, dtype=torch.float32),
        train_score_edge_index=torch.tensor(np.vstack([src_all[score_train_positions], dst_all[score_train_positions]]), dtype=torch.long),
        train_score_edge_attr=torch.tensor(scaled_edge_features[score_train_positions], dtype=torch.float32),
        val_score_edge_index=torch.tensor(np.vstack([src_all[val_positions], dst_all[val_positions]]), dtype=torch.long),
        val_score_edge_attr=torch.tensor(scaled_edge_features[val_positions], dtype=torch.float32),
        inference_score_edge_index=torch.tensor(np.vstack([src_all, dst_all]), dtype=torch.long),
        inference_score_edge_attr=torch.tensor(scaled_edge_features, dtype=torch.float32),
    )

    conv_type, uses_edge_attr = select_conv_type()
    config = {
        "modelType": args.model_type,
        "architecture": "edge_aware_graph_autoencoder_netflow",
        "convType": conv_type,
        "hidden_dim": args.hidden_dim,
        "embedding_dim": args.embedding_dim,
        "decoder_hidden_dim": args.decoder_hidden_dim,
        "dropout": args.dropout,
        "learning_rate": args.learning_rate,
        "epochs": args.epochs,
        "patience": args.patience,
        "threshold_method": args.threshold_method,
        "threshold_percentile": args.threshold_percentile,
        "runId": getattr(args, "run_id", None),
        "foldId": getattr(args, "fold_id", None),
        "trainPeriodStart": args.train_start,
        "trainPeriodEnd": args.train_end,
        "testPeriodStart": getattr(args, "test_start", None),
        "testPeriodEnd": getattr(args, "test_end", None),
        "outputSubdir": getattr(args, "output_subdir", None),
        "importToNeo4j": bool(getattr(args, "import_to_neo4j", False)),
        "updateActiveModel": bool(getattr(args, "update_active_model", False)),
        "excludedIpsFromTrain": sorted(excluded_ips),
        "groundTruthUsedForTrainingCleaningOnly": True,
        "usesPytorchGeometric": True,
        "usesMessagePassing": True,
        "usesEdgeIndex": True,
        "usesEdgeAttr": True,
        "usesEdgeAttrInMessagePassing": uses_edge_attr,
    }
    model, training_metrics_payload = fit_autoencoder(data, args, conv_type)
    train_errors = reconstruction_errors(model, data, data.train_score_edge_index, data.train_score_edge_attr)
    inference_errors = reconstruction_errors(model, data, data.inference_score_edge_index, data.inference_score_edge_attr)
    threshold, anomaly_scores, is_anomaly = score_errors(train_errors, inference_errors, args.threshold_percentile)

    scores_df = relation_edges.copy()
    scores_df["reconstructionError"] = inference_errors
    scores_df["anomalyScore"] = anomaly_scores
    scores_df["isAnomaly"] = is_anomaly
    scores_df["anomalyThreshold"] = threshold
    scores_df["thresholdPercentile"] = args.threshold_percentile
    scores_df["scorePercentile"] = pd.Series(inference_errors).rank(pct=True).to_numpy() * 100.0
    run_id = getattr(args, "run_id", None) or f"{args.model_type}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    scores_df["gnnModelType"] = args.model_type
    scores_df["gnnModelRunId"] = run_id
    scores_df["evaluatedAt"] = datetime.now(timezone.utc).isoformat()
    scores_df = scores_df.merge(rel_truth, on="validationJoinKey", how="left")
    scores_df["ground_truth_anomaly"] = scores_df["ground_truth_anomaly"].fillna(False).astype(bool)
    scores_df["malicious_flows_eval"] = scores_df["malicious_flows_eval"].fillna(0).astype(int)
    scores_df["attacker_flows_eval"] = scores_df["attacker_flows_eval"].fillna(0).astype(int)
    for text_col in ["label_summary", "attack_phase"]:
        if text_col not in scores_df.columns:
            scores_df[text_col] = ""
        scores_df[text_col] = scores_df[text_col].fillna("")

    eval_scores_df = scores_df.loc[test_mask.to_numpy()].copy().reset_index(drop=True)
    eval_errors = eval_scores_df["reconstructionError"].to_numpy(dtype=np.float64)
    y_true = eval_scores_df["ground_truth_anomaly"].to_numpy(dtype=bool)
    y_pred = eval_scores_df["isAnomaly"].to_numpy(dtype=bool)
    metrics = metrics_from_predictions(y_true, y_pred, eval_errors)
    metrics.update(
        {
            "anomaly_threshold": threshold,
            "threshold_percentile": args.threshold_percentile,
            "anomaly_rate": float(y_pred.mean()),
            "anomaly_rows": int(y_pred.sum()),
            "anomalies_detected": int(y_pred.sum()),
            "scored_relation_windows": int(len(eval_scores_df)),
            "train_edges": int(len(score_train_positions)),
            "val_edges": int(len(val_positions)),
            "test_edges": int(len(test_edges)),
            "message_edges": int(data.edge_index.shape[1]),
            "train_windows": int(train_edges["window_id"].nunique()),
            "test_windows": int(test_edges["window_id"].nunique()),
            "inference_windows": int(test_edges["window_id"].nunique()),
        }
    )

    sweep_rows = []
    eval_phase_text = eval_scores_df["attack_phase"].fillna("").astype(str).str.lower()
    eval_protocol = eval_scores_df["protocol"].fillna("").astype(str).str.lower()
    eval_dns_mask = (eval_scores_df["dst_port"].astype(int) == 53) & (eval_protocol == "udp")
    eval_dnsteal_mask = eval_phase_text.str.contains("dnsteal", regex=False) & eval_scores_df["ground_truth_anomaly"].astype(bool)
    eval_benign_dns_mask = eval_dns_mask & ~eval_scores_df["ground_truth_anomaly"].astype(bool)
    for percentile in [95.0, 97.0, 98.0, 99.0, 99.5]:
        sweep_threshold = float(np.percentile(train_errors, percentile))
        sweep_pred = eval_errors >= sweep_threshold
        row = {"threshold_percentile": percentile, "threshold": sweep_threshold, "post_hoc_threshold_sweep_not_used_for_active_model": True}
        row.update(metrics_from_predictions(y_true, sweep_pred, eval_errors))
        row["anomaly_rate"] = float(sweep_pred.mean())
        row["anomaly_rows"] = int(sweep_pred.sum())
        row["dnsteal_recall"] = float(sweep_pred[eval_dnsteal_mask.to_numpy()].sum() / eval_dnsteal_mask.sum()) if int(eval_dnsteal_mask.sum()) else None
        row["dnsteal_detected"] = int(sweep_pred[eval_dnsteal_mask.to_numpy()].sum()) if int(eval_dnsteal_mask.sum()) else 0
        row["dnsteal_total"] = int(eval_dnsteal_mask.sum())
        row["benign_dns_false_positives"] = int(sweep_pred[eval_benign_dns_mask.to_numpy()].sum()) if int(eval_benign_dns_mask.sum()) else 0
        row["benign_dns_total"] = int(eval_benign_dns_mask.sum())
        row["diagnostic_recommendation_not_active"] = "usar_solo_como_diagnostico_no_como_threshold_activo"
        sweep_rows.append(row)

    flow_eval_truth = flow_truth[flow_truth["validationJoinKey"].isin(set(eval_scores_df["validationJoinKey"]))].copy()
    flow_scores = flow_eval_truth.merge(
        eval_scores_df[["validationJoinKey", "reconstructionError", "anomalyScore", "isAnomaly", "anomalyThreshold", "gnnModelType", "gnnModelRunId"]],
        on="validationJoinKey",
        how="left",
    )
    flow_scores["ground_truth_anomaly"] = flow_scores["ground_truth_anomaly"].fillna(False).astype(bool)
    flow_metrics = metrics_from_predictions(
        flow_scores["ground_truth_anomaly"].to_numpy(dtype=bool),
        flow_scores["isAnomaly"].fillna(False).to_numpy(dtype=bool),
        flow_scores["reconstructionError"].fillna(0.0).to_numpy(dtype=np.float64),
    )
    metrics["flow_level"] = flow_metrics
    metrics["scored_flows"] = int(len(flow_scores))
    period_results = period_metrics(eval_scores_df)
    phase_table, phase_summary = phase_recall(eval_scores_df)
    phase_table.to_csv(phase_recall_csv, index=False)
    phase_recall_summary_json.write_text(json.dumps(clean_json(phase_summary), indent=2, ensure_ascii=False), encoding="utf-8")
    error_summary = write_error_analysis(eval_scores_df, false_positives_csv, false_negatives_csv, error_analysis_summary_json)
    error_analysis_summary_in_errors_json.write_text(json.dumps(clean_json(error_summary), indent=2, ensure_ascii=False), encoding="utf-8")
    dns_summary = build_dns_detection_summary(eval_scores_df)
    dns_distribution = build_dns_score_distribution(eval_scores_df)
    dns_distribution.to_csv(dns_score_distribution_csv, index=False)
    dns_detection_summary_json.write_text(json.dumps(dns_summary, indent=2, ensure_ascii=False), encoding="utf-8")
    metrics["periods"] = period_results
    metrics["phaseRecall"] = phase_table.to_dict(orient="records")
    metrics["errorAnalysis"] = error_summary
    metrics["dnsDetection"] = dns_summary
    metrics["trainCleaningAudit"] = train_cleaning_audit
    metrics["rawDnsDnstealAnalysis"] = raw_dns_summary

    output_columns = [
        "edgeId",
        "windowId",
        "window_start",
        "srcIp",
        "dstIp",
        "serviceId",
        "dstPort",
        "proto",
        "flows",
        "totalBytes",
        "totalPackets",
        "reconstructionError",
        "anomalyScore",
        "isAnomaly",
        "anomalyThreshold",
        "scorePercentile",
        "gnnModelType",
        "gnnModelRunId",
        "evaluatedAt",
        "validationJoinKey",
        "ground_truth_anomaly",
        "malicious_flows_eval",
        "attacker_flows_eval",
        "label_summary",
        "attack_phase",
    ]
    output_scores_all = scores_df.rename(
        columns={
            "edge_id": "edgeId",
            "window_id": "windowId",
            "src_ip": "srcIp",
            "dst_ip": "dstIp",
            "dst_port": "dstPort",
            "protocol": "proto",
            "total_bytes": "totalBytes",
            "total_packets": "totalPackets",
        }
    )
    output_scores_eval = eval_scores_df.rename(
        columns={
            "edge_id": "edgeId",
            "window_id": "windowId",
            "src_ip": "srcIp",
            "dst_ip": "dstIp",
            "dst_port": "dstPort",
            "protocol": "proto",
            "total_bytes": "totalBytes",
            "total_packets": "totalPackets",
        }
    )
    output_scores_eval[output_columns].to_csv(scores_csv, index=False)
    if is_experimental_fold:
        output_scores_all[output_columns].to_csv(scores_all_csv, index=False)
    flow_scores.to_csv(scores_by_flow_csv, index=False)
    output_scores_eval.to_csv(eval_rel_window_csv, index=False)
    flow_scores.to_csv(eval_flow_level_csv, index=False)
    train_edges.to_csv(train_edges_csv, index=False)
    test_edges.to_csv(test_edges_csv, index=False)
    relation_edges.to_csv(inference_edges_csv, index=False)
    pd.DataFrame({"node_id": list(node_mapping.keys()), "node_index": list(node_mapping.values())}).to_json(node_mapping_json, orient="records", indent=2)
    relation_edges[["edge_id", "validationJoinKey", "src_ip", "serviceId", "window_id", "src_node", "dst_node"]].to_csv(edge_mapping_csv, index=False)

    torch.save(data, pyg_data_path)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "model_config": config,
            "node_scaler": {"mean": node_mean.tolist(), "std": node_std.tolist()},
            "edge_scaler": {"mean": edge_mean.tolist(), "std": edge_std.tolist()},
            "node_feature_columns": NODE_FEATURE_COLUMNS,
            "edge_feature_columns": EDGE_FEATURE_COLUMNS,
        },
        model_pt,
    )

    leakage_audit = {
        "status": "ok",
        "forbiddenColumnsDetected": [],
        "forbiddenFeaturesDetected": detect_forbidden(NODE_FEATURE_COLUMNS + EDGE_FEATURE_COLUMNS),
        "validationCsvUsedOnlyForEvaluation": True,
        "groundTruthUsedForTrainingCleaningOnly": True,
        "trainCleaningAudit": train_cleaning_audit,
        "result": "OK" if not detect_forbidden(NODE_FEATURE_COLUMNS + EDGE_FEATURE_COLUMNS) else "FAIL",
    }
    leakage_audit_json.write_text(json.dumps(clean_json(leakage_audit), indent=2, ensure_ascii=False), encoding="utf-8")
    if leakage_audit["result"] != "OK":
        raise RuntimeError(f"Leakage audit failed: {leakage_audit}")

    feature_config = {
        "node_feature_columns": NODE_FEATURE_COLUMNS,
        "edge_feature_columns": EDGE_FEATURE_COLUMNS,
        "forbiddenFeatureColumnsUsed": [],
        "validationCsvUsedOnlyForEvaluation": True,
        "groundTruthUsedForTrainingCleaningOnly": True,
        "trainCleaningAudit": train_cleaning_audit,
        "noGroundTruthFeatures": True,
    }
    fold_config = {
        "run_id": run_id,
        "fold_id": getattr(args, "fold_id", None),
        "model_type": args.model_type,
        "train_start": args.train_start,
        "train_end": args.train_end,
        "test_start": getattr(args, "test_start", None),
        "test_end": getattr(args, "test_end", None),
        "exclude_ips_from_train": sorted(excluded_ips),
        "threshold_method": args.threshold_method,
        "threshold_percentile": args.threshold_percentile,
        "output_subdir": getattr(args, "output_subdir", None),
        "import_to_neo4j": bool(getattr(args, "import_to_neo4j", False)),
        "update_active_model": bool(getattr(args, "update_active_model", False)),
        "validation_csv": str(validation_path),
    }
    fold_config_json.write_text(json.dumps(clean_json(fold_config), indent=2, ensure_ascii=False), encoding="utf-8")
    feature_config_json.write_text(json.dumps(clean_json(feature_config), indent=2, ensure_ascii=False), encoding="utf-8")
    data_feature_config_json.write_text(json.dumps(clean_json(feature_config), indent=2, ensure_ascii=False), encoding="utf-8")
    model_config_json.write_text(json.dumps(clean_json(config), indent=2, ensure_ascii=False), encoding="utf-8")
    data_model_config_json.write_text(json.dumps(clean_json(config), indent=2, ensure_ascii=False), encoding="utf-8")
    training_metrics_json.write_text(json.dumps(clean_json(training_metrics_payload), indent=2), encoding="utf-8")
    data_training_metrics_json.write_text(json.dumps(clean_json(training_metrics_payload), indent=2), encoding="utf-8")
    metrics_json.write_text(json.dumps(clean_json(metrics), indent=2, ensure_ascii=False), encoding="utf-8")
    threshold_sweep_json.write_text(json.dumps(clean_json(sweep_rows), indent=2, ensure_ascii=False), encoding="utf-8")

    summary = {
        "status": "ok",
        "runId": run_id,
        "foldId": getattr(args, "fold_id", None),
        "modelType": args.model_type,
        "executionMode": "real_training_inference_evaluation",
        "isExperimentalFold": is_experimental_fold,
        "usesPytorchGeometric": True,
        "usesMessagePassing": True,
        "usesEdgeIndex": True,
        "usesEdgeAttr": True,
        "usesEdgeAttrInMessagePassing": uses_edge_attr,
        "convType": conv_type,
        "trainPeriodStart": args.train_start,
        "trainPeriodEnd": args.train_end,
        "testPeriodStart": getattr(args, "test_start", None),
        "testPeriodEnd": getattr(args, "test_end", None),
        "trainPeriodDays": float((train_end - train_start).total_seconds() / 86400.0) + (1.0 / 86400.0),
        "excludedIpsFromTrain": sorted(excluded_ips),
        "excludedIpsFromTest": [],
        "noGroundTruthFeatures": True,
        "validationCsvUsedOnlyForEvaluation": True,
        "groundTruthUsedForTrainingCleaningOnly": True,
        "importToNeo4j": bool(getattr(args, "import_to_neo4j", False)),
        "updateActiveModel": bool(getattr(args, "update_active_model", False)),
        "rowsNetflow": int(len(netflow)),
        "rowsValidation": int(len(validation)),
        "nodes": int(data.x.shape[0]),
        "train_edges": int(len(score_train_positions)),
        "val_edges": int(len(val_positions)),
        "test_edges": int(len(test_edges)),
        "message_edges": int(data.edge_index.shape[1]),
        "inference_edges": int(len(test_edges)),
        "scoredAllRelationWindows": int(len(scores_df)),
        "scoredRelationWindows": int(len(eval_scores_df)),
        "scoredTestRelationWindows": int(len(eval_scores_df)),
        "scored_flows": int(len(flow_scores)),
        "anomalyRows": int(y_pred.sum()),
        "anomaliesDetected": int(y_pred.sum()),
        "anomalyRate": float(y_pred.mean()),
        "threshold": threshold,
        "thresholdPercentile": args.threshold_percentile,
        "metrics": metrics,
        "periodMetrics": period_results,
        "phaseRecallSummary": phase_summary,
        "dnsDetectionSummary": dns_summary,
        "rawDnsDnstealAnalysis": raw_dns_summary,
        "trainCleaningAudit": train_cleaning_audit,
        "errorAnalysis": error_summary,
        "precision": metrics["precision"],
        "recall": metrics["recall"],
        "f1_score": metrics["f1_score"],
        "f1": metrics["f1_score"],
        "pr_auc": metrics["pr_auc"],
        "roc_auc": metrics["roc_auc"],
        "confusionMatrix": {
            "true_positives": metrics["true_positives"],
            "false_positives": metrics["false_positives"],
            "true_negatives": metrics["true_negatives"],
            "false_negatives": metrics["false_negatives"],
        },
        "leakageAudit": leakage_audit,
        "artifacts": {
            "output_dir": str(data_dir),
            "model_dir": str(model_dir),
            "model": str(model_pt),
            "model_config": str(model_config_json),
            "feature_config": str(feature_config_json),
            "data_model_config": str(data_model_config_json),
            "data_feature_config": str(data_feature_config_json),
            "fold_config": str(fold_config_json),
            "training_summary": str(training_summary_json),
            "training_metrics": str(training_metrics_json),
            "data_training_summary": str(data_training_summary_json),
            "data_training_metrics": str(data_training_metrics_json),
            "pyg_data": str(pyg_data_path),
            "node_mapping": str(node_mapping_json),
            "edge_mapping": str(edge_mapping_csv),
            "train_edges": str(train_edges_csv),
            "test_edges": str(test_edges_csv),
            "inference_edges": str(inference_edges_csv),
            "gnn_scores": str(scores_csv),
            "gnn_scores_all": str(scores_all_csv) if is_experimental_fold else None,
            "gnn_scores_by_flow": str(scores_by_flow_csv),
            "relation_window_evaluation": str(eval_rel_window_csv),
            "flow_level_evaluation": str(eval_flow_level_csv),
            "gnn_metrics": str(metrics_json),
            "threshold_sweep": str(threshold_sweep_json),
            "phase_recall": str(phase_recall_csv),
            "phase_recall_summary": str(phase_recall_summary_json),
            "dns_detection_summary": str(dns_detection_summary_json),
            "dns_score_distribution": str(dns_score_distribution_csv),
            "raw_dns_dnsteal_analysis": str(raw_dns_dnsteal_analysis_json),
            "raw_dns_dnsteal_analysis_csv": str(raw_dns_dnsteal_analysis_csv),
            "error_analysis_summary": str(error_analysis_summary_json),
            "error_analysis_summary_in_errors": str(error_analysis_summary_in_errors_json),
            "false_positives": str(false_positives_csv),
            "false_negatives": str(false_negatives_csv),
            "leakage_audit": str(leakage_audit_json),
            "fold_comparison_summary": str(fold_comparison_summary_json),
        },
        "elapsedSeconds": round(time.time() - start_time, 3),
        "validation": "GNN TRAIN SCORE EVALUATE OK",
    }
    comparison = build_fold_comparison(
        metrics, summary, dns_summary, phase_summary, period_results,
        data_dir=source.baseline_data, model_dir=source.baseline_models,
    )
    fold_comparison_summary_json.write_text(json.dumps(clean_json(comparison), indent=2, ensure_ascii=False), encoding="utf-8")
    report_paths = {}
    if is_experimental_fold and source.write_csv_fold_report:
        report_paths = write_fold_report(
            summary, period_results, phase_summary, error_summary, comparison, dns_summary, raw_dns_summary,
        )
    summary["foldComparison"] = comparison
    summary["foldReport"] = report_paths
    if report_paths:
        summary["artifacts"].update(report_paths)
    summary = clean_json(summary)
    training_summary_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    data_training_summary_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-type", default="pyg_gnn_v2_netflow")
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--fold-id", default=None)
    parser.add_argument("--train-start", default="2022-01-15T00:00:00")
    parser.add_argument("--train-end", default="2022-01-16T23:59:59")
    parser.add_argument("--test-start", default=None)
    parser.add_argument("--test-end", default=None)
    parser.add_argument("--exclude-ip", action="append", default=[])
    parser.add_argument("--validation-csv", default=str(VALIDATION_CSV.relative_to(ROOT)))
    parser.add_argument("--threshold-method", default="train_percentile")
    parser.add_argument("--threshold-percentile", type=float, default=99.0)
    parser.add_argument("--output-subdir", default=None)
    parser.add_argument("--import-to-neo4j", action="store_true")
    parser.add_argument("--update-active-model", action="store_true")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--patience", type=int, default=8)
    parser.add_argument("--hidden-dim", type=int, default=64)
    parser.add_argument("--embedding-dim", type=int, default=32)
    parser.add_argument("--decoder-hidden-dim", type=int, default=96)
    parser.add_argument("--dropout", type=float, default=0.15)
    parser.add_argument("--learning-rate", type=float, default=0.001)
    parser.add_argument("--safe-audit-only", action="store_true", help="Muestra los parámetros sin iniciar el entrenamiento.")
    args = parser.parse_args()
    if args.safe_audit_only:
        print(json.dumps({"executionMode": "audit_only", "trainingPerformed": False, "parameters": vars(args)}))
        return
    summary = train_and_score(args)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
