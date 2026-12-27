"""Validación del tercer corte y extracción de datos para PyG."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from scripts.api.paths import (
    NEO4J_NVL_REPORT,
    NEO4J_TO_PYG_COMPARISON_REPORT,
    NEO4J_TO_PYG_DIR,
    NEO4J_TO_PYG_EXTRACTION_SUMMARY,
    NEO4J_TO_PYG_MODEL_DIR,
    NEO4J_TO_PYG_PARITY_REPORT,
    NEO4J_TO_PYG_REPORT_DIR,
    NEO4J_TO_PYG_TRAINING_SUMMARY,
    ROOT,
)
from scripts.api.runtime import (
    command_preview,
    file_info,
    read_json_if_exists,
    rel_path,
    run_python_script,
)
from scripts.api.schemas import InferFromNeo4jRequest, TrainFromNeo4jRequest


router = APIRouter()


@router.get("/gnn/neo4j-pyg-status")
def neo4j_pyg_status():
    """
    Estado read-only de la prueba operativa Neo4j -> PyG.
    No ejecuta entrenamiento, inferencia ni escritura en Neo4j.
    """
    extraction = read_json_if_exists(NEO4J_TO_PYG_EXTRACTION_SUMMARY)
    parity = read_json_if_exists(NEO4J_TO_PYG_PARITY_REPORT)
    training = read_json_if_exists(NEO4J_TO_PYG_TRAINING_SUMMARY)
    metrics = training.get("metrics", {}) if training else {}
    artifacts = training.get("artifacts", {}) if training else {}
    return {
        "status": "ok",
        "step": "neo4j_pyg_status",
        "scripts": {
            "extractNeo4jGraphForPyg": file_info(ROOT / "scripts" / "gnn" / "extract_neo4j_graph_for_pyg.py"),
            "validateNeo4jPygParity": file_info(ROOT / "scripts" / "gnn" / "validate_neo4j_pyg_parity.py"),
            "trainScoreEvaluateFromNeo4j": file_info(ROOT / "scripts" / "gnn" / "train_score_evaluate_from_neo4j.py"),
        },
        "extraction": {
            "exists": extraction is not None,
            "validation": extraction.get("validation") if extraction else None,
            "fullRelationWindows": extraction.get("fullRelationWindows") if extraction else None,
            "trainRelationWindows": extraction.get("trainRelationWindows") if extraction else None,
            "testRelationWindows": extraction.get("testRelationWindows") if extraction else None,
            "forbiddenFeatureColumnsDetected": extraction.get("forbiddenFeatureColumnsDetected") if extraction else None,
        },
        "parity": {
            "exists": parity is not None,
            "validation": parity.get("validation") if parity else None,
            "parityStatus": parity.get("parityStatus") if parity else None,
            "reportJson": rel_path(NEO4J_TO_PYG_PARITY_REPORT),
        },
        "latestModel": {
            "exists": (NEO4J_TO_PYG_MODEL_DIR / "model.pt").exists(),
            "modelDir": rel_path(NEO4J_TO_PYG_MODEL_DIR),
            "modelPath": rel_path(NEO4J_TO_PYG_MODEL_DIR / "model.pt"),
            "modelType": training.get("modelType") if training else None,
            "runId": training.get("runId") if training else None,
            "validation": training.get("validation") if training else None,
        },
        "latestMetrics": {
            "threshold": training.get("threshold") if training else None,
            "precision": training.get("precision") if training else None,
            "recall": training.get("recall") if training else None,
            "f1_score": training.get("f1_score") if training else None,
            "pr_auc": training.get("pr_auc") if training else None,
            "roc_auc": training.get("roc_auc") if training else None,
            "confusionMatrix": training.get("confusionMatrix") if training else None,
            "train_edges": training.get("train_edges") if training else None,
            "train_windows": metrics.get("train_windows"),
            "test_edges": training.get("test_edges") if training else None,
            "test_windows": metrics.get("test_windows"),
        },
        "paths": {
            "dataDir": rel_path(NEO4J_TO_PYG_DIR),
            "modelDir": rel_path(NEO4J_TO_PYG_MODEL_DIR),
            "reportsDir": rel_path(NEO4J_TO_PYG_REPORT_DIR),
            "scoresPath": artifacts.get("gnn_scores"),
            "comparisonReportPath": rel_path(NEO4J_TO_PYG_COMPARISON_REPORT),
            "nvlReportPath": rel_path(NEO4J_NVL_REPORT),
        },
        "neo4jWritePerformed": False,
        "activeModelTypeUpdated": False,
    }


@router.post("/gnn/train-from-neo4j")
def train_from_neo4j(request: TrainFromNeo4jRequest | None = None):
    """
    Entrena/evalua PyG leyendo el grafo temporal desde Neo4j.
    Por defecto se ejecuta en dry-run para evitar entrenamiento pesado accidental.
    Nunca importa scores a Neo4j desde este endpoint.
    """
    request = request or TrainFromNeo4jRequest()
    if request.import_scores_to_neo4j:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "train_from_neo4j",
                "message": "import_scores_to_neo4j debe permanecer false; la importacion se hace en un workflow separado.",
            },
        )
    extra_args = [
        "--scenario",
        request.scenario,
        "--fold",
        request.fold,
        "--train-start",
        request.train_start,
        "--train-end",
        request.train_end,
        "--test-start",
        request.test_start,
        "--test-end",
        request.test_end,
        "--epochs",
        str(request.epochs),
        "--patience",
        str(request.patience),
    ]
    if request.run_id:
        extra_args.extend(["--run-id", request.run_id])
    for ip in request.exclude_ip:
        extra_args.extend(["--exclude-ip", ip])

    extract_args = ["--scenario", request.scenario, "--output-dir", rel_path(NEO4J_TO_PYG_DIR)]
    if request.dry_run:
        status = neo4j_pyg_status()
        return {
            "status": "ok",
            "step": "train_from_neo4j",
            "dryRun": True,
            "message": "Dry-run: no se ha lanzado entrenamiento ni escritura en Neo4j.",
            "plannedExtractionCommand": command_preview("scripts/gnn/extract_neo4j_graph_for_pyg.py", extract_args),
            "plannedTrainingCommand": command_preview("scripts/gnn/train_score_evaluate_from_neo4j.py", extra_args),
            "existingStatus": status,
            "importScoresToNeo4j": False,
            "validation": "NEO4J TRAIN FROM PYG DRY RUN OK",
        }

    cmd_extract, result_extract = run_python_script("scripts/gnn/extract_neo4j_graph_for_pyg.py", extra_args=extract_args)
    if result_extract.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "train_from_neo4j_extract",
                "command": cmd_extract,
                "stdout_tail": result_extract.stdout[-4000:],
                "stderr_tail": result_extract.stderr[-4000:],
            },
        )
    cmd, result = run_python_script("scripts/gnn/train_score_evaluate_from_neo4j.py", extra_args=extra_args)
    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "train_from_neo4j",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )
    summary = read_json_if_exists(NEO4J_TO_PYG_TRAINING_SUMMARY)
    if summary is None:
        return JSONResponse(status_code=500, content={"status": "error", "message": f"No se encontro {NEO4J_TO_PYG_TRAINING_SUMMARY}"})
    metrics = summary.get("metrics", {})
    artifacts = summary.get("artifacts", {})
    return {
        "status": summary.get("status"),
        "step": "train_from_neo4j",
        "dryRun": False,
        "runId": summary.get("runId"),
        "modelType": summary.get("modelType"),
        "metrics": metrics,
        "threshold": summary.get("threshold"),
        "precision": summary.get("precision"),
        "recall": summary.get("recall"),
        "f1_score": summary.get("f1_score"),
        "pr_auc": summary.get("pr_auc"),
        "roc_auc": summary.get("roc_auc"),
        "model_dir": artifacts.get("model_dir") or rel_path(NEO4J_TO_PYG_MODEL_DIR),
        "scores_path": artifacts.get("gnn_scores"),
        "reports_dir": rel_path(NEO4J_TO_PYG_REPORT_DIR),
        "comparison_report_path": rel_path(NEO4J_TO_PYG_COMPARISON_REPORT),
        "importScoresToNeo4j": False,
        "neo4jWritePerformed": False,
        "activeModelTypeUpdated": False,
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/gnn/infer-from-neo4j")
def infer_from_neo4j(request: InferFromNeo4jRequest | None = None):
    """
    Endpoint operativo preparado para inferencia Neo4j -> PyG.
    En esta fase valida modelo y extracción en modo seguro. La escritura
    a Neo4j queda desactivada por defecto.
    """
    request = request or InferFromNeo4jRequest()
    model_dir = Path(request.model_dir)
    if not model_dir.is_absolute():
        model_dir = ROOT / model_dir
    model_path = model_dir / "model.pt"
    if request.write_to_neo4j and request.dry_run:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "step": "infer_from_neo4j", "message": "write_to_neo4j no puede ser true en dry_run."},
        )
    if request.write_to_neo4j:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "infer_from_neo4j",
                "message": "La escritura de inferencia a Neo4j aun no esta habilitada; use write_to_neo4j=false.",
            },
        )
    if not request.dry_run:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "infer_from_neo4j",
                "message": "Esta ruta solo comprueba la extracción. Utiliza dry_run=true.",
            },
        )
    if not model_path.exists():
        return JSONResponse(
            status_code=404,
            content={"status": "error", "step": "infer_from_neo4j", "message": f"No existe el modelo {model_path}"},
        )

    extract_args = ["--scenario", request.scenario, "--output-dir", rel_path(NEO4J_TO_PYG_DIR), "--dry-run"]
    if request.start:
        extract_args.extend(["--start", request.start])
    if request.end:
        extract_args.extend(["--end", request.end])
    cmd, result = run_python_script("scripts/gnn/extract_neo4j_graph_for_pyg.py", extra_args=extract_args)
    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "infer_from_neo4j_extract_check",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )
    return {
        "status": "ok",
        "step": "infer_from_neo4j",
        "dryRun": request.dry_run,
        "message": "Inferencia operativa preparada en modo seguro; no se escribieron scores en Neo4j.",
        "scenario": request.scenario,
        "runId": request.run_id,
        "modelDir": rel_path(model_dir),
        "modelExists": True,
        "threshold": request.threshold,
        "start": request.start,
        "end": request.end,
        "writeToNeo4j": False,
        "scoreProperty": request.score_property,
        "flagProperty": request.flag_property,
        "plannedWriteProperties": [request.score_property, request.flag_property, "neo4jModelRunId"],
        "extractionCheck": "ok",
        "stdout_tail": result.stdout[-3000:],
        "validation": "NEO4J INFER FROM PYG DRY RUN OK",
    }
