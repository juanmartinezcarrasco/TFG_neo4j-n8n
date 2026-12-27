"""Resumen de alertas y generación del informe consolidado."""

from fastapi import APIRouter

from scripts.api.paths import FINAL_REPORT_SUMMARY, GNN_DISCORD_SUMMARY
from scripts.api.runtime import run_step
from scripts.api.schemas import AlertGnnDiscordSummaryRequest, GenerateFinalReportRequest


router = APIRouter()


@router.post("/alerts/gnn-discord-summary")
def alerts_gnn_discord_summary(request: AlertGnnDiscordSummaryRequest | None = None):
    """
    Pipeline v2: construye resumen de Discord sin exponer webhooks ni tokens.
    """
    request = request or AlertGnnDiscordSummaryRequest()
    extra_args = ["--mode", request.mode, "--limit", str(request.limit)]
    if request.notifyAndMark:
        extra_args.append("--notify-and-mark")
    summary, result = run_step(
        "alerts_gnn_discord_summary", "scripts/alerts/gnn_discord_summary.py",
        GNN_DISCORD_SUMMARY, extra_args,
    )
    return {
        "status": summary.get("status"),
        "step": "alerts_gnn_discord_summary",
        "modelType": summary.get("modelType"),
        "evaluatedRelationships": summary.get("evaluatedRelationships"),
        "anomalyRelationships": summary.get("anomalyRelationships"),
        "topSuspiciousIps": summary.get("topSuspiciousIps"),
        "topSuspiciousServices": summary.get("topSuspiciousServices"),
        "topSuspiciousRelations": summary.get("topSuspiciousRelations"),
        "topAnomalyWindows": summary.get("topAnomalyWindows"),
        "discordMessage": summary.get("discordMessage"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/reports/generate-final-report")
def generate_final_report(request: GenerateFinalReportRequest | None = None):
    """
    Pipeline v2: genera reporte final interactivo sin credenciales embebidas.
    """
    request = request or GenerateFinalReportRequest()
    extra_args = ["--top-n", str(request.top_n)]
    if not request.include_html:
        extra_args.append("--skip-html")
    if not request.include_markdown:
        extra_args.append("--skip-markdown")
    if not request.include_tables:
        extra_args.append("--skip-tables")
    if not request.include_interactive:
        extra_args.append("--skip-interactive")
    summary, result = run_step(
        "generate_final_report", "scripts/reporting/generate_final_report.py",
        FINAL_REPORT_SUMMARY, extra_args,
    )
    return {
        "status": summary.get("status"),
        "step": "generate_final_report",
        "message": "Flujo 05 completado con los formatos solicitados.",
        "outputDir": summary.get("outputDir"),
        "reportMarkdown": summary.get("reportMarkdown"),
        "reportHtml": summary.get("reportHtml"),
        "reportInteractiveHtml": summary.get("reportInteractiveHtml"),
        "summaryJson": str(FINAL_REPORT_SUMMARY),
        "dataJson": summary.get("dataJson"),
        "figuresGenerated": summary.get("figuresGenerated"),
        "interactiveGraphsGenerated": summary.get("interactiveGraphsGenerated"),
        "neo4jQueriesGenerated": summary.get("neo4jQueriesGenerated"),
        "globalViewGenerated": summary.get("globalViewGenerated"),
        "intranetViewGenerated": summary.get("intranetViewGenerated"),
        "dmzViewGenerated": summary.get("dmzViewGenerated"),
        "internetViewGenerated": summary.get("internetViewGenerated"),
        "noSecretsInHtml": summary.get("noSecretsInHtml"),
        "metricsIncluded": summary.get("metricsIncluded"),
        "modelType": summary.get("modelType"),
        "precision": summary.get("precision"),
        "recall": summary.get("recall"),
        "f1_score": summary.get("f1_score"),
        "pr_auc": summary.get("pr_auc"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }
