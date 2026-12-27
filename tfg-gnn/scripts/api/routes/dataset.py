"""Comprobación de la API y preparación de los CSV de FOX."""

from fastapi import APIRouter

from scripts.api.paths import (
    NETFLOW_FOX_SUMMARY,
    NETFLOW_FOX_VALIDATION_SUMMARY,
    RAW_DIR,
    RAW_FILES,
)
from scripts.api.runtime import file_info, run_step


router = APIRouter()


@router.get("/health")
def health():
    """
    Endpoint mínimo para comprobar que la API está viva.
    """
    return {
        "status": "ok",
        "service": "TFG-gnn",
    }


@router.get("/dataset/check-raw-fox")
def check_raw_fox():
    """
    Comprueba que existen los tres CSV raw necesarios para preparar FOX.
    """
    files = [file_info(path) for path in RAW_FILES]

    missing = [item for item in files if not item["exists"]]
    empty = [item for item in files if item["exists"] and item["size_bytes"] == 0]

    status = "ok" if not missing and not empty else "error"

    return {
        "status": status,
        "raw_dir": str(RAW_DIR),
        "files": files,
        "missing_count": len(missing),
        "empty_count": len(empty),
    }


@router.post("/dataset/prepare-netflow-fox")
def prepare_netflow_fox():
    """
    Pipeline v2: genera `netflow_fox.csv` limpio y `validacion_fox.csv`.
    El ground truth queda fuera del CSV que alimenta al modelo.
    """
    summary, result = run_step(
        "prepare_netflow_fox", "scripts/preprocessing/prepare_netflow_fox.py",
        NETFLOW_FOX_SUMMARY,
    )
    return {
        "status": summary.get("status"),
        "step": "prepare_netflow_fox",
        "netflowCsv": summary.get("netflowCsv"),
        "validationCsv": summary.get("validationCsv"),
        "summaryJson": str(NETFLOW_FOX_SUMMARY),
        "rows_total": summary.get("rows_total"),
        "rows_by_source_file": summary.get("rows_by_source_file"),
        "windows_total": summary.get("windows_total"),
        "active_src_ips_bytes_gt0": summary.get("active_src_ips_bytes_gt0"),
        "removed_ground_truth_columns_from_netflow": summary.get("removed_ground_truth_columns_from_netflow"),
        "forbidden_columns_in_netflow": summary.get("forbidden_columns_in_netflow"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }


@router.post("/dataset/validate-netflow-fox")
def validate_netflow_fox():
    """
    Pipeline v2: valida separación entre tráfico limpio y ground truth.
    """
    summary, result = run_step(
        "validate_netflow_fox", "scripts/preprocessing/validate_netflow_fox.py",
        NETFLOW_FOX_VALIDATION_SUMMARY,
    )
    return {
        "status": summary.get("status"),
        "step": "validate_netflow_fox",
        "netflowCsv": summary.get("netflowCsv"),
        "validationCsv": summary.get("validationCsv"),
        "rowsNetflow": summary.get("rowsNetflow"),
        "rowsValidation": summary.get("rowsValidation"),
        "forbiddenColumnsDetected": summary.get("forbiddenColumnsDetected"),
        "validationCsvUsedOnlyForEvaluation": summary.get("validationCsvUsedOnlyForEvaluation"),
        "validation": summary.get("validation"),
        "stdout_tail": result.stdout[-3000:],
    }
