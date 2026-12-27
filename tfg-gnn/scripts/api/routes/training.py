"""Entrenamiento y evaluación del modelo principal desde CSV."""

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from scripts.api.paths import NETFLOW_GNN_TRAINING_SUMMARY
from scripts.api.runtime import command_preview, run_step
from scripts.api.schemas import TrainScoreEvaluateRequest


router = APIRouter()


@router.post("/gnn/train-score-evaluate")
def train_score_evaluate(request: TrainScoreEvaluateRequest | None = None):
    """
    Pipeline v2: entrena, puntua y evalua pyg_gnn_v2_netflow.
    """
    request = request or TrainScoreEvaluateRequest()
    extra_args = [
        "--model-type",
        request.model_type,
        "--train-start",
        request.train_start,
        "--train-end",
        request.train_end,
        "--validation-csv",
        request.validation_csv,
        "--threshold-method",
        request.threshold_method,
        "--threshold-percentile",
        str(request.threshold_percentile),
    ]
    if request.run_id:
        extra_args.extend(["--run-id", request.run_id])
    if request.fold_id:
        extra_args.extend(["--fold-id", request.fold_id])
    if request.test_start:
        extra_args.extend(["--test-start", request.test_start])
    if request.test_end:
        extra_args.extend(["--test-end", request.test_end])
    if request.output_subdir:
        extra_args.extend(["--output-subdir", request.output_subdir])
    if request.import_to_neo4j:
        extra_args.append("--import-to-neo4j")
    if request.update_active_model:
        extra_args.append("--update-active-model")
    for ip in request.exclude_ips_from_train:
        extra_args.extend(["--exclude-ip", ip])
    if not 0 <= request.threshold_percentile <= 100:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "message": "El percentil debe estar entre 0 y 100."},
        )
    if request.safe_audit_only:
        # No se ejecuta un entrenamiento ni se reutiliza el JSON de una ejecución anterior.
        return {
            "status": "ok",
            "step": "train_score_evaluate",
            "executionMode": "audit_only",
            "trainingPerformed": False,
            "plannedCommand": command_preview("scripts/gnn/train_score_evaluate_netflow.py", extra_args),
            "validation": "GNN TRAINING PLAN ONLY",
        }
    summary_path = NETFLOW_GNN_TRAINING_SUMMARY
    if request.output_subdir:
        summary_path = summary_path.parent / request.output_subdir / summary_path.name
    summary, result = run_step(
        "train_score_evaluate", "scripts/gnn/train_score_evaluate_netflow.py",
        summary_path, extra_args,
    )
    metrics = summary.get("metrics", {})
    return {
        "status": summary.get("status"),
        "step": "train_score_evaluate",
        "runId": summary.get("runId"),
        "foldId": summary.get("foldId"),
        "modelType": summary.get("modelType"),
        "executionMode": summary.get("executionMode"),
        "isExperimentalFold": summary.get("isExperimentalFold"),
        "usesPytorchGeometric": summary.get("usesPytorchGeometric"),
        "usesMessagePassing": summary.get("usesMessagePassing"),
        "usesEdgeIndex": summary.get("usesEdgeIndex"),
        "usesEdgeAttr": summary.get("usesEdgeAttr"),
        "usesEdgeAttrInMessagePassing": summary.get("usesEdgeAttrInMessagePassing"),
        "trainPeriodStart": summary.get("trainPeriodStart"),
        "trainPeriodEnd": summary.get("trainPeriodEnd"),
        "testPeriodStart": summary.get("testPeriodStart"),
        "testPeriodEnd": summary.get("testPeriodEnd"),
        "trainPeriodDays": summary.get("trainPeriodDays"),
        "excludedIpsFromTrain": summary.get("excludedIpsFromTrain"),
        "excludedIpsFromTest": summary.get("excludedIpsFromTest"),
        "noGroundTruthFeatures": summary.get("noGroundTruthFeatures"),
        "validationCsvUsedOnlyForEvaluation": summary.get("validationCsvUsedOnlyForEvaluation"),
        "groundTruthUsedForTrainingCleaningOnly": summary.get("groundTruthUsedForTrainingCleaningOnly"),
        "importToNeo4j": summary.get("importToNeo4j"),
        "updateActiveModel": summary.get("updateActiveModel"),
        "scoredRelationWindows": summary.get("scoredRelationWindows"),
        "relationWindowsScored": summary.get("scoredRelationWindows"),
        "scoredAllRelationWindows": summary.get("scoredAllRelationWindows"),
        "train_edges": summary.get("train_edges"),
        "train_windows": metrics.get("train_windows"),
        "test_edges": summary.get("test_edges"),
        "test_windows": metrics.get("test_windows"),
        "inference_edges": summary.get("inference_edges"),
        "anomalyRows": summary.get("anomalyRows"),
        "anomaliesDetected": summary.get("anomaliesDetected"),
        "anomalyRate": summary.get("anomalyRate"),
        "threshold": summary.get("threshold"),
        "thresholdPercentile": summary.get("thresholdPercentile"),
        "metrics": metrics,
        "periodMetrics": summary.get("periodMetrics"),
        "phaseRecallSummary": summary.get("phaseRecallSummary"),
        "errorAnalysis": summary.get("errorAnalysis"),
        "foldComparison": summary.get("foldComparison"),
        "foldReport": summary.get("foldReport"),
        "precision": summary.get("precision"),
        "recall": summary.get("recall"),
        "f1_score": summary.get("f1_score"),
        "f1": summary.get("f1"),
        "pr_auc": summary.get("pr_auc"),
        "roc_auc": summary.get("roc_auc"),
        "confusionMatrix": summary.get("confusionMatrix"),
        "leakageAudit": summary.get("leakageAudit"),
        "artifacts": summary.get("artifacts"),
        "warning": summary.get("warning"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }
