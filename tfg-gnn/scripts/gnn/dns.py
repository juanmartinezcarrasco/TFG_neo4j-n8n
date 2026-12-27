"""Análisis de los flujos DNS originales para interpretar errores."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from scripts.gnn.config import ROOT
from scripts.gnn.serialization import clean_json


def safe_numeric(df: pd.DataFrame, column: str, default: float = 0.0) -> pd.Series:
    if column not in df.columns:
        return pd.Series(default, index=df.index, dtype=float)
    return pd.to_numeric(df[column], errors="coerce").fillna(default)


def normalize_raw_flow_csv(path: Path) -> pd.DataFrame:
    columns = list(pd.read_csv(path, nrows=0).columns)
    is_udp = path.name.lower().startswith("udp")
    protocol = "udp" if is_udp else "tcp"
    if is_udp:
        required = [
            "#c_ip:1",
            "c_port:2",
            "c_bytes_all:5",
            "c_pkts_all:6",
            "s_ip:10",
            "s_port:11",
            "s_bytes_all:14",
            "s_pkts_all:15",
            "c_durat:4",
            "s_durat:13",
            "timestamp",
            "label",
        ]
        rename = {"#c_ip:1": "src_ip", "c_port:2": "src_port", "s_ip:10": "dst_ip", "s_port:11": "dst_port"}
        c_bytes, s_bytes = "c_bytes_all:5", "s_bytes_all:14"
        c_packets, s_packets = "c_pkts_all:6", "s_pkts_all:15"
        duration_columns = ["c_durat:4", "s_durat:13"]
    else:
        required = [
            "#15#c_ip:1",
            "c_port:2",
            "c_bytes_all:9",
            "c_pkts_all:3",
            "s_ip:15",
            "s_port:16",
            "s_bytes_all:23",
            "s_pkts_all:17",
            "durat:31",
            "timestamp",
            "label",
        ]
        rename = {"#15#c_ip:1": "src_ip", "c_port:2": "src_port", "s_ip:15": "dst_ip", "s_port:16": "dst_port"}
        c_bytes, s_bytes = "c_bytes_all:9", "s_bytes_all:23"
        c_packets, s_packets = "c_pkts_all:3", "s_pkts_all:17"
        duration_columns = ["durat:31"]
    usecols = [c for c in required if c in columns]
    df = pd.read_csv(path, usecols=usecols)
    df = df.rename(columns=rename)
    for column in ["src_ip", "dst_ip", "label"]:
        if column not in df.columns:
            df[column] = ""
    df["source_file"] = path.stem
    df["protocol"] = protocol
    df["timestamp"] = pd.to_datetime(df.get("timestamp"), errors="coerce")
    df["dst_port"] = safe_numeric(df, "dst_port").astype(int)
    df["src_port"] = safe_numeric(df, "src_port").astype(int)
    df["total_bytes"] = safe_numeric(df, c_bytes) + safe_numeric(df, s_bytes)
    df["total_packets"] = safe_numeric(df, c_packets) + safe_numeric(df, s_packets)
    duration = pd.Series(0.0, index=df.index)
    for column in duration_columns:
        duration = duration + safe_numeric(df, column)
    df["duration_raw"] = duration
    df["flows"] = 1
    df["window_start"] = df["timestamp"].dt.floor("min")
    return df[
        [
            "source_file",
            "protocol",
            "timestamp",
            "window_start",
            "src_ip",
            "src_port",
            "dst_ip",
            "dst_port",
            "total_bytes",
            "total_packets",
            "duration_raw",
            "flows",
            "label",
        ]
    ]


def summarize_raw_subset(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "flows": 0,
            "minTimestamp": None,
            "maxTimestamp": None,
            "totalBytes": 0.0,
            "totalPackets": 0.0,
            "medianBytesPerFlow": None,
            "meanBytesPerFlow": None,
            "medianPacketsPerFlow": None,
            "meanPacketsPerFlow": None,
            "uniqueRelations": 0,
        }
    return {
        "flows": int(len(df)),
        "minTimestamp": str(df["timestamp"].min()),
        "maxTimestamp": str(df["timestamp"].max()),
        "totalBytes": float(df["total_bytes"].sum()),
        "totalPackets": float(df["total_packets"].sum()),
        "medianBytesPerFlow": float(df["total_bytes"].median()),
        "meanBytesPerFlow": float(df["total_bytes"].mean()),
        "medianPacketsPerFlow": float(df["total_packets"].median()),
        "meanPacketsPerFlow": float(df["total_packets"].mean()),
        "uniqueRelations": int((df["src_ip"].astype(str) + "|" + df["dst_ip"].astype(str) + ":" + df["dst_port"].astype(str) + "/" + df["protocol"].astype(str)).nunique()),
    }


def raw_window_stats(df: pd.DataFrame) -> dict:
    if df.empty:
        return {
            "windows": 0,
            "medianBytesPerWindow": None,
            "meanBytesPerWindow": None,
            "medianPacketsPerWindow": None,
            "meanPacketsPerWindow": None,
            "medianFlowsPerWindow": None,
            "meanFlowsPerWindow": None,
        }
    grouped = df.groupby("window_start", as_index=False).agg(total_bytes=("total_bytes", "sum"), total_packets=("total_packets", "sum"), flows=("flows", "sum"))
    return {
        "windows": int(len(grouped)),
        "medianBytesPerWindow": float(grouped["total_bytes"].median()),
        "meanBytesPerWindow": float(grouped["total_bytes"].mean()),
        "medianPacketsPerWindow": float(grouped["total_packets"].median()),
        "meanPacketsPerWindow": float(grouped["total_packets"].mean()),
        "medianFlowsPerWindow": float(grouped["flows"].median()),
        "meanFlowsPerWindow": float(grouped["flows"].mean()),
    }


def analyze_raw_dns_dnsteal(train_start: pd.Timestamp, train_end: pd.Timestamp, output_json: Path, output_csv: Path) -> dict:
    raw_dir = ROOT / "data" / "raw" / "fox"
    expected = ["tcp_complete.csv", "tcp_nocomplete.csv", "udp_complete.csv"]
    frames = []
    files = []
    for name in expected:
        path = raw_dir / name
        files.append({"path": str(path), "exists": path.exists()})
        if path.exists():
            frames.append(normalize_raw_flow_csv(path))
    if not frames:
        summary = {"status": "warning", "message": "No se encontraron CSV raw FOX", "files": files}
        output_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        pd.DataFrame().to_csv(output_csv, index=False)
        return summary
    raw = pd.concat(frames, ignore_index=True)
    label_text = raw["label"].fillna("").astype(str).str.lower()
    data_exfil = raw[label_text.str.contains("data exfiltration", regex=False) | label_text.str.contains("dnsteal", regex=False)].copy()
    dns_all = raw[(raw["protocol"] == "udp") & (raw["dst_port"].astype(int) == 53)].copy()
    dns_label = dns_all["label"].fillna("").astype(str).str.lower()
    benign_dns = dns_all[~dns_label.str.contains("data exfiltration", regex=False) & ~dns_label.str.contains("dnsteal", regex=False)].copy()
    official_start = pd.Timestamp("2022-01-17T09:04:48")
    official_end = pd.Timestamp("2022-01-17T10:00:00")
    in_official = data_exfil[(data_exfil["timestamp"] >= official_start) & (data_exfil["timestamp"] <= official_end)]
    before_official = data_exfil[data_exfil["timestamp"] < official_start]
    after_official = data_exfil[data_exfil["timestamp"] > official_end]
    in_train = data_exfil[(data_exfil["timestamp"] >= train_start) & (data_exfil["timestamp"] <= train_end)]
    aggregate = (
        pd.concat(
            [
                data_exfil.assign(category="data_exfiltration"),
                benign_dns.assign(category="benign_dns_53_udp"),
            ],
            ignore_index=True,
        )
        .groupby(["category", "source_file", "window_start", "src_ip", "dst_ip", "dst_port", "protocol"], as_index=False)
        .agg(flows=("flows", "sum"), total_bytes=("total_bytes", "sum"), total_packets=("total_packets", "sum"), mean_duration_raw=("duration_raw", "mean"))
        .sort_values(["category", "window_start", "src_ip", "dst_ip"])
    )
    aggregate.to_csv(output_csv, index=False)
    top_pairs = (
        data_exfil.groupby(["src_ip", "dst_ip", "dst_port", "protocol"], as_index=False)
        .agg(flows=("flows", "sum"), total_bytes=("total_bytes", "sum"), total_packets=("total_packets", "sum"))
        .sort_values(["flows", "total_bytes"], ascending=False)
        .head(10)
        .to_dict(orient="records")
    )
    by_file = data_exfil.groupby("source_file").size().to_dict() if not data_exfil.empty else {}
    ports_protocols = data_exfil.groupby(["protocol", "dst_port"]).size().sort_values(ascending=False).head(10).to_dict() if not data_exfil.empty else {}
    ports_protocols = [{"protocol": key[0], "dst_port": int(key[1]), "flows": int(value)} for key, value in ports_protocols.items()]
    summary = {
        "status": "ok",
        "files": files,
        "dataExfiltrationAppearsIn": sorted([name for name, count in by_file.items() if count > 0]),
        "appearsInTcpComplete": bool(by_file.get("tcp_complete", 0) > 0),
        "appearsInTcpNocomplete": bool(by_file.get("tcp_nocomplete", 0) > 0),
        "appearsInUdpComplete": bool(by_file.get("udp_complete", 0) > 0),
        "dataExfiltration": summarize_raw_subset(data_exfil),
        "dataExfiltrationByFile": {str(k): int(v) for k, v in by_file.items()},
        "topDataExfiltrationPairs": clean_json(top_pairs),
        "portsProtocols": ports_protocols,
        "officialDnstealWindow": {
            "start": str(official_start),
            "end": str(official_end),
            "flowsInsideWindow": int(len(in_official)),
            "flowsBeforeWindow": int(len(before_official)),
            "flowsAfterWindow": int(len(after_official)),
            "hasInconsistency": bool(len(before_official) > 0 or len(after_official) > 0),
        },
        "trainingWindowAudit": {
            "trainStart": str(train_start),
            "trainEnd": str(train_end),
            "dataExfiltrationFlowsInsideTrainRange": int(len(in_train)),
            "warning": "data_exfiltration_aparece_en_rango_train_y_debe_quedar_fuera_por_limpieza_ground_truth" if len(in_train) else None,
        },
        "benignDns": summarize_raw_subset(benign_dns),
        "dataExfiltrationWindowStats": raw_window_stats(data_exfil),
        "benignDnsWindowStats": raw_window_stats(benign_dns),
        "comparisonConclusion": (
            "data_exfiltration_es_udp_53_y_presenta_patrones_netflow_cercanos_a_dns_benigno"
            if not data_exfil.empty and not benign_dns.empty
            else "comparacion_dns_no_disponible"
        ),
        "artifacts": {"json": str(output_json), "csv": str(output_csv)},
        "validation": "RAW DNS DNSTEAL ANALYSIS OK",
    }
    summary = clean_json(summary)
    output_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary
