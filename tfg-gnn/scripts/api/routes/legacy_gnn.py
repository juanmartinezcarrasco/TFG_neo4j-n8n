"""Preparación, entrenamiento e inferencia de los modelos históricos."""

import json

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from scripts.api.paths import (
    _GNN_DATASET_SCRIPT,
    _GNN_DATASET_SUMMARY,
    _GNN_INFERENCE_SCRIPT,
    _GNN_INFERENCE_SUMMARY,
    _GNN_PYG_DATASET_SCRIPT,
    _GNN_PYG_DATASET_SUMMARY,
    _GNN_PYG_INFERENCE_SCRIPT,
    _GNN_PYG_INFERENCE_SUMMARY,
    _GNN_PYG_TRAINING_SUMMARY,
    _GNN_PYG_TRAIN_SCRIPT,
    _GNN_PYG_V2_DATASET_SCRIPT,
    _GNN_PYG_V2_DATASET_SUMMARY,
    _GNN_PYG_V2_INFERENCE_SCRIPT,
    _GNN_PYG_V2_INFERENCE_SUMMARY,
    _GNN_PYG_V2_TRAINING_SUMMARY,
    _GNN_PYG_V2_TRAIN_SCRIPT,
    _GNN_TRAINING_SUMMARY,
    _GNN_TRAIN_SCRIPT,
)
from scripts.api.runtime import run_python_script
from scripts.api.schemas import (
    PrepareGnnDatasetRequest,
    RunGnnInferenceRequest,
    SUPPORTED_GNN_MODEL_TYPES,
    TrainGnnModelRequest,
)


router = APIRouter()


@router.post("/gnn/prepare-dataset")
def prepare_gnn_dataset(request: PrepareGnnDatasetRequest | None = None):
    """
    Endpoint usado por el Workflow 03.

    Exporta desde Neo4j:
    - gnn_nodes.csv
    - gnn_train_edges.csv
    - gnn_inference_edges.csv
    - gnn_dataset_summary.json
    """

    request = request or PrepareGnnDatasetRequest()

    if not _GNN_DATASET_SCRIPT.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "prepare_gnn_dataset",
                "message": f"No existe el script: {_GNN_DATASET_SCRIPT}"
            }
        )

    result = run_python_script(str(_GNN_DATASET_SCRIPT))[1]

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "prepare_gnn_dataset",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    if not _GNN_DATASET_SUMMARY.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "prepare_gnn_dataset",
                "message": f"No se encontró el summary: {_GNN_DATASET_SUMMARY}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    with open(_GNN_DATASET_SUMMARY, "r", encoding="utf-8") as f:
        summary = json.load(f)

    pyg_summary = None
    pyg_stdout_tail = None
    pyg_v2_summary = None
    pyg_v2_stdout_tail = None
    if request.include_pyg:
        if not _GNN_PYG_DATASET_SCRIPT.exists():
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_dataset",
                    "message": f"No existe el script: {_GNN_PYG_DATASET_SCRIPT}",
                },
            )

        pyg_result = run_python_script(str(_GNN_PYG_DATASET_SCRIPT))[1]
        pyg_stdout_tail = pyg_result.stdout[-3000:]

        if pyg_result.returncode != 0:
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_dataset",
                    "stdout_tail": pyg_result.stdout[-4000:],
                    "stderr_tail": pyg_result.stderr[-4000:],
                },
            )

        if not _GNN_PYG_DATASET_SUMMARY.exists():
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_dataset",
                    "message": f"No se encontró el summary PyG: {_GNN_PYG_DATASET_SUMMARY}",
                    "stdout_tail": pyg_result.stdout[-4000:],
                    "stderr_tail": pyg_result.stderr[-4000:],
                },
            )

        with open(_GNN_PYG_DATASET_SUMMARY, "r", encoding="utf-8") as f:
            pyg_summary = json.load(f)

    if request.include_pyg_v2:
        if not _GNN_PYG_V2_DATASET_SCRIPT.exists():
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_v2_dataset",
                    "message": f"No existe el script: {_GNN_PYG_V2_DATASET_SCRIPT}",
                },
            )

        pyg_v2_result = run_python_script(str(_GNN_PYG_V2_DATASET_SCRIPT))[1]
        pyg_v2_stdout_tail = pyg_v2_result.stdout[-3000:]

        if pyg_v2_result.returncode != 0:
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_v2_dataset",
                    "stdout_tail": pyg_v2_result.stdout[-4000:],
                    "stderr_tail": pyg_v2_result.stderr[-4000:],
                },
            )

        if not _GNN_PYG_V2_DATASET_SUMMARY.exists():
            return JSONResponse(
                status_code=500,
                content={
                    "status": "error",
                    "step": "prepare_pyg_v2_dataset",
                    "message": f"No se encontró el summary PyG v2: {_GNN_PYG_V2_DATASET_SUMMARY}",
                    "stdout_tail": pyg_v2_result.stdout[-4000:],
                    "stderr_tail": pyg_v2_result.stderr[-4000:],
                },
            )

        with open(_GNN_PYG_V2_DATASET_SUMMARY, "r", encoding="utf-8") as f:
            pyg_v2_summary = json.load(f)

    return {
        "status": "ok",
        "step": "prepare_gnn_dataset",
        "summary": summary,
        "baselineCsvDataset": summary,
        "pygDataset": pyg_summary,
        "pygV2Dataset": pyg_v2_summary,
        "pygDataPath": pyg_summary.get("artifacts", {}).get("pyg_data", {}).get("path") if pyg_summary else None,
        "pygDatasetSummary": str(_GNN_PYG_DATASET_SUMMARY) if pyg_summary else None,
        "pygV2DataPath": pyg_v2_summary.get("artifacts", {}).get("pyg_data_v2", {}).get("path") if pyg_v2_summary else None,
        "pygV2DatasetSummary": str(_GNN_PYG_V2_DATASET_SUMMARY) if pyg_v2_summary else None,
        "usesTorchGeometricData": (pyg_v2_summary or pyg_summary or {}).get("usesTorchGeometricData", False),
        "usesPytorchGeometric": (pyg_v2_summary or pyg_summary or {}).get("usesPytorchGeometric", False),
        "hasEdgeIndex": (pyg_v2_summary or pyg_summary or {}).get("hasEdgeIndex", False),
        "hasX": (pyg_v2_summary or pyg_summary or {}).get("hasX", False),
        "hasEdgeAttr": (pyg_v2_summary or pyg_summary or {}).get("hasEdgeAttr", False),
        "usesCleanTrainMessageGraph": (pyg_v2_summary or {}).get("usesCleanTrainMessageGraph", False),
        "validation": (pyg_v2_summary or pyg_summary or {}).get("validation", "GNN DATASET OK"),
        "output_dir": summary.get("output_dir"),
        "files": summary.get("files", {}),
        "stdout_tail": result.stdout[-3000:],
        "pyg_stdout_tail": pyg_stdout_tail,
        "pyg_v2_stdout_tail": pyg_v2_stdout_tail,
    }


