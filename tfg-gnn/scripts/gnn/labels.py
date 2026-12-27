"""Alineación de las etiquetas de validación tras construir las comunicaciones."""

from __future__ import annotations

import numpy as np
import pandas as pd


def bool_series(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.fillna(False)
    return series.astype(str).str.lower().isin({"true", "1", "yes", "y"})


def unique_join(values: pd.Series, max_items: int = 8) -> str:
    cleaned = []
    for value in values.dropna().astype(str):
        value = value.strip()
        if value and value.lower() not in {"nan", "none", "benign"} and value not in cleaned:
            cleaned.append(value)
        if len(cleaned) >= max_items:
            break
    return ";".join(cleaned)


def infer_attack_phase_from_label(label: str) -> str:
    text = str(label or "").lower()
    if not text or "benign" in text:
        return ""
    if "host_discover" in text or "network_scan" in text:
        return "network_scans"
    if "service_scan" in text:
        return "service_scans"
    if "wpscan" in text:
        return "wpscan"
    if "dirb" in text:
        return "dirb"
    if "webshell" in text or "web shell" in text:
        return "webshell"
    if "cracking" in text or "brute" in text:
        return "cracking"
    if "reverse_shell" in text or "reverse shell" in text:
        return "reverse_shell"
    if "privilege" in text:
        return "privilege_escalation"
    if "exfiltration" in text or "dnsteal" in text:
        return "dnsteal"
    if "service_stop" in text or "service stop" in text:
        return "service_stop"
    return ""


def build_ground_truth(netflow: pd.DataFrame, validation: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    val_cols = ["flow_id", "is_malicious", "is_attacker_flow", "label", "attack_phase"]
    available = [c for c in val_cols if c in validation.columns]
    base_columns = ["flow_id", "start_time", "window_id", "window_start", "src_ip", "dst_ip", "dst_port", "protocol"]
    if "serviceId" in netflow.columns:
        base_columns.append("serviceId")
    if len(netflow) != len(validation) or netflow["flow_id"].isna().any():
        raise ValueError("Los flujos y sus etiquetas deben corresponderse uno a uno.")
    merged = netflow[base_columns].merge(
        validation[available], on="flow_id", how="left", validate="one_to_one", indicator=True,
    )
    if not merged.pop("_merge").eq("both").all():
        raise ValueError("Hay flujos sin etiqueta de referencia.")
    merged["is_malicious"] = bool_series(merged.get("is_malicious", pd.Series(False, index=merged.index)))
    merged["is_attacker_flow"] = bool_series(merged.get("is_attacker_flow", pd.Series(False, index=merged.index)))
    if "label" not in merged.columns:
        merged["label"] = ""
    if "attack_phase" not in merged.columns:
        merged["attack_phase"] = ""
    merged["attack_phase"] = merged["attack_phase"].fillna("").astype(str)
    inferred_phase = merged["label"].fillna("").astype(str).map(infer_attack_phase_from_label)
    merged["attack_phase"] = np.where(merged["attack_phase"].str.strip() == "", inferred_phase, merged["attack_phase"])
    merged["ground_truth_anomaly"] = merged["is_malicious"] | merged["is_attacker_flow"]
    merged["validationJoinKey"] = merged["window_id"].astype(str) + "|" + merged["src_ip"].astype(str) + "|" + merged["dst_ip"].astype(str) + "|" + merged["dst_port"].astype(str) + "|" + merged["protocol"].astype(str)
    rel_truth = (
        merged.groupby("validationJoinKey", as_index=False)
        .agg(
            ground_truth_anomaly=("ground_truth_anomaly", "max"),
            malicious_flows_eval=("is_malicious", "sum"),
            attacker_flows_eval=("is_attacker_flow", "sum"),
            label_summary=("label", unique_join),
            attack_phase=("attack_phase", unique_join),
        )
    )
    return rel_truth, merged
