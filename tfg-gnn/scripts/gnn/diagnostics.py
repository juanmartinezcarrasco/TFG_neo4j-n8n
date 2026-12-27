"""Diagnóstico de falsos positivos, omisiones y distribución de puntuaciones."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.gnn.serialization import clean_json


def top_counts(df: pd.DataFrame, column: str, limit: int = 10) -> list[dict]:
    if df.empty or column not in df.columns:
        return []
    counts = df[column].fillna("").astype(str).value_counts().head(limit)
    return [{"value": idx, "count": int(value)} for idx, value in counts.items()]


def false_positive_reason(row: pd.Series) -> str:
    reasons = []
    if float(row.get("total_bytes", 0) or 0) <= 0:
        reasons.append("trafico_sin_bytes_o_posible_scan")
    if int(row.get("is_relation_first_seen", 0) or 0) == 1:
        reasons.append("relacion_no_observada_en_entrenamiento")
    if float(row.get("relation_frequency_prior", 0) or 0) == 0:
        reasons.append("sin_historial_previo_de_relacion")
    if not reasons:
        reasons.append("patron_benigno_con_score_alto_por_entrenamiento_corto")
    return "; ".join(reasons)


def false_negative_reason(row: pd.Series) -> str:
    score = float(row.get("anomalyScore", 0) or 0)
    reasons = []
    if score >= 0.8:
        reasons.append("score_alto_pero_por_debajo_del_threshold")
    if float(row.get("relation_frequency_prior", 0) or 0) > 0:
        reasons.append("relacion_con_historial_parecida_a_trafico_entrenado")
    if float(row.get("total_bytes", 0) or 0) <= 0:
        reasons.append("actividad_anomala_con_pocos_o_cero_bytes")
    if not reasons:
        reasons.append("fase_o_patron_no_separado_por_el_error_de_reconstruccion")
    return "; ".join(reasons)


def score_stats(scores: pd.Series) -> dict:
    if scores.empty:
        return {"count": 0, "mean": None, "median": None, "p50": None, "p75": None, "p90": None, "p95": None, "p99": None, "max": None}
    values = scores.astype(float)
    return {
        "count": int(len(values)),
        "mean": float(values.mean()),
        "median": float(values.median()),
        "p50": float(values.quantile(0.50)),
        "p75": float(values.quantile(0.75)),
        "p90": float(values.quantile(0.90)),
        "p95": float(values.quantile(0.95)),
        "p99": float(values.quantile(0.99)),
        "max": float(values.max()),
    }


def score_percentile_against_all(scores: pd.Series, all_scores: pd.Series) -> dict:
    if scores.empty or all_scores.empty:
        return {"meanPercentile": None, "maxPercentile": None}
    all_values = np.sort(all_scores.astype(float).to_numpy())
    target = scores.astype(float).to_numpy()
    percentiles = np.searchsorted(all_values, target, side="right") / len(all_values) * 100.0
    return {"meanPercentile": float(np.mean(percentiles)), "maxPercentile": float(np.max(percentiles))}


def build_dns_detection_summary(scores: pd.DataFrame) -> dict:
    protocol = scores["protocol"].fillna("").astype(str).str.lower()
    dns_mask = (scores["dst_port"].astype(int) == 53) & (protocol == "udp")
    benign_dns = scores[dns_mask & ~scores["ground_truth_anomaly"].astype(bool)]
    malicious_dns = scores[dns_mask & scores["ground_truth_anomaly"].astype(bool)]
    phase_text = scores["attack_phase"].fillna("").astype(str).str.lower()
    dnsteal = scores[phase_text.str.contains("dnsteal", regex=False)]
    network_scans = scores[phase_text.str.contains("network_scans", regex=False)]
    service_scans = scores[phase_text.str.contains("service_scans", regex=False)]
    dnsteal_detected = dnsteal[dnsteal["isAnomaly"].astype(bool)]
    dnsteal_missed = dnsteal[~dnsteal["isAnomaly"].astype(bool)]
    malicious_dns_detected = malicious_dns[malicious_dns["isAnomaly"].astype(bool)]
    malicious_dns_missed = malicious_dns[~malicious_dns["isAnomaly"].astype(bool)]
    benign_dns_fp = benign_dns[benign_dns["isAnomaly"].astype(bool)]
    benign_scores = benign_dns["anomalyScore"].astype(float)
    dnsteal_scores = dnsteal["anomalyScore"].astype(float)
    overlap = None
    if len(benign_scores) and len(dnsteal_scores):
        benign_p95 = float(benign_scores.quantile(0.95))
        dnsteal_p95 = float(dnsteal_scores.quantile(0.95))
        benign_max = float(benign_scores.max())
        dnsteal_min = float(dnsteal_scores.min())
        overlap = {
            "benignDnsP95": benign_p95,
            "dnstealP95": dnsteal_p95,
            "benignDnsMax": benign_max,
            "dnstealMin": dnsteal_min,
            "dnstealBelowBenignDnsMax": bool(float(dnsteal_scores.max()) <= benign_max),
            "dnstealMedianBelowBenignDnsP95": bool(float(dnsteal_scores.median()) <= benign_p95),
            "interpretation": "hay_solapamiento_relevante" if float(dnsteal_scores.median()) <= benign_p95 or float(dnsteal_scores.max()) <= benign_max else "dnsteal_separa_mejor_que_dns_benigno",
        }
    summary = {
        "dnsPortProtocol": "53/udp",
        "totalBenignDnsRelations": int(len(benign_dns)),
        "totalMaliciousDnsRelations": int(len(malicious_dns)),
        "falsePositivesInBenignDns": int(len(benign_dns_fp)),
        "falseNegativesInMaliciousDns": int(len(malicious_dns_missed)),
        "dnsMaliciousRecall": float(len(malicious_dns_detected) / len(malicious_dns)) if len(malicious_dns) else None,
        "benignDnsScoreStats": score_stats(benign_dns["anomalyScore"]),
        "maliciousDnsScoreStats": score_stats(malicious_dns["anomalyScore"]),
        "dnsteal": {
            "totalRelations": int(len(dnsteal)),
            "detectedRelations": int(len(dnsteal_detected)),
            "missedRelations": int(len(dnsteal_missed)),
            "recall": float(len(dnsteal_detected) / len(dnsteal)) if len(dnsteal) else None,
            "scoreStats": score_stats(dnsteal["anomalyScore"]),
            "scorePercentileAgainstAllTest": score_percentile_against_all(dnsteal["anomalyScore"], scores["anomalyScore"]),
            "topMissedServices": top_counts(dnsteal_missed, "serviceId"),
        },
        "scoreDistributionOverlap": overlap,
        "comparison": {
            "dnstealMeanScore": float(dnsteal["anomalyScore"].mean()) if len(dnsteal) else None,
            "dnstealMaxScore": float(dnsteal["anomalyScore"].max()) if len(dnsteal) else None,
            "benignDnsMeanScore": float(benign_dns["anomalyScore"].mean()) if len(benign_dns) else None,
            "benignDnsMaxScore": float(benign_dns["anomalyScore"].max()) if len(benign_dns) else None,
            "networkScansMeanScore": float(network_scans["anomalyScore"].mean()) if len(network_scans) else None,
            "networkScansMaxScore": float(network_scans["anomalyScore"].max()) if len(network_scans) else None,
            "serviceScansMeanScore": float(service_scans["anomalyScore"].mean()) if len(service_scans) else None,
            "serviceScansMaxScore": float(service_scans["anomalyScore"].max()) if len(service_scans) else None,
        },
        "reasonHypothesis": [
            "dnsteal mantiene scores bajos frente al threshold no supervisado",
            "el puerto/protocolo 53/udp es frecuente y se parece a DNS benigno",
            "la agregacion por relacion-ventana puede diluir una senal de baja intensidad",
            "si los bytes/paquetes son parecidos al DNS normal, el error de reconstruccion no sube suficiente",
        ],
        "validation": "DNS DETECTION SUMMARY OK",
    }
    return clean_json(summary)


def build_dns_score_distribution(scores: pd.DataFrame) -> pd.DataFrame:
    protocol = scores["protocol"].fillna("").astype(str).str.lower()
    dns_mask = (scores["dst_port"].astype(int) == 53) & (protocol == "udp")
    dns = scores.loc[dns_mask].copy()
    if dns.empty:
        return pd.DataFrame(
            columns=[
                "window_id",
                "window_start",
                "src_ip",
                "dst_ip",
                "dst_port",
                "protocol",
                "serviceId",
                "dnsClass",
                "total_bytes",
                "total_packets",
                "flows",
                "anomalyScore",
                "reconstructionError",
                "isAnomaly",
                "ground_truth_anomaly",
                "label_summary",
                "attack_phase",
            ]
        )
    phase_text = dns["attack_phase"].fillna("").astype(str).str.lower()
    dns["dnsClass"] = np.where(
        phase_text.str.contains("dnsteal", regex=False),
        "dnsteal",
        np.where(dns["ground_truth_anomaly"].astype(bool), "malicious_dns_other", "benign_dns"),
    )
    columns = [
        "window_id",
        "window_start",
        "src_ip",
        "dst_ip",
        "dst_port",
        "protocol",
        "serviceId",
        "dnsClass",
        "total_bytes",
        "total_packets",
        "flows",
        "anomalyScore",
        "reconstructionError",
        "isAnomaly",
        "ground_truth_anomaly",
        "label_summary",
        "attack_phase",
    ]
    return dns[[c for c in columns if c in dns.columns]].sort_values(["window_start", "src_ip", "dst_ip"]).reset_index(drop=True)


def write_error_analysis(scores: pd.DataFrame, false_positives_csv: Path, false_negatives_csv: Path, summary_json: Path) -> dict:
    fp = scores[(scores["isAnomaly"].astype(bool)) & (~scores["ground_truth_anomaly"].astype(bool))].copy()
    fn = scores[(~scores["isAnomaly"].astype(bool)) & (scores["ground_truth_anomaly"].astype(bool))].copy()
    base_columns = [
        "window_id",
        "window_start",
        "src_ip",
        "dst_ip",
        "dst_port",
        "protocol",
        "serviceId",
        "total_bytes",
        "total_packets",
        "flows",
        "anomalyScore",
        "anomalyThreshold",
        "isAnomaly",
        "ground_truth_anomaly",
        "label_summary",
    ]
    fp["possible_reason"] = fp.apply(false_positive_reason, axis=1) if not fp.empty else []
    fn["possible_reason"] = fn.apply(false_negative_reason, axis=1) if not fn.empty else []
    if "serviceId" in fp.columns:
        fp["service_id"] = fp["serviceId"]
    if "serviceId" in fn.columns:
        fn["service_id"] = fn["serviceId"]
    fp_out = fp.rename(columns={"anomalyScore": "anomaly_score", "anomalyThreshold": "threshold", "isAnomaly": "predicted_anomaly"})
    fn_out = fn.rename(columns={"anomalyScore": "anomaly_score", "anomalyThreshold": "threshold", "isAnomaly": "predicted_anomaly", "attack_phase": "attack_phase"})
    fp_columns = [c for c in ["window_id", "window_start", "src_ip", "dst_ip", "dst_port", "protocol", "service_id", "total_bytes", "total_packets", "flows", "anomaly_score", "threshold", "predicted_anomaly", "ground_truth_anomaly", "label_summary", "possible_reason"] if c in fp_out.columns]
    fn_columns = [c for c in ["window_id", "window_start", "src_ip", "dst_ip", "dst_port", "protocol", "service_id", "total_bytes", "total_packets", "flows", "anomaly_score", "threshold", "predicted_anomaly", "ground_truth_anomaly", "attack_phase", "label_summary", "possible_reason"] if c in fn_out.columns]
    fp_out[fp_columns].to_csv(false_positives_csv, index=False)
    fn_out[fn_columns].to_csv(false_negatives_csv, index=False)
    summary = {
        "falsePositives": {
            "total": int(len(fp)),
            "topSrcIp": top_counts(fp, "src_ip"),
            "topDstIp": top_counts(fp, "dst_ip"),
            "topServices": top_counts(fp, "serviceId"),
            "topDstPorts": top_counts(fp, "dst_port"),
            "topWindows": top_counts(fp, "window_id"),
            "meanAnomalyScore": float(fp["anomalyScore"].mean()) if len(fp) else 0.0,
            "maxAnomalyScore": float(fp["anomalyScore"].max()) if len(fp) else 0.0,
            "possibleCommonCauses": top_counts(fp, "possible_reason", limit=5),
        },
        "falseNegatives": {
            "total": int(len(fn)),
            "topSrcIp": top_counts(fn, "src_ip"),
            "topDstIp": top_counts(fn, "dst_ip"),
            "topServices": top_counts(fn, "serviceId"),
            "falseNegativesByAttackPhase": top_counts(fn, "attack_phase"),
            "meanAnomalyScore": float(fn["anomalyScore"].mean()) if len(fn) else 0.0,
            "maxAnomalyScore": float(fn["anomalyScore"].max()) if len(fn) else 0.0,
            "possibleCommonCauses": top_counts(fn, "possible_reason", limit=5),
        },
        "artifacts": {
            "falsePositivesCsv": str(false_positives_csv),
            "falseNegativesCsv": str(false_negatives_csv),
        },
        "validation": "ERROR ANALYSIS OK",
    }
    summary = clean_json(summary)
    summary_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary
