"""Comprueba la separación de etiquetas y la correspondencia de los dos CSV de FOX."""

from __future__ import annotations

import csv
import json
from itertools import zip_longest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PROCESSED_DIR = ROOT / "data" / "processed" / "fox"
NETFLOW_CSV = PROCESSED_DIR / "netflow_fox.csv"
VALIDATION_CSV = PROCESSED_DIR / "validacion_fox.csv"
SUMMARY_JSON = PROCESSED_DIR / "netflow_fox_validation_summary.json"

FLOW_KEY = ("flow_id", "src_ip", "dst_ip", "dst_port", "protocol", "window_id")
REQUIRED_NETFLOW = {*FLOW_KEY, "total_bytes", "total_packets"}
REQUIRED_VALIDATION = {*FLOW_KEY, "label", "is_malicious", "is_attacker_flow"}
FORBIDDEN_NETFLOW_TOKENS = (
    "role", "network_cli", "network_serv", "ipv4_address_cli", "ipv4_address_serv",
    "label", "attack", "phase", "malicious", "ground_truth", "srcnetwork", "dstnetwork",
)


def flow_keys(path: Path, required: set[str], errors: list[str], forbidden: list[str] | None = None):
    """Lee registros CSV completos, incluidos los que contienen saltos de línea."""
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = csv.reader(source, strict=True)
            header = next(rows, [])
            if not header:
                errors.append(f"missing header in {path.name}")
                return
            if len(set(header)) != len(header):
                errors.append(f"duplicate columns in {path.name}")
            if forbidden is not None:
                forbidden.extend(
                    col for col in header
                    if any(token in col.casefold() for token in FORBIDDEN_NETFLOW_TOKENS)
                )
                if forbidden:
                    errors.append(f"forbidden netflow columns: {forbidden}")
            missing = sorted(required.difference(header))
            if missing:
                errors.append(f"missing columns in {path.name}: {missing}")
                return
            indices = [header.index(col) for col in FLOW_KEY]
            for number, row in enumerate(rows, start=1):
                if len(row) != len(header):
                    errors.append(f"invalid field count in {path.name} at record {number}")
                    return
                key = tuple(row[i] for i in indices)
                if not all(value.strip() for value in key):
                    errors.append(f"empty flow key in {path.name} at record {number}")
                    return
                yield key
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"cannot read {path.name}: {exc}")


def validate(netflow_path: Path, validation_path: Path) -> dict:
    errors: list[str] = []
    forbidden: list[str] = []
    traffic = flow_keys(netflow_path, REQUIRED_NETFLOW, errors, forbidden)
    labels = flow_keys(validation_path, REQUIRED_VALIDATION, errors)
    seen: set[str] = set()
    rows_netflow = rows_validation = 0

    # El preprocesador ordena los dos CSV por igual. Si coinciden fila a fila,
    # basta guardar un único conjunto de identificadores para detectar duplicados.
    for left, right in zip_longest(traffic, labels):
        rows_netflow += left is not None
        rows_validation += right is not None
        if errors or left is None or right is None:
            continue
        if left != right:
            errors.append(f"flow key mismatch at record {rows_netflow}")
        elif left[0] in seen:
            errors.append(f"duplicate flow_id at record {rows_netflow}")
        else:
            seen.add(left[0])

    if rows_netflow != rows_validation:
        errors.append(f"row mismatch netflow={rows_netflow} validation={rows_validation}")
    elif rows_netflow == 0 and not errors:
        errors.append("empty dataset")

    return {
        "status": "error" if errors else "ok",
        "netflowCsv": str(netflow_path),
        "validationCsv": str(validation_path),
        "rowsNetflow": rows_netflow,
        "rowsValidation": rows_validation,
        "forbiddenColumnsDetected": forbidden,
        "validationCsvUsedOnlyForEvaluation": True,
        "errors": errors,
        "validation": "NETFLOW FOX VALIDATION FAIL" if errors else "NETFLOW FOX VALIDATION OK",
    }


def main() -> None:
    summary = validate(NETFLOW_CSV, VALIDATION_CSV)
    report = json.dumps(summary, indent=2, ensure_ascii=False)
    SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.write_text(report + "\n", encoding="utf-8")
    print(report)
    if summary["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