@router.post("/gnn/train-model")
def train_gnn_model(request: TrainGnnModelRequest | None = None):
    """
    Endpoint usado por el Workflow 04.

    Entrena el modelo solicitado.

    - model_type=edge_autoencoder_baseline: baseline neuronal de aristas.
    - model_type=pyg_gnn_v1: GNN PyTorch Geometric con Data/edge_index/message passing.
    - model_type=pyg_gnn_v2: GNN edge-aware con edge_attr en message passing.
    """

    request = request or TrainGnnModelRequest()
    if request.model_type not in SUPPORTED_GNN_MODEL_TYPES:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "train_gnn_model",
                "message": f"model_type no soportado: {request.model_type}",
            },
        )

    train_scripts = {
        "edge_autoencoder_baseline": (_GNN_TRAIN_SCRIPT, _GNN_TRAINING_SUMMARY),
        "pyg_gnn_v1": (_GNN_PYG_TRAIN_SCRIPT, _GNN_PYG_TRAINING_SUMMARY),
        "pyg_gnn_v2": (_GNN_PYG_V2_TRAIN_SCRIPT, _GNN_PYG_V2_TRAINING_SUMMARY),
    }
    script, summary_path = train_scripts[request.model_type]

    if not script.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "train_gnn_model",
                "message": f"No existe el script: {script}"
            }
        )

    result = run_python_script(str(script))[1]

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "train_gnn_model",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    if not summary_path.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "train_gnn_model",
                "message": f"No se encontro el summary: {summary_path}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    quality = summary.get("quality", {})
    metrics = summary.get("metrics", {})

    return {
        "status": "ok",
        "step": "train_gnn_model",
        "modelType": summary.get("modelType", request.model_type),
        "model_type": summary.get("model_type"),
        "rows_used": summary.get("rows_used"),
        "train_edges": summary.get("train_edges"),
        "val_edges": summary.get("val_edges"),
        "features_used": summary.get("features_used"),
        "nodeFeatures": summary.get("nodeFeatures"),
        "edgeFeatures": summary.get("edgeFeatures"),
        "architecture": summary.get("architecture"),
        "convType": summary.get("convType"),
        "messageEdges": summary.get("messageEdges"),
        "metrics": metrics,
        "threshold": summary.get("threshold"),
        "artifacts": summary.get("artifacts"),
        "labels_used_as_features": quality.get("labels_used_as_features"),
        "attacker_role_used_as_feature": quality.get("attacker_role_used_as_feature"),
        "scope_or_service_kind_used_as_feature": quality.get("scope_or_service_kind_used_as_feature"),
        "uses_inference_edges_for_training": quality.get("uses_inference_edges_for_training"),
        "forbidden_feature_columns_used": quality.get(
            "forbidden_feature_columns_used",
            summary.get("forbiddenFeatureColumnsUsed"),
        ),
        "usesPytorchGeometric": summary.get("usesPytorchGeometric", False),
        "usesMessagePassing": summary.get("usesMessagePassing", False),
        "usesEdgeIndex": summary.get("usesEdgeIndex", False),
        "usesEdgeAttrInMessagePassing": summary.get("usesEdgeAttrInMessagePassing", False),
        "usesCleanTrainMessageGraph": summary.get("usesCleanTrainMessageGraph", False),
        "thresholdPercentile": summary.get("thresholdPercentile"),
        "usesTorchGeometricData": summary.get("usesTorchGeometricData", False),
        "validation": summary.get("validation", "GNN TRAINING OK"),
        "stdout_tail": result.stdout[-3000:]
    }


