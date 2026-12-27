"""Preparación e importaciones para los flujos históricos."""

from fastapi import APIRouter
from fastapi import Query
from fastapi.responses import JSONResponse

from scripts.api.paths import (
    GNN_SCORES_IMPORT_SUMMARY,
    IMPORT_SUMMARY,
    OUTPUT_FILES,
    PREPROCESSING_SUMMARY,
)
from scripts.api.runtime import file_info, read_json_if_exists, run_python_script
from scripts.api.schemas import ImportGnnScoresRequest, SUPPORTED_GNN_MODEL_TYPES


router = APIRouter()


@router.post("/dataset/prepare-fox")
def prepare_fox_dataset():
    """
    Ejecuta scripts/legacy/preprocessing/prepare_fox_dataset.py.

    Entradas:
    - data/raw/fox/tcp_complete.csv
    - data/raw/fox/tcp_nocomplete.csv
    - data/raw/fox/udp_complete.csv

    Salidas:
    - data/processed/fox/tstat_etiquetado.csv
    - data/graphids/AIT-FOX-v1/AIT-FOX-v1.csv
    - data/gnn/preprocessing_summary.json
    """
    cmd, result = run_python_script(
        "scripts/legacy/preprocessing/prepare_fox_dataset.py"
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "prepare_fox_dataset",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(PREPROCESSING_SUMMARY)

    return {
        "status": "ok",
        "step": "prepare_fox_dataset",
        "command": cmd,
        "summary": summary,
        "outputs": {
            name: file_info(path)
            for name, path in OUTPUT_FILES.items()
        },
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/dataset/validate-preprocessing")
def validate_preprocessing_outputs():
    """
    Ejecuta scripts/legacy/preprocessing/validate_preprocessing_outputs.py.

    Si el script acaba con código 0, n8n puede considerar que la
    validación del dataset ha pasado correctamente.
    """
    cmd, result = run_python_script(
        "scripts/legacy/preprocessing/validate_preprocessing_outputs.py"
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "validate_preprocessing_outputs",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": "ok",
        "step": "validate_preprocessing_outputs",
        "command": cmd,
        "stdout_tail": result.stdout[-3000:],
        "stderr_tail": result.stderr[-1000:],
    }


@router.post("/neo4j/import-time-windows")
def import_time_windows(reset: bool = Query(default=True)):
    """
    Ejecuta scripts/legacy/neo4j/import_time_windows_to_neo4j.py.

    Este endpoint lo usará el Workflow 01 para importar el dataset
    normalizado a Neo4j.
    """
    extra_args = ["--reset"] if reset else []

    cmd, result = run_python_script(
        "scripts/legacy/neo4j/import_time_windows_to_neo4j.py",
        extra_args=extra_args,
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "import_time_windows_to_neo4j",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(IMPORT_SUMMARY)

    if summary is None:
        summary = {
            "status": "ok",
            "message": "Import finished but summary file was not found.",
        }

    summary["api_status"] = "ok"
    summary["stdout_tail"] = result.stdout[-2000:]

    return summary


@router.post("/neo4j/import-gnn-scores")
def import_gnn_scores_to_neo4j(request: ImportGnnScoresRequest | None = None):
    """
    Ejecuta scripts/legacy/neo4j/import_gnn_scores_to_neo4j.py.

    Endpoint de compatibilidad usado por el Workflow 06 legacy para importar
    en Neo4j los scores calculados por la inferencia GNN histórica.
    """
    request = request or ImportGnnScoresRequest()
    if request.model_type not in SUPPORTED_GNN_MODEL_TYPES:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "import_gnn_scores_to_neo4j",
                "message": f"model_type no soportado: {request.model_type}",
            },
        )

    cmd, result = run_python_script(
        "scripts/legacy/neo4j/import_gnn_scores_to_neo4j.py",
        extra_args=["--model-type", request.model_type],
    )

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "import_gnn_scores_to_neo4j",
                "command": cmd,
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    summary = read_json_if_exists(GNN_SCORES_IMPORT_SUMMARY)

    if summary is None:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "import_gnn_scores_to_neo4j",
                "message": f"No se encontro el summary: {GNN_SCORES_IMPORT_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:],
            },
        )

    return {
        "status": summary.get("status"),
        "step": "import_gnn_scores_to_neo4j",
        "modelType": summary.get("modelType"),
        "activeModelType": summary.get("activeModelType", summary.get("modelType")),
        "rowsInput": summary.get("rowsInput"),
        "relationshipsUpdated": summary.get("relationshipsUpdated"),
        "anomalyRelationshipsUpdated": summary.get("anomalyRelationshipsUpdated"),
        "anomalyRows": summary.get("anomalyRows"),
        "missingRelationships": summary.get("missingRelationships"),
        "windowsUpdated": summary.get("windowsUpdated"),
        "anomalyWindows": summary.get("anomalyWindows"),
        "maxAnomalyScore": summary.get("maxAnomalyScore"),
        "meanAnomalyScore": summary.get("meanAnomalyScore"),
        "baselinePreserved": summary.get("baselinePreserved"),
        "pygV1Preserved": summary.get("pygV1Preserved"),
        "importedPygScores": summary.get("importedPygScores"),
        "importedPygV2Scores": summary.get("importedPygV2Scores"),
        "neo4jValidation": summary.get("neo4jValidation"),
        "validation": summary.get("validation"),
        "artifacts": summary.get("artifacts"),
        "stdout_tail": result.stdout[-3000:],
    }
