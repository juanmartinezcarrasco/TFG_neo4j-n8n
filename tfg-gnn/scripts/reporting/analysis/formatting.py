"""Formateo de valores para tablas, textos y rótulos."""

from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path

from scripts.reporting.analysis.settings import OUTPUT_DIR


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def clean_text(value, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text if text else default


def as_float(value, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value, default: int = 0) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def human_bytes(value) -> str:
    amount = as_float(value)
    units = ["B", "KB", "MB", "GB", "TB"]
    unit_index = 0
    while abs(amount) >= 1024 and unit_index < len(units) - 1:
        amount /= 1024
        unit_index += 1
    if unit_index == 0:
        return f"{int(amount)} {units[unit_index]}"
    return f"{amount:.2f} {units[unit_index]}"


def pct(part: int, total: int) -> float:
    return float(part / total) if total else 0.0


def rounded(value, digits: int = 4):
    if value is None:
        return None
    try:
        return round(float(value), digits)
    except (TypeError, ValueError):
        return value


def normalize_list(values) -> list[str]:
    if not values:
        return []
    normalized = []
    for value in values:
        text = clean_text(value)
        if text and text not in normalized:
            normalized.append(text)
    return normalized


def display(value, fallback: str = "No disponible") -> str:
    if isinstance(value, list):
        return ", ".join(value) if value else fallback
    if value is None:
        return fallback
    text = str(value).strip()
    return text if text else fallback


def safe_filename(value: str, fallback: str = "graph") -> str:
    text = clean_text(value, fallback).lower()
    text = re.sub(r"[^a-z0-9_-]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text or fallback


def visual_graph_svg_filename(graph_id: str) -> str:
    safe = safe_filename(graph_id, "viz_graph")
    if safe.startswith("viz_internal_") or safe.startswith("viz_scenario_"):
        safe = safe.removeprefix("viz_")
    return f"{safe}.svg"


def relative_figure_path(path: Path) -> str:
    return path.relative_to(OUTPUT_DIR).as_posix()


def truncate_text(value, max_chars: int = 80) -> str:
    text = clean_text(value)
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 1].rstrip() + "…"


def wrap_text(value, max_chars: int = 22, max_lines: int = 4) -> list[str]:
    text = truncate_text(value, max_chars * max_lines)
    words = text.replace("\n", " ").split()
    if not words:
        return [""]
    lines = []
    current = ""
    for word in words:
        if len(word) > max_chars:
            chunks = [word[i : i + max_chars] for i in range(0, len(word), max_chars)]
        else:
            chunks = [word]
        for chunk in chunks:
            candidate = f"{current} {chunk}".strip()
            if len(candidate) <= max_chars:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = chunk
            if len(lines) >= max_lines:
                break
        if len(lines) >= max_lines:
            break
    if current and len(lines) < max_lines:
        lines.append(current)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    return lines or [""]


def normalize_rows(rows: list[dict]) -> list[dict]:
    normalized = []
    for row in rows:
        current = {}
        for key, value in row.items():
            if isinstance(value, float):
                current[key] = rounded(value, 6)
            elif isinstance(value, list):
                current[key] = normalize_list(value)
            else:
                current[key] = value
        normalized.append(current)
    return normalized
