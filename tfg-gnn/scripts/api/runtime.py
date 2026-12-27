"""Ejecución de procesos y lectura de los informes que recibe n8n."""

import json
import os
import subprocess
import sys
from pathlib import Path

from scripts.api.paths import ROOT


def file_info(path: Path) -> dict:
    """Solo los archivos regulares cuentan como entradas disponibles."""
    exists = path.is_file()
    return {"path": str(path), "exists": exists, "size_bytes": path.stat().st_size if exists else 0}


def read_json_if_exists(path: Path):
    """Devuelve None cuando la operación todavía no ha producido un informe."""
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return None


def rel_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def command_preview(relative_script_path: str, extra_args=None):
    cmd = [sys.executable, relative_script_path]
    if extra_args:
        cmd.extend(extra_args)
    return cmd


def run_python_script(relative_script_path: str, extra_args=None):
    """
    Ejecuta un script Python desde la raíz del proyecto tfg-gnn.

    Esta función centraliza la ejecución para que todos los endpoints
    funcionen igual:
    - construir comando
    - ejecutar script
    - capturar stdout/stderr
    - devolver resultado a n8n
    """
    cmd = command_preview(relative_script_path, extra_args)
    result = subprocess.run(
        cmd,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    return cmd, result


class StepError(Exception):
    """Error de una etapa con los datos que puede mostrar el flujo de n8n."""

    def __init__(self, step: str, message: str, **details):
        super().__init__(message)
        self.payload = {"status": "error", "step": step, "message": message, **details}


def run_step(step: str, script: str, report: Path, args: list[str] | None = None):
    """Comprueba el proceso y su resumen antes de que la ruta lea los campos."""
    try:
        cmd, result = run_python_script(script, args)
    except OSError as exc:
        raise StepError(step, "No se pudo iniciar el proceso de Python.") from exc
    if result.returncode:
        raise StepError(
            step, "La etapa terminó con un error.", command=cmd,
            stdout_tail=result.stdout[-4000:], stderr_tail=result.stderr[-4000:],
        )
    try:
        summary = read_json_if_exists(report)
    except (OSError, ValueError) as exc:
        raise StepError(step, f"No se pudo leer el informe {report.name}.") from exc
    if not isinstance(summary, dict):
        raise StepError(step, f"Falta un informe JSON válido en {report.name}.")
    return summary, result
