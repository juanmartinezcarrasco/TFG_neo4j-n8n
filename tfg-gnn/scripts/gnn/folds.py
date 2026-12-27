"""Informe y comparación de particiones temporales."""

from __future__ import annotations

import html
import json

from scripts.gnn.config import DATA_DIR, MODEL_DIR, ROOT


def write_fold_report(summary: dict, period_results: dict, phase_summary: dict, error_summary: dict, comparison: dict, dns_summary: dict, raw_dns_summary: dict | None = None) -> dict:
    report_dir = ROOT / "data" / "reports" / "final_report"
    report_dir.mkdir(parents=True, exist_ok=True)
    fold_id = str(summary.get("foldId") or "fold").lower()
    md_path = report_dir / f"{fold_id}_report.md"
    html_path = report_dir / f"{fold_id}_report.html"
    metrics = summary["metrics"]
    phase_rows = phase_summary.get("lowestRecallPhases", [])
    day17 = period_results.get("attack_day_17", {})
    day18 = period_results.get("attack_day_18", {})
    dnsteal = dns_summary.get("dnsteal", {})
    md = [
        f"# {summary.get('foldId', 'Fold')} - Validacion temporal",
        "",
        "Este informe experimental evalua `pyg_gnn_v2_netflow` con una separacion temporal de entrenamiento/test. No sustituye al modelo activo ni importa scores a Neo4j.",
        "",
        "## Configuracion",
        f"- Train: {summary.get('trainPeriodStart')} -> {summary.get('trainPeriodEnd')}",
        f"- Test: {summary.get('testPeriodStart')} -> {summary.get('testPeriodEnd')}",
        f"- IP excluida del entrenamiento: {', '.join(summary.get('excludedIpsFromTrain', []))}",
        f"- Threshold: {summary.get('threshold'):.6f} percentil {summary.get('thresholdPercentile')}",
        "",
        "## Metricas del test",
        f"- Precision: {metrics.get('precision'):.4f}",
        f"- Recall: {metrics.get('recall'):.4f}",
        f"- F1-score: {metrics.get('f1_score'):.4f}",
        f"- PR-AUC: {metrics.get('pr_auc'):.4f}" if metrics.get("pr_auc") is not None else "- PR-AUC: no disponible",
        f"- ROC-AUC: {metrics.get('roc_auc'):.4f}" if metrics.get("roc_auc") is not None else "- ROC-AUC: no disponible",
        f"- Matriz: TP={metrics.get('true_positives')} FP={metrics.get('false_positives')} TN={metrics.get('true_negatives')} FN={metrics.get('false_negatives')}",
        "",
        "## Metricas por bloque",
        f"- Dia 17: precision={day17.get('precision')} recall={day17.get('recall')} F1={day17.get('f1_score')}",
        f"- Dia 18: precision={day18.get('precision')} recall={day18.get('recall')} F1={day18.get('f1_score')}",
        "",
        "## Analisis DNS / dnsteal",
        f"- Relaciones dnsteal: {dnsteal.get('totalRelations')}",
        f"- Detectadas: {dnsteal.get('detectedRelations')}",
        f"- No detectadas: {dnsteal.get('missedRelations')}",
        f"- Recall dnsteal: {dnsteal.get('recall')}",
        f"- Score medio dnsteal: {dnsteal.get('scoreStats', {}).get('mean')}",
        f"- Score maximo dnsteal: {dnsteal.get('scoreStats', {}).get('max')}",
        f"- Score medio DNS benigno: {dns_summary.get('benignDnsScoreStats', {}).get('mean')}",
        "",
        "## Analisis raw DNS / data exfiltration",
        f"- CSV donde aparece data exfiltration: {', '.join((raw_dns_summary or {}).get('dataExfiltrationAppearsIn', [])) if raw_dns_summary else 'no disponible'}",
        f"- Flujos data exfiltration raw: {(raw_dns_summary or {}).get('dataExfiltration', {}).get('flows')}",
        f"- Rango raw: {(raw_dns_summary or {}).get('dataExfiltration', {}).get('minTimestamp')} -> {(raw_dns_summary or {}).get('dataExfiltration', {}).get('maxTimestamp')}",
        f"- Flujos fuera de ventana oficial dnsteal: {((raw_dns_summary or {}).get('officialDnstealWindow', {}).get('flowsBeforeWindow') or 0) + ((raw_dns_summary or {}).get('officialDnstealWindow', {}).get('flowsAfterWindow') or 0)}",
        f"- Warning train: {(raw_dns_summary or {}).get('trainingWindowAudit', {}).get('warning')}",
        "",
        "## Comparacion con pipeline actual",
        f"- Pipeline actual 2 dias: F1={comparison.get('baselineCurrent', {}).get('f1_score')}, recall={comparison.get('baselineCurrent', {}).get('recall')}",
        f"- Fold 1: F1={comparison.get('fold1', {}).get('f1_score')}, recall={comparison.get('fold1', {}).get('recall')}, dnsteal={comparison.get('fold1', {}).get('dnstealRecall')}",
        f"- Fold 2: F1={comparison.get('fold2', {}).get('f1_score')}, recall={comparison.get('fold2', {}).get('recall')}, dnsteal={comparison.get('fold2', {}).get('dnstealRecall')}",
        "",
        "## Errores",
        f"- Falsos positivos: {error_summary.get('falsePositives', {}).get('total')}",
        f"- Falsos negativos: {error_summary.get('falseNegatives', {}).get('total')}",
        "",
        "## Fases con menor recall",
    ]
    for row in phase_rows:
        md.append(f"- {row.get('attack_phase')}: recall={row.get('recall')} positivos={row.get('ground_truth_relation_windows')}")
    md_path.write_text("\n".join(md) + "\n", encoding="utf-8")
    html_body = f"<h1>{html.escape(str(summary.get('foldId', 'Fold')))} - Validacion temporal</h1>" + "".join(f"<p>{html.escape(line)}</p>" for line in md[2:] if line)
    html_path.write_text(
        f"<!doctype html><html><head><meta charset='utf-8'><title>{html.escape(str(summary.get('foldId', 'Fold')))}</title>"
        "<style>body{font-family:Arial,sans-serif;max-width:1100px;margin:32px auto;background:#111;color:#eee}p{line-height:1.45}code{color:#9bd}</style>"
        f"</head><body>{html_body}</body></html>",
        encoding="utf-8",
    )
    return {"foldReportMarkdown": str(md_path), "foldReportHtml": str(html_path)}