@router.post("/gnn/run-inference")
def run_gnn_inference(request: RunGnnInferenceRequest | None = None):
    """
    Endpoint usado por el Workflow 05.

    Ejecuta inferencia sobre:
    - data/gnn/fox_graph/gnn_inference_edges.csv

    Usa el modelo y artefactos entrenados por el Workflow 04.
    """

    request = request or RunGnnInferenceRequest()
    if request.model_type not in SUPPORTED_GNN_MODEL_TYPES:
        return JSONResponse(
            status_code=400,
            content={
                "status": "error",
                "step": "run_gnn_inference",
                "message": f"model_type no soportado: {request.model_type}",
            },
        )

    inference_scripts = {
        "edge_autoencoder_baseline": (_GNN_INFERENCE_SCRIPT, _GNN_INFERENCE_SUMMARY),
        "pyg_gnn_v1": (_GNN_PYG_INFERENCE_SCRIPT, _GNN_PYG_INFERENCE_SUMMARY),
        "pyg_gnn_v2": (_GNN_PYG_V2_INFERENCE_SCRIPT, _GNN_PYG_V2_INFERENCE_SUMMARY),
    }
    script, summary_path = inference_scripts[request.model_type]

    if not script.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "run_gnn_inference",
                "message": f"No existe el script: {script}"
            }
        )

    result = run_python_script(str(script))[1]

    if result.returncode != 0:
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "run_gnn_inference",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    if not summary_path.exists():
        return JSONResponse(
            status_code=500,
            content={
                "status": "error",
                "step": "run_gnn_inference",
                "message": f"No se encontro el summary: {summary_path}",
                "stdout_tail": result.stdout[-4000:],
                "stderr_tail": result.stderr[-4000:]
            }
        )

    with open(summary_path, "r", encoding="utf-8") as f:
        summary = json.load(f)

    quality = summary.get("quality", {})

    return {
        "status": "ok",
        "step": "run_gnn_inference",
        "modelType": summary.get("modelType", request.model_type),
        "model_type": summary.get("model_type"),
        "rowsScored": summary.get("rowsScored", summary.get("totalRows")),
        "anomalyRows": summary.get("anomalyRows"),
        "anomalyRate": summary.get("anomalyRate"),
        "threshold": summary.get("threshold"),
        "thresholdPercentile": summary.get("thresholdPercentile"),
        "thresholdSweepAvailable": summary.get("thresholdSweepAvailable"),
        "precision": summary.get("precision"),
        "recall": summary.get("recall"),
        "f1": summary.get("f1"),
        "prAuc": summary.get("prAuc"),
        "metrics": summary.get("metrics"),
        "topAnomalyLabels": summary.get("topAnomalyLabels"),
        "topAnomalyAttackPhases": summary.get("topAnomalyAttackPhases"),
        "artifacts": summary.get("artifacts"),
        "labels_used_as_features": quality.get("labels_used_as_features"),
        "attacker_role_used_as_feature": quality.get("attacker_role_used_as_feature"),
        "scope_or_service_kind_used_as_feature": quality.get("scope_or_service_kind_used_as_feature"),
        "forbidden_feature_columns_used": quality.get(
            "forbidden_feature_columns_used",
            summary.get("forbiddenFeatureColumnsUsed"),
        ),
        "usesPytorchGeometric": summary.get("usesPytorchGeometric", False),
        "usesMessagePassing": summary.get("usesMessagePassing", False),
        "usesEdgeIndex": summary.get("usesEdgeIndex", False),
        "usesEdgeAttrInMessagePassing": summary.get("usesEdgeAttrInMessagePassing", False),
        "usesCleanTrainMessageGraph": summary.get("usesCleanTrainMessageGraph", False),
        "usesTorchGeometricData": summary.get("usesTorchGeometricData", False),
        "validation": summary.get("validation", "GNN INFERENCE OK"),
        "stdout_tail": result.stdout[-3000:]
    }
