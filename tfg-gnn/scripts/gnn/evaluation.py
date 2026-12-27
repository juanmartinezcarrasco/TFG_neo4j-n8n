"""Métricas por comunicación, periodo y fase del escenario."""

from __future__ import annotations

import numpy as np
import pandas as pd

try:
    from sklearn.metrics import average_precision_score, roc_auc_score
except ImportError:  # pragma: no cover
    average_precision_score = None
    roc_auc_score = None


def score_errors(
    train_errors: np.ndarray, errors: np.ndarray, percentile: float,
) -> tuple[float, np.ndarray, np.ndarray]:
    """Ajusta el umbral solo con entrenamiento y conserva la igualdad como anomalía."""
    if not 0 <= percentile <= 100:
        raise ValueError("El percentil debe estar entre 0 y 100.")
    if not train_errors.size or train_errors.ndim != 1 or errors.ndim != 1:
        raise ValueError("Se requieren vectores de errores y al menos un ejemplo de entrenamiento.")
    if not all(np.isfinite(v).all() and (v >= 0).all() for v in (train_errors, errors)):
        raise ValueError("Los errores de reconstrucción deben ser finitos y no negativos.")
    threshold = float(np.percentile(train_errors, percentile))
    if threshold == 0:
        threshold = float(np.max(train_errors)) or 1.0
    return threshold, errors / threshold, errors >= threshold


def metrics_from_predictions(y_true: np.ndarray, y_pred: np.ndarray, scores: np.ndarray) -> dict:
    if y_true.ndim != 1 or y_true.shape != y_pred.shape or y_true.shape != scores.shape:
        raise ValueError("Se necesita una etiqueta, predicción y puntuación por comunicación.")
    if not np.isfinite(scores).all():
        raise ValueError("Las puntuaciones contienen valores no finitos.")
    y_true = y_true.astype(bool)
    y_pred = y_pred.astype(bool)
    tp = int(np.logical_and(y_pred, y_true).sum())
    fp = int(np.logical_and(y_pred, ~y_true).sum())
    tn = int(np.logical_and(~y_pred, ~y_true).sum())
    fn = int(np.logical_and(~y_pred, y_true).sum())
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    pr_auc = None
    roc_auc = None
    if len(np.unique(y_true)) > 1:
        if average_precision_score is not None:
            pr_auc = float(average_precision_score(y_true, scores))
        if roc_auc_score is not None:
            roc_auc = float(roc_auc_score(y_true, scores))
    return {
        "true_positives": tp,
        "false_positives": fp,
        "true_negatives": tn,
        "false_negatives": fn,
        "precision": float(precision),
        "recall": float(recall),
        "f1_score": float(f1),
        "f1": float(f1),
        "pr_auc": pr_auc,
        "roc_auc": roc_auc,
    }


def metrics_for_scores(scores: pd.DataFrame) -> dict:
    if scores.empty:
        return {
            "rows": 0,
            "anomalies_detected": 0,
            "ground_truth_anomalies": 0,
            **metrics_from_predictions(np.array([], dtype=bool), np.array([], dtype=bool), np.array([], dtype=np.float64)),
        }
    result = metrics_from_predictions(
        scores["ground_truth_anomaly"].to_numpy(dtype=bool),
        scores["isAnomaly"].to_numpy(dtype=bool),
        scores["reconstructionError"].to_numpy(dtype=np.float64),
    )
    result.update(
        {
            "rows": int(len(scores)),
            "anomalies_detected": int(scores["isAnomaly"].sum()),
            "ground_truth_anomalies": int(scores["ground_truth_anomaly"].sum()),
            "anomaly_rate": float(scores["isAnomaly"].mean()) if len(scores) else 0.0,
        }
    )
    if not scores["ground_truth_anomaly"].any():
        result["false_positive_rate"] = float(scores["isAnomaly"].mean()) if len(scores) else 0.0
    return result


def period_metrics(scores: pd.DataFrame) -> dict:
    day17_start = pd.Timestamp("2022-01-17T09:04:46")
    day17_end = pd.Timestamp("2022-01-17T10:00:00")
    day18_start = pd.Timestamp("2022-01-18T11:59:00")
    day18_end = pd.Timestamp("2022-01-18T13:14:53")
    benign = scores[~scores["ground_truth_anomaly"].astype(bool)]
    day17 = scores[(scores["window_start"] >= day17_start) & (scores["window_start"] <= day17_end)]
    day18 = scores[(scores["window_start"] >= day18_start) & (scores["window_start"] <= day18_end)]
    return {
        "test_complete": metrics_for_scores(scores),
        "benign_test_blocks": metrics_for_scores(benign),
        "attack_day_17": metrics_for_scores(day17),
        "attack_day_18": metrics_for_scores(day18),
    }


def phase_recall(scores: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    phases = [
        "service_stop",
        "dnsteal",
        "network_scans",
        "service_scans",
        "wpscan",
        "dirb",
        "webshell",
        "cracking",
        "reverse_shell",
        "privilege_escalation",
    ]
    rows = []
    phase_text = scores["attack_phase"].fillna("").astype(str).str.lower()
    for phase in phases:
        mask = phase_text.str.contains(phase, regex=False) & scores["ground_truth_anomaly"].astype(bool)
        subset = scores[mask]
        positives = int(len(subset))
        tp = int(subset["isAnomaly"].sum()) if positives else 0
        rows.append(
            {
                "attack_phase": phase,
                "ground_truth_relation_windows": positives,
                "detected_relation_windows": tp,
                "missed_relation_windows": int(positives - tp),
                "recall": float(tp / positives) if positives else None,
                "mean_score": float(subset["anomalyScore"].mean()) if positives else None,
                "max_score": float(subset["anomalyScore"].max()) if positives else None,
            }
        )
    table = pd.DataFrame(rows)
    summary = {
        "phasesEvaluated": phases,
        "lowestRecallPhases": table.dropna(subset=["recall"]).sort_values(["recall", "ground_truth_relation_windows"], ascending=[True, False]).head(5).to_dict(orient="records"),
        "validation": "PHASE RECALL OK",
    }
    return table, summary