def phase_recall_value(phase_summary: dict, phase: str) -> float | None:
    for row in phase_summary.get("lowestRecallPhases", []):
        if row.get("attack_phase") == phase:
            return row.get("recall")
    return None


def load_previous_fold_result(fold_dir_name: str, model_dir=MODEL_DIR) -> dict:
    summary_path = model_dir / "folds" / fold_dir_name / "training_summary.json"
    if not summary_path.exists():
        return {}
    try:
        previous = json.loads(summary_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    phase_rows = previous.get("metrics", {}).get("phaseRecall", [])
    dnsteal_recall = None
    for row in phase_rows:
        if row.get("attack_phase") == "dnsteal":
            dnsteal_recall = row.get("recall")
            break
    return {
        "description": previous.get("foldId"),
        "precision": previous.get("precision"),
        "recall": previous.get("recall"),
        "f1_score": previous.get("f1_score"),
        "pr_auc": previous.get("pr_auc"),
        "roc_auc": previous.get("roc_auc"),
        "anomalies": previous.get("anomalyRows"),
        "dnstealRecall": dnsteal_recall,
        "day18Recall": previous.get("periodMetrics", {}).get("attack_day_18", {}).get("recall"),
        "confusionMatrix": previous.get("confusionMatrix"),
    }


def build_fold_comparison(
    metrics: dict, summary: dict, dns_summary: dict, phase_summary: dict, period_results: dict,
    *, data_dir=DATA_DIR, model_dir=MODEL_DIR,
) -> dict:
    baseline_path = data_dir / "gnn_metrics.json"
    baseline = {}
    if baseline_path.exists():
        try:
            baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            baseline = {}
    current_fold_id = str(summary.get("foldId") or "fold").lower().replace("_", "")
    current = {
        "description": f"{summary.get('foldId')} con test temporal posterior",
        "train_days": summary.get("trainPeriodDays"),
        "test_start": summary.get("testPeriodStart"),
        "test_end": summary.get("testPeriodEnd"),
        "precision": metrics.get("precision"),
        "recall": metrics.get("recall"),
        "f1_score": metrics.get("f1_score"),
        "pr_auc": metrics.get("pr_auc"),
        "roc_auc": metrics.get("roc_auc"),
        "anomalies": metrics.get("anomaly_rows"),
        "dnstealRecall": dns_summary.get("dnsteal", {}).get("recall"),
        "day18Recall": period_results.get("attack_day_18", {}).get("recall"),
        "confusionMatrix": {
            "true_positives": metrics.get("true_positives"),
            "false_positives": metrics.get("false_positives"),
            "true_negatives": metrics.get("true_negatives"),
            "false_negatives": metrics.get("false_negatives"),
        },
    }
    comparison = {
        "baselineCurrent": {
            "description": "Pipeline v2 actual con entrenamiento de 2 dias",
            "train_days": 2,
            "precision": baseline.get("precision"),
            "recall": baseline.get("recall"),
            "f1_score": baseline.get("f1_score"),
            "pr_auc": baseline.get("pr_auc"),
            "roc_auc": baseline.get("roc_auc"),
            "anomalies": baseline.get("anomaly_rows"),
        },
        "fold1": load_previous_fold_result("fold_01_short_train", model_dir),
        "fold2": load_previous_fold_result("fold_02_base_train", model_dir),
        "interpretation": [
            "Si el fold actual mejora dnsteal respecto a folds previos, el contexto normal adicional ayuda a distinguir DNS malicioso.",
            "Si dnsteal sigue sin mejorar, el problema probablemente es similitud con DNS benigno o bajo error de reconstruccion con features NetFlow actuales.",
            "Si se reducen falsos positivos benignos, el mayor contexto estabiliza el comportamiento normal.",
            "Si se mantiene recall alto en dia 18, el ataque principal queda bien separado con la arquitectura actual.",
        ],
    }
    comparison[current_fold_id] = current
    return comparison
